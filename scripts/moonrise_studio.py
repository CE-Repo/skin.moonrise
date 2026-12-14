"""Info dialog helper loop.

- Writes the first studio of the info dialog's item to Window(Home).Property(moonrise.studio.first),
  the first writer / director to Window(Home).Property(moonrise.writer.first / moonrise.director.first) (each with a .src property: the full label).
- Lazy loading on person pages: the rows "films", "TV shows" and "behind the camera" load page 1
  (20 titles) at once; the next page is only asked for (Window(Home).Property(moonrise.lazy.<row>))
  once the focus comes within PREFETCH titles of the end of what is loaded. Includes_VideoInfo.xml
  loads page N only while that property is >= N, for the person in Window(Home).Property(moonrise.lazy.id).

- TMDb timeout: when TMDb Helper has not answered for the focused item after TMDB_TIMEOUT seconds (error,
  slow connection), Window(Home).Property(moonrise.tmdb.timeout) gets its TMDb id; the skin then stops
  waiting and shows the Kodi rating (VidInfo_TmdbPending).

- Person pages have no buttons to start on: the focus goes to the first person row that is shown
  (films, else TV shows, else behind the camera), once per person.

- Rows that are still loading can take focus (they pulse meanwhile). When such a row then turns out
  empty its card hides with the focus in it; the focus goes to the nearest row above that is shown
  (or the buttons).

- Info dialog hero: is the art dark under the button bar (moonrise_home.DarkArt, Window(Home).Property(moonrise.dark.info)).

- Reviews (formerly moonrise_reviews.py): fetched in a thread of their own next to this loop, see Reviews below.

- Video library: the view remembered per add-on (ViewMemory below; the view picker saves it), and the ratings of the focused
  film, show, season or episode from moonrise_home.py's TMDb cache (Window(Home).Property(moonrise.rt.*),
  src "lib"): a title in the cache shows at once, a new one is taken from TMDb Helper's service (which
  looks the focused item up anyway; no plugin call of our own) once it has finished it. Until then the
  previous title's stay, so the row never drops to the Kodi rating while switching titles. Other items
  (sets, folders): the TMDb timeout above.

Like the other loops it looks every TICK seconds while something changes and only every IDLE_TICK
seconds once nothing has for IDLE_AFTER seconds. Every getInfoLabel / getCondVisibility takes Kodi's GUI
lock and so competes with drawing, so the loops read as little as they can while the user moves:
- info dialog: per tick only Window.IsTopMost and the focused control; the item's labels (studio, writer,
  director, TMDb id, art) only when the focus rests, at most every FULL_EVERY (idle: FULL_IDLE) seconds. The review thread
  polls nothing: it waits until the main loop reports a new item.
- video library: per tick only the focused item's identity; ratings, TMDb timeout and the view per add-on
  only once the focus has rested on an item for one tick (not for every item scrolled past).
- the token property (a newer run takes over) is looked at once every TOKEN_EVERY seconds.

main      info dialog: a task of moonrise_service.py (DialogVideoInfo.xml, MR_PyRun task "info")
videos    video library: task "videos" (MyVideoNav.xml)
On their own, as before: RunScript(special://skin/scripts/moonrise_studio.py[,videos])
"""
import json
import re
import sys
import threading
import time
from urllib.parse import urlencode
from urllib.request import urlopen

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper modules below (Kodi does not always add it to sys.path)
sys.path.insert(0, xbmcvfs.translatePath('special://skin/scripts/'))
import moonrise_home as mh  # noqa: E402  (TMDb cache, ratings / awards properties, dark art)
from moonrise_common import HOME, TMDBH, flag, info_labels  # noqa: E402  (several info labels in one call)

LIBRARY = 10025
TOKEN = 'moonrise.studio.token'
VIDEOS_TOKEN = 'moonrise.studio.videos.token'
TICK = 0.33           # while something changes
IDLE_AFTER = 3.0      # nothing changed this long: look only every IDLE_TICK seconds
IDLE_TICK = 1.0
FULL_EVERY = 1.0      # info dialog: the item's labels at most this often (and never while the focus moves),
FULL_IDLE = 5.0       # and only this often once nothing has changed for IDLE_AFTER seconds
TOKEN_EVERY = 1.0     # look at the token property this often
SEPARATORS = (' / ', '/')
PAGE = 20
PAGES = 15
PREFETCH = 8
LAZY = 'moonrise.lazy.'
LAZY_ROWS = (('pmovies', 9480), ('ptv', 9485), ('pcrew', 9490))
TMDB_TIMEOUT = 8.0
RATINGS_ON = TMDBH + ' + !Skin.HasSetting(moonrise.info.hide.ratings)'  # TMDb Helper is optional
# who wrote Window(Home).Property(moonrise.rt.*): "lib" = this loop
RT_SRC = 'moonrise.rt.src'
# TmdbWatch: the item TMDb Helper's service has answered for, and the one marked as timed out
WATCH_LABELS = ('Window(Home).Property(TMDbHelper.ListItem.tmdb_id)', 'Window(Home).Property(moonrise.tmdb.timeout)')
# video library: what each tick reads (one info label call): the library in front ($VAR[MRPy_LibFront],
# Includes_Moonrise.xml), the focused item's identity (its path, else its label), who wrote the ratings last
LIB_TICK = ('$VAR[MRPy_LibFront]', 'ListItem.FileNameAndPath', 'ListItem.Label',
            'Window(Home).Property(%s)' % RT_SRC) + WATCH_LABELS
# info dialog: what each tick reads: the dialog on top ($VAR[MRPy_InfoTop]), the focused control, the
# focused row's card hidden ($VAR[MRPy_InfoRowGone]: it loaded empty, rescue_focus moves the focus on)
INFO_TICK = ('$VAR[MRPy_InfoTop]', 'System.CurrentControlId', '$VAR[MRPy_InfoRowGone]') + WATCH_LABELS
# info dialog: the item's labels read when the focus rests (one info label call)
ITEM_LABELS = ('ListItem.Property(tmdb_type)', 'ListItem.UniqueID(tmdb)', 'ListItem.Studio', 'ListItem.Writer',
               'ListItem.Director')
# the video library in front (MRPy_LibFront): Window.IsTopMost only knows dialogs (always false for the library
# window), so Window.IsActive(videos) without a modal dialog
# library items whose ratings come from the cache (same as $EXP[VidInfo_RLib])
LIB_ITEM = ('[String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)'
            ' | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,episode)]')
# the info dialog's rows, top to bottom: (list id, id of the card group around it)
ROWS = ((9405, 9406), (50, 9401), (9410, 9411), (9420, 9421), (9430, 9431), (9440, 9441), (9450, 9451),
        (9460, 9461), (9470, 9471), (9480, 9481), (9485, 9486), (9490, 9491))
PERSON_ROWS = ((9480, 9481), (9485, 9486), (9490, 9491))


class TmdbWatch(object):
    """Marks the focused item as timed out when TMDb Helper's service has not answered for it."""

    def __init__(self, home):
        self.home = home
        self.uid = None      # uid still waited for
        self.since = 0.0
        self.settled = None  # uid the service answered for, or marked as timed out: nothing more to read

    def tick(self, uid, helper_id, timeout_id):
        """helper_id, timeout_id: TMDbHelper.ListItem.tmdb_id and moonrise.tmdb.timeout, read with the
        loop's tick (WATCH_LABELS)."""
        if not uid or uid == self.settled:
            self.uid = None
            return
        if helper_id == uid:
            self.uid, self.settled = None, uid
            return
        now = time.time()
        if uid != self.uid:
            self.uid, self.since = uid, now
            return
        if now - self.since >= TMDB_TIMEOUT:
            if timeout_id != uid:
                self.home.setProperty('moonrise.tmdb.timeout', uid)
            self.uid, self.settled = None, uid


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def lazy_pages(home, state, tmdb_type, person, focused):
    """Ask for the next page of a person row once the focus nears the end of what is loaded.
    state: {'id': person, row: pages}, what this loop has written (no property reads per tick)."""
    if tmdb_type != 'person':
        return
    if not person:
        return
    if state.get('id') != person:
        state.clear()
        if home.getProperty(LAZY + 'id') != person:  # once per person
            for row, _list_id in LAZY_ROWS:
                home.clearProperty(LAZY + row)
            home.setProperty(LAZY + 'id', person)
        else:  # the same person again (dialog reopened): carry on from the pages already asked for
            for row, _list_id in LAZY_ROWS:
                state[row] = max(1, _int(home.getProperty(LAZY + row), 1))
        state['id'] = person
    for row, list_id in LAZY_ROWS:
        if focused != list_id:
            continue
        pages = state.get(row, 1)
        if pages >= PAGES:
            continue
        loaded, position = (_int(v) for v in info_labels('Container(%d).NumItems' % list_id,
                                                         'Container(%d).CurrentItem' % list_id))
        if loaded < pages * PAGE:  # still loading, or the last page was not full: nothing more
            continue
        if position > loaded - PREFETCH:
            state[row] = pages + 1
            home.setProperty(LAZY + row, str(pages + 1))


def rescue_focus(focused):
    """Focus sits in a row whose card has just been hidden (it loaded empty): move it up."""
    for index, (list_id, group_id) in enumerate(ROWS):
        if list_id != focused:
            continue
        if xbmc.getCondVisibility('Control.IsVisible(%d)' % group_id):
            return
        for above, above_group in reversed(ROWS[:index]):
            if xbmc.getCondVisibility('Control.IsVisible(%d)' % above_group):
                xbmc.executebuiltin('SetFocus(%d)' % above)
                return
        # person pages: nothing above (no buttons), so the next row below
        for below, below_group in ROWS[index + 1:]:
            if xbmc.getCondVisibility('Control.IsVisible(%d)' % below_group):
                xbmc.executebuiltin('SetFocus(%d)' % below)
                return
        for fallback in (9001, 9002):  # story card, person hero card
            if xbmc.getCondVisibility('Control.IsVisible(%d)' % fallback):
                xbmc.executebuiltin('SetFocus(%d)' % fallback)
                return
        xbmc.executebuiltin('SetFocus(9000)')
        return


def person_focus(state, tmdb_type, person, focused):
    """Person page: put the focus into the first person row that is shown, once per person.
    True when it moved the focus."""
    if tmdb_type != 'person':
        state['person'] = None
        return False
    if state.get('person') == person:
        return False
    if focused in [list_id for list_id, _group in PERSON_ROWS]:
        state['person'] = person
        return False
    for list_id, group_id in PERSON_ROWS:
        if xbmc.getCondVisibility('Control.IsVisible(%d)' % group_id):
            xbmc.executebuiltin('SetFocus(%d)' % list_id)
            state['person'] = person
            return True
    return False


def first_studio(studio):
    for separator in SEPARATORS:
        if separator in studio:
            return studio.split(separator)[0].strip()
    return studio.strip()



# ==============================================================================================
# view per add-on (formerly moonrise_viewmem.py)
# ==============================================================================================
# Kodi stores the view per folder path, and every page or sub folder of a plugin has a path of its
# own, so each new page fell back to the default view. The view picker (Custom_1161_ViewPicker.xml)
# saves the picked view per plugin and content type in Skin.String(moonrise.view.<plugin id>.<content
# type or "none">); the video library loop below applies it to each new plugin folder.


class ViewMemory(object):
    """Call check() from a loop while the video window is in front."""

    def __init__(self):
        self.done = None    # folder path the saved view was applied to
        self.plugin = ''    # plugin of that folder ('' outside add-ons)
        self.loading = False

    def check(self):
        """True while it matters to look again soon: a folder is loading or new, or inside an add-on
        (its next page can come any moment). self.loading: check again next tick."""
        self.loading = xbmc.getCondVisibility('Container.IsUpdating')
        if self.loading:
            return True
        path = xbmc.getInfoLabel('Container.FolderPath')
        if path == self.done:
            return bool(self.plugin)
        self.done = path
        self.plugin = xbmc.getInfoLabel('Container.PluginName')  # only on a new folder
        if self.plugin:
            content = xbmc.getInfoLabel('Container.Content') or 'none'
            view = xbmc.getInfoLabel('Skin.String(moonrise.view.%s.%s)' % (self.plugin, content))
            if view.isdigit() and not xbmc.getCondVisibility('Control.IsVisible(%s)' % view):
                xbmc.executebuiltin('Container.SetViewMode(%s)' % view)
        return True


# ==============================================================================================
# reviews (formerly moonrise_reviews.py; runs in a thread next to the info dialog loop)
# ==============================================================================================
# Reviews for the info dialog, in every language that is there (Kodi's language first, then English).
#
# TMDb Helper asks TMDb for reviews in Kodi's language only, and TMDb filters reviews by that language,
# so most titles showed one review or none (nearly all reviews on TMDb are English). This loop fetches
# them itself, while the info dialog is open, and writes them to Window(Home):
#
#     moonrise.reviews.count        number of reviews (0 while none / loading)
#     moonrise.reviews.loading      '1' while they are fetched
#     moonrise.review.<n>.author    n = 1 .. MAX
#     moonrise.review.<n>.text
#     moonrise.review.<n>.rating    "8.0" or empty
#     moonrise.review.<n>.date      "24.12.2023" or empty
#
# The static list 9470 in Includes_VideoInfo.xml (VidInfo_ReviewItems) shows them. TMDb Helper's own
# API key is read from its add-on folder, so nothing has to be set up.
#
# Found reviews are also kept in Window(Home).Property(moonrise.reviews.cache) (JSON, the last CACHE_ITEMS
# titles), so opening the same title again in this Kodi session asks TMDb nothing. Titles without reviews
# (or a failed request) are not kept there and are asked for again next time, as before.
REVIEWS_TOKEN = 'moonrise.reviews.token'
REVIEWS_MAX = 20
REVIEWS_TIMEOUT = 10
API = 'https://api.themoviedb.org/3/'
KEY_FILE = 'special://home/addons/plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api/api_keys/tmdb.py'
REVIEW_FIELDS = ('author', 'text', 'rating', 'date')
REVIEWS_CACHE = 'moonrise.reviews.cache'
REVIEWS_CACHE_ITEMS = 12  # review texts are long: keep the property small


def reviews_api_key():
    try:
        with xbmcvfs.File(KEY_FILE) as handle:
            source = handle.read()
        match = re.search(r"API_KEY\s*=\s*'([0-9a-f]{32})'", source)
        return match.group(1) if match else ''
    except Exception:
        return ''


def reviews_get(key, path, **params):
    params['api_key'] = key
    try:
        with urlopen(API + path + '?' + urlencode(params), timeout=REVIEWS_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        xbmc.log('moonrise_studio (reviews): %s failed (%s)' % (path, exc), xbmc.LOGDEBUG)
        return {}


REVIEW_LABELS = tuple('ListItem.' + name for name in (
    'DBType', 'UniqueID(tmdb)', 'IMDBNumber', 'Title', 'Year', 'Property(tvshow.tmdb_id)', 'TVShowTitle'))


def reviews_current_item():
    """(tmdb type, what identifies it) of the dialog's item, or None for items without reviews."""
    dbtype, uid, imdb, title, year, show_id, show = info_labels(*REVIEW_LABELS)
    if dbtype == 'movie':
        return ('movie', uid, imdb, title, year)
    if dbtype == 'tvshow':
        return ('tv', uid, '', title, year)
    if dbtype in ('season', 'episode'):
        return ('tv', show_id, '', show, '')
    return None


def reviews_resolve(key, item):
    """The TMDb id of the item: its own, else found by IMDb number, else by title (and year)."""
    tmdb_type, tmdb_id, imdb, title, year = item
    if tmdb_id.isdigit():
        return tmdb_id
    if imdb.startswith('tt'):
        found = reviews_get(key, 'find/' + imdb, external_source='imdb_id').get(tmdb_type + '_results') or []
        if found:
            return str(found[0]['id'])
    if title:
        params = {'query': title}
        if year.isdigit():
            params['year' if tmdb_type == 'movie' else 'first_air_date_year'] = year
        found = reviews_get(key, 'search/' + tmdb_type, **params).get('results') or []
        if found:
            return str(found[0]['id'])
    return ''


def reviews_clean(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'[B]\1[/B]', text, flags=re.S)
    text = re.sub(r'(?<![\w*])[*_](\S.*?\S|\S)[*_](?![\w*])', r'[I]\1[/I]', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def reviews_date(stamp):
    match = re.match(r'(\d{4})-(\d{2})-(\d{2})', stamp or '')
    return '%s.%s.%s' % (match.group(3), match.group(2), match.group(1)) if match else ''


def reviews_fetch(key, tmdb_type, tmdb_id):
    """Reviews in Kodi's language first, then English (newest first within each), at most REVIEWS_MAX."""
    lang = xbmc.getLanguage(xbmc.ISO_639_1) or 'en'
    reviews, seen = [], set()
    for language in (lang, 'en') if lang != 'en' else ('en',):
        results = reviews_get(key, '%s/%s/reviews' % (tmdb_type, tmdb_id), language=language).get('results') or []
        for review in sorted(results, key=lambda r: r.get('created_at') or '', reverse=True):
            if review.get('id') in seen or not (review.get('content') or '').strip():
                continue
            seen.add(review.get('id'))
            details = review.get('author_details') or {}
            rating = details.get('rating')
            reviews.append({
                'author': review.get('author') or details.get('username') or '',
                'text': reviews_clean(review['content']),
                'rating': '%.1f' % float(rating) if rating else '',
                'date': reviews_date(review.get('created_at')),
            })
    return reviews[:REVIEWS_MAX]


def reviews_load_cache(home):
    """{item: reviews} kept by earlier runs in this Kodi session."""
    try:
        return dict((tuple(item), reviews) for item, reviews in json.loads(home.getProperty(REVIEWS_CACHE) or '[]'))
    except (ValueError, TypeError):
        return {}


def reviews_save_cache(home, cache):
    kept = [[list(item), reviews] for item, reviews in cache.items() if reviews][-REVIEWS_CACHE_ITEMS:]
    home.setProperty(REVIEWS_CACHE, json.dumps(kept, separators=(',', ':')))


def reviews_show(home, reviews, written):
    """Write the review properties; `written` remembers what is set, so unchanged ones are not written again."""
    values = {'moonrise.reviews.count': str(len(reviews))}
    for n in range(1, REVIEWS_MAX + 1):
        review = reviews[n - 1] if n <= len(reviews) else {}
        for field in REVIEW_FIELDS:
            values['moonrise.review.%d.%s' % (n, field)] = review.get(field, '')
    for name, value in values.items():
        if written.get(name) != value:
            written[name] = value
            home.setProperty(name, value)


def reviews_main(stop, changed):
    """Thread next to main(): fetches and shows the reviews of the dialog's item. Polls nothing: main()
    sets `changed` when the item (may have) changed and `stop` when the dialog is gone."""
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(REVIEWS_TOKEN, token)
    monitor = xbmc.Monitor()
    key = reviews_api_key()  # '' without TMDb Helper: no reviews
    cache = reviews_load_cache(home)
    written = {}
    shown = None
    reviews_show(home, [], written)
    while not monitor.abortRequested() and not stop.is_set():
        changed.wait(IDLE_TICK)
        if stop.is_set() or monitor.abortRequested() or home.getProperty(REVIEWS_TOKEN) != token:
            break
        if not changed.is_set():
            continue
        # only the info dialog in front: not while a dialog on top of it (context menu, ...) changes ListItem
        if not xbmc.getCondVisibility('Window.IsTopMost(movieinformation)'):
            if monitor.waitForAbort(TICK):  # `changed` stays set: looked at again once the dialog is in front
                break
            continue
        changed.clear()
        item = reviews_current_item()
        if item == shown:
            continue
        shown = item
        wanted = item and key and not xbmc.getCondVisibility('Skin.HasSetting(moonrise.info.hide.reviews)')
        if not (wanted and item in cache):  # cached: straight to the reviews, no empty step between
            reviews_show(home, [], written)
        if wanted:
            if item not in cache:
                home.setProperty('moonrise.reviews.loading', '1')
                tmdb_id = reviews_resolve(key, item)
                cache[item] = reviews_fetch(key, item[0], tmdb_id) if tmdb_id else []
                home.clearProperty('moonrise.reviews.loading')
                if cache[item]:
                    reviews_save_cache(home, cache)
            if stop.is_set() or home.getProperty(REVIEWS_TOKEN) != token:
                break
            if reviews_current_item() == item:
                reviews_show(home, cache[item], written)
            else:
                shown = None
                changed.set()
    if home.getProperty(REVIEWS_TOKEN) == token:
        home.clearProperty(REVIEWS_TOKEN)
        home.clearProperty('moonrise.reviews.loading')
        reviews_show(home, [], written)


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    # the reviews have a loop of their own (a TMDb request can take seconds): a thread, not a second script
    stop, changed = threading.Event(), threading.Event()
    reviews = threading.Thread(target=reviews_main, args=(stop, changed), name='moonrise_reviews')
    reviews.start()
    monitor = xbmc.Monitor()
    watch = TmdbWatch(home)
    info = xbmc.getInfoLabel
    away = 0.0
    focus_state = {}
    lazy_state = {}
    dark = mh.DarkArt(home, mh.INFO_PROP, mh.INFO_ASPECT)
    tick_at = activity = time.time()
    token_at = full_at = 0.0
    focused_last = None
    # the ratings of the dialog's item from moonrise_home.py's TMDb cache (src "info"): TMDb Helper's
    # service fills fewer ratings in the dialog than on Home, the cache has them all (LibRatings.tick)
    rat = LibRatings(home, 'info')
    rat_wait = False
    item = None          # (tmdb type, TMDb id, studio, writer, director) of the last full read
    tmdb_type = uid = ''
    ratings_on = False
    try:
        while not monitor.abortRequested():
            now = time.time()
            if now - token_at >= TOKEN_EVERY:
                token_at = now
                if home.getProperty(TOKEN) != token:
                    break
            dt, tick_at = now - tick_at, now
            topmost, focused, row_gone, helper_id, timeout_id = info_labels(*INFO_TICK)
            topmost = topmost == '1'
            # Window.IsTopMost implies Window.IsActive: the second condition only when the first is false
            if topmost or xbmc.getCondVisibility('Window.IsActive(movieinformation)'):
                away = 0.0
            else:
                away += dt
                if away > 3:
                    break
            # ListItem.* resolves to the topmost window, so only read while the info dialog is on top
            if topmost:
                focused = _int(focused)
                moving = focused_last is not None and focused != focused_last  # first tick: read at once
                focused_last = focused
                if moving:
                    activity = now
                elif item is None or now - full_at >= (FULL_EVERY if now - activity < IDLE_AFTER else FULL_IDLE):
                    # the item's labels: not while the focus moves (the page slides then)
                    full_at = now
                    tmdb_type, uid, *labels = info_labels(*ITEM_LABELS)
                    labels = tuple(labels)
                    ratings_on = xbmc.getCondVisibility(RATINGS_ON)
                    dark.update()  # one label read, PIL only for new art
                    if (tmdb_type, uid) + labels != item:
                        item, activity = (tmdb_type, uid) + labels, now
                        changed.set()
                        for key, value in zip(('studio', 'writer', 'director'), labels):
                            if value:
                                home.setProperty('moonrise.%s.first' % key, first_studio(value))
                                home.setProperty('moonrise.%s.src' % key, value)
                            else:
                                home.clearProperty('moonrise.%s.first' % key)
                                home.clearProperty('moonrise.%s.src' % key)
                if item is not None:
                    lazy_pages(home, lazy_state, tmdb_type, uid, focused)
                    if person_focus(focus_state, tmdb_type, uid, focused):
                        focused_last = focused = _int(info('System.CurrentControlId'))
                    if row_gone == '1':
                        rescue_focus(focused)
                    if ratings_on:
                        watch.tick(uid, helper_id, timeout_id)
                if ratings_on and not moving and (full_at == now or rat_wait):
                    rat_wait = rat.tick(now, read=full_at == now)
                    if rat_wait:
                        activity = now
            if monitor.waitForAbort(TICK if now - activity < IDLE_AFTER else IDLE_TICK):
                break
    finally:
        stop.set()
        changed.set()  # wakes the review thread
        rat.close()
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
    reviews.join(3 * REVIEWS_TIMEOUT)  # it ends with the dialog (at most one request later)


class LibRatings(object):
    """Ratings of the focused library item: from the cache at once, else from TMDb Helper's service
    (it looks the focused item up anyway) once it has finished that item; see the module doc."""

    def __init__(self, home, src='lib'):
        self.home = home
        self.src = src            # moonrise.rt.src: "lib" (library), "info" (info dialog)
        self.cache = mh.Cache()
        self.db = mh.awards_db()
        self.service = mh.ServiceRatings(home)
        self.item = None          # (key, type, id)
        self.focused = False      # the focused item is a library item (self.item)
        self.ident = ''
        self.since = 0.0
        self.done = None          # key whose ratings are written
        self.last_save = time.time()

    def _write(self, ratings):
        key, tmdb_type, tmdb_id = self.item
        mh.write_ratings(self.home, ratings, tmdb_id, self.src, self.ident)
        if tmdb_type in ('movie', 'tv') and tmdb_id:
            mh.write_awards(self.home, tmdb_id, mh.get_awards(self.db, tmdb_type, tmdb_id))
        else:
            mh.write_awards(self.home, None, {})
        self.done = key

    def tick(self, now, read=True):
        """True while the focused item's ratings are still awaited (short ticks). read=False: the focus
        has not moved since the last tick, so the item read then still holds (no ListItem reads)."""
        if read:
            current = mh.listitem_item() if xbmc.getCondVisibility(LIB_ITEM) else None
            self.focused = current is not None
            if current is None:
                return False
        elif not self.focused:
            return False
        else:
            current = self.item
        path, ident = mh.CARD_ITEMS.get(current[0], (None, ''))
        if self.src == 'info':
            # info dialog: only what the cache holds. TMDb Helper's service has fewer ratings there and
            # must not go into the cache; without a cache entry the skin reads the service directly.
            if current != self.item or ident != self.ident:
                self.item, self.ident = current, ident
                cached = self.cache.ratings(current[0]) if path else None
                # nothing cached: an empty entry, so src stays "info" (Home writes its own again after)
                self._write(cached or {})
            return False
        if current != self.item or ident != self.ident:
            self.item, self.ident, self.since, self.done = current, ident, now, None
            if not path:
                self._write({})  # nothing TMDb could know: the Kodi rating
            else:
                cached = self.cache.ratings(current[0])
                if cached is not None:
                    self._write(cached)
        key = self.item[0]
        if self.done != key:
            got = self.service.poll(key)
            if got is not None:
                if got:  # an empty answer may only mean the service was not done: not cached
                    self.cache.set_ratings(key, got)
                self._write(got)
            elif now - self.since >= mh.FETCH_TIMEOUT:
                self._write({})  # the service has not answered: the Kodi rating, not cached
        if self.cache.dirty and now - self.last_save > 10:
            self.cache.save()
            self.last_save = now
        return self.done != key

    def again(self, now):
        """Write the focused item's ratings once more (someone wrote over them): from the cache, else
        waited for as for a new item. True while they are still awaited."""
        if self.item is None:
            return False
        self.done, self.since = None, now
        path, _ident = mh.CARD_ITEMS.get(self.item[0], (None, ''))
        if not path:
            self._write({})
        else:
            cached = self.cache.ratings(self.item[0])
            if cached is not None:
                self._write(cached)
        return self.done != self.item[0]

    def close(self):
        self.cache.save()


def videos():
    """Video library: the view per add-on, the focused item's ratings, and the TMDb timeout watcher
    for other items, while the window is open."""
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(VIDEOS_TOKEN, token)
    monitor = xbmc.Monitor()
    watch = TmdbWatch(home)
    views = ViewMemory()
    lib = LibRatings(home)
    info = xbmc.getInfoLabel
    away = 0.0
    tick_at = activity = time.time()
    token_at = 0.0
    seen = None          # identity of the focused item
    settled = False      # the focus has rested on `seen` for a tick and it has been looked at
    views_hot = lib_wait = ratings_on = False
    uid = ''
    # rest (as on Home): one label per tick, TMDb Helper paused on this window
    library = xbmcgui.Window(LIBRARY)
    resting = False
    # its condition: $VAR[MRPy_LibRest] (Includes_Moonrise.xml)
    timeout_id = ''
    try:
        while not monitor.abortRequested():
            now = time.time()
            if now - token_at >= TOKEN_EVERY:
                token_at = now
                if home.getProperty(VIDEOS_TOKEN) != token:
                    break
            dt, tick_at = now - tick_at, now
            if resting:
                if flag('MRPy_LibRest'):
                    if monitor.waitForAbort(mh.IDLE_TICK):
                        break
                    continue
                resting = False
                library.clearProperty(mh.PAUSE)
                activity = now
            topmost, file_path, label, rt_src, helper_id, timeout_id = info_labels(*LIB_TICK)
            topmost = topmost == '1'
            # in front implies Window.IsActive: the second condition only when the first is false
            if topmost or xbmc.getCondVisibility('Window.IsActive(videos)'):
                away = 0.0
            else:
                away += dt
                if away > 3:
                    break
            if topmost:
                ident = file_path or label
                if ident != seen:
                    # the focus moves (scrolling, a new folder): nothing more until it rests for a tick
                    seen, settled, activity = ident, False, now
                elif not settled:
                    settled = True
                    if views.check():  # a new folder: its saved view
                        activity = now
                    views_hot = views.loading or bool(views.plugin)
                    ratings_on = xbmc.getCondVisibility(RATINGS_ON)
                    uid = info('ListItem.UniqueID(tmdb)') if ratings_on else ''
                    lib_wait = ratings_on and lib.tick(now)
                else:
                    if views.loading:
                        views.check()
                        views_hot = views.loading or bool(views.plugin)
                    if ratings_on and lib.focused and not lib_wait and rt_src != 'lib':
                        # someone else (the Home loop) wrote over this item's ratings: write them again
                        lib_wait = lib.again(now)
                    if lib_wait:
                        lib_wait = lib.tick(now, read=False)
                if settled and ratings_on:
                    watch.tick(uid, helper_id, timeout_id)
                if views_hot or lib_wait:
                    activity = now
            if (now - activity >= IDLE_AFTER and (watch.uid is None or timeout_id == watch.uid)
                    and flag('MRPy_LibRest')):
                resting = True
                if not xbmc.getCondVisibility(mh.FANART_CYCLE):
                    library.setProperty(mh.PAUSE, 'True')
                lib.cache.save()
            if monitor.waitForAbort(mh.TICK if now - activity < IDLE_AFTER else mh.IDLE_TICK):
                break
    finally:
        lib.close()
        if resting:
            library.clearProperty(mh.PAUSE)
    if home.getProperty(VIDEOS_TOKEN) == token:
        home.clearProperty(VIDEOS_TOKEN)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'videos':
        videos()
    else:
        main()

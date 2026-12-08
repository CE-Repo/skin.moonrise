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

- Info dialog hero: is the art dark under the button bar (moonrise_artdark.py, Window(Home).Property(moonrise.dark.info)).

- Video library: the view remembered per add-on (moonrise_viewmem.py), and the ratings of the focused
  film, show, season or episode from moonrise_home.py's TMDb cache (Window(Home).Property(moonrise.rt.*),
  src "lib"): a title in the cache shows at once, a new one is fetched once it has stood for LIB_SETTLE
  seconds (hidden list 9158 in the library, moonrise.rt.libpath). Until the new ratings are written the
  previous title's stay, so the row never drops to the Kodi rating while switching titles. Other items
  (sets, folders): the TMDb timeout above.

Like the other loops it looks every TICK seconds while something changes and only every IDLE_TICK
seconds once nothing has for IDLE_AFTER seconds.

RunScript(special://skin/scripts/moonrise_studio.py)          info dialog
RunScript(special://skin/scripts/moonrise_studio.py,videos)   video library
"""
import sys
import time

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper modules below (Kodi does not always add it to sys.path)
sys.path.insert(0, xbmcvfs.translatePath('special://skin/scripts/'))
from moonrise_artdark import DarkArt, INFO_PROP, INFO_ASPECT  # noqa: E402
from moonrise_viewmem import ViewMemory, OLD_TOKEN as VIEWMEM_OLD_TOKEN  # noqa: E402
import moonrise_home as mh  # noqa: E402  (TMDb cache, plugin calls, ratings / awards properties)

HOME = 10000
LIBRARY = 10025
TOKEN = 'moonrise.studio.token'
VIDEOS_TOKEN = 'moonrise.studio.videos.token'
TICK = 0.33           # while something changes
IDLE_AFTER = 3.0      # nothing changed this long: look only every IDLE_TICK seconds
IDLE_TICK = 1.0
SEPARATORS = (' / ', '/')
PAGE = 20
PAGES = 15
PREFETCH = 8
LAZY = 'moonrise.lazy.'
LAZY_ROWS = (('pmovies', 9480), ('ptv', 9485), ('pcrew', 9490))
TMDB_TIMEOUT = 8.0
RATINGS_ON = '!Skin.HasSetting(moonrise.info.hide.ratings)'
# library items whose ratings come from the cache (same as $EXP[VidInfo_RLib])
LIB_ITEM = ('[String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)'
            ' | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,episode)]')
LIB_SETTLE = 0.4      # seconds an item must stand before TMDb Helper is asked (scrolling asks nothing)
LIB_LIST = 9158
# the info dialog's rows, top to bottom: (list id, id of the card group around it)
ROWS = ((9405, 9406), (50, 9401), (9410, 9411), (9420, 9421), (9430, 9431), (9440, 9441), (9450, 9451),
        (9460, 9461), (9470, 9471), (9480, 9481), (9485, 9486), (9490, 9491))
PERSON_ROWS = ((9480, 9481), (9485, 9486), (9490, 9491))


class TmdbWatch(object):
    """Marks the focused item as timed out when TMDb Helper's service has not answered for it."""

    def __init__(self, home):
        self.home = home
        self.uid = None
        self.since = 0.0

    def tick(self, uid=None):
        if uid is None:
            uid = xbmc.getInfoLabel('ListItem.UniqueID(tmdb)')
        if not uid or self.home.getProperty('TMDbHelper.ListItem.tmdb_id') == uid:
            self.uid = None
            return
        now = time.time()
        if uid != self.uid:
            self.uid, self.since = uid, now
            return
        if now - self.since >= TMDB_TIMEOUT and self.home.getProperty('moonrise.tmdb.timeout') != uid:
            self.home.setProperty('moonrise.tmdb.timeout', uid)


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def lazy_pages(home, tmdb_type, person, focused):
    """Ask for the next page of a person row once the focus nears the end of what is loaded."""
    if tmdb_type != 'person':
        return
    if not person:
        return
    if home.getProperty(LAZY + 'id') != person:
        for row, _list_id in LAZY_ROWS:
            home.clearProperty(LAZY + row)
        home.setProperty(LAZY + 'id', person)
    for row, list_id in LAZY_ROWS:
        if focused != list_id:
            continue
        pages = max(1, _int(home.getProperty(LAZY + row), 1))
        if pages >= PAGES:
            continue
        loaded = _int(xbmc.getInfoLabel('Container(%d).NumItems' % list_id))
        if loaded < pages * PAGE:  # still loading, or the last page was not full: nothing more
            continue
        position = _int(xbmc.getInfoLabel('Container(%d).CurrentItem' % list_id))
        if position > loaded - PREFETCH:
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


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    watch = TmdbWatch(home)
    away = 0.0
    last = None
    focus_state = {}
    dark = DarkArt(home, INFO_PROP, INFO_ASPECT)
    tick_at = activity = time.time()
    seen = None  # (item, focused control) of the last tick
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            break
        now = time.time()
        dt, tick_at = now - tick_at, now
        if xbmc.getCondVisibility('Window.IsActive(movieinformation)'):
            away = 0.0
            # ListItem.* resolves to the topmost window, so only read while the info dialog is on top
            topmost = xbmc.getCondVisibility('Window.IsTopMost(movieinformation)')
            labels = tuple(xbmc.getInfoLabel('ListItem.' + name) for name in ('Studio', 'Writer', 'Director')) if topmost else last
            if topmost:
                # read once per tick for all helpers (each call takes the GUI lock)
                tmdb_type = xbmc.getInfoLabel('ListItem.Property(tmdb_type)')
                uid = xbmc.getInfoLabel('ListItem.UniqueID(tmdb)')
                focused = _int(xbmc.getInfoLabel('System.CurrentControlId'))
                lazy_pages(home, tmdb_type, uid, focused)
                if person_focus(focus_state, tmdb_type, uid, focused):
                    focused = _int(xbmc.getInfoLabel('System.CurrentControlId'))
                rescue_focus(focused)
                if xbmc.getCondVisibility(RATINGS_ON):
                    watch.tick(uid)
                dark.update()  # one label read, PIL only for new art
                if (uid, focused, labels) != seen:
                    seen, activity = (uid, focused, labels), now
            if labels != last:
                last = labels
                for key, value in zip(('studio', 'writer', 'director'), labels or ('', '', '')):
                    if value:
                        home.setProperty('moonrise.%s.first' % key, first_studio(value))
                        home.setProperty('moonrise.%s.src' % key, value)
                    else:
                        home.clearProperty('moonrise.%s.first' % key)
                        home.clearProperty('moonrise.%s.src' % key)
        else:
            away += dt
            if away > 3:
                break
        if monitor.waitForAbort(TICK if now - activity < IDLE_AFTER else IDLE_TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


class LibRatings(object):
    """Ratings of the focused library item through moonrise_home.py's cache (see the module doc)."""

    def __init__(self, home):
        self.home = home
        self.cache = mh.Cache()
        self.db = mh.awards_db()
        self.fetch = mh.Fetch(home, mh.RT + 'libpath', LIB_LIST)
        self.item = None          # (key, type, id)
        self.ident = ''
        self.path = None
        self.since = 0.0
        self.done = None          # key whose ratings are written
        self.last_save = time.time()

    def _write(self, ratings):
        key, tmdb_type, tmdb_id = self.item
        mh.write_ratings(self.home, ratings, tmdb_id, 'lib', self.ident)
        if tmdb_type in ('movie', 'tv') and tmdb_id:
            mh.write_awards(self.home, tmdb_id, mh.get_awards(self.db, tmdb_type, tmdb_id))
        else:
            mh.write_awards(self.home, None, {})
        self.done = key

    def tick(self, now):
        """True while something is going on (short ticks)."""
        current = mh.listitem_item() if xbmc.getCondVisibility(LIB_ITEM) else None
        if current is None:
            return False
        path, ident = mh.CARD_ITEMS.get(current[0], (None, ''))
        if current != self.item or ident != self.ident:
            self.item, self.ident, self.path, self.since, self.done = current, ident, path, now, None
            if not path:
                self._write({})  # nothing to ask TMDb: the Kodi rating
            else:
                cached = self.cache.ratings(current[0])
                if cached is not None:
                    self._write(cached)
        key = self.item[0]
        if self.done != key and not self.fetch.busy and now - self.since >= LIB_SETTLE:
            self.fetch.start(key, self.path)
        if self.fetch.busy:
            state = self.fetch.poll()
            if state:
                result = mh.read_list(LIB_LIST) if state == 'done' else {}
                if state == 'done' or (state == 'empty' and xbmc.getCondVisibility(mh.ONLINE)):
                    self.cache.set_ratings(self.fetch.key, result)
                if self.fetch.key == key:
                    self._write(result)  # an error: "nothing" (the Kodi rating), not cached
                self.fetch.stop()
            elif self.fetch.key != key and now - self.fetch.began > 1.0:
                self.fetch.stop()  # the focus moved on: drop it
        if self.cache.dirty and now - self.last_save > 10:
            self.cache.save()
            self.last_save = now
        return self.fetch.busy or self.done != key

    def close(self):
        self.fetch.stop()
        self.cache.save()


def videos():
    """Video library: the view per add-on, the focused item's ratings, and the TMDb timeout watcher
    for other items, while the window is open."""
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(VIDEOS_TOKEN, token)
    home.clearProperty(VIEWMEM_OLD_TOKEN)  # moonrise_viewmem.py ran as a loop of its own before
    monitor = xbmc.Monitor()
    watch = TmdbWatch(home)
    views = ViewMemory()
    lib = LibRatings(home)
    away = 0.0
    tick_at = activity = time.time()
    seen = None
    # rest (as on Home, see moonrise_home.REST_IDLE): one condition per tick, TMDb Helper paused on this window
    library = xbmcgui.Window(LIBRARY)
    resting = False
    rest_cond = ('System.IdleTime(%d) + Window.IsTopMost(videos) + !System.HasActiveModalDialog'
                 ' + !System.HasVisibleModalDialog + String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))'
                 % mh.REST_IDLE)
    try:
        while not monitor.abortRequested():
            if home.getProperty(VIDEOS_TOKEN) != token:
                break
            now = time.time()
            dt, tick_at = now - tick_at, now
            if resting:
                if xbmc.getCondVisibility(rest_cond):
                    if monitor.waitForAbort(mh.IDLE_TICK):
                        break
                    continue
                resting = False
                library.clearProperty(mh.PAUSE)
                activity = now
            if xbmc.getCondVisibility('Window.IsActive(videos)'):
                away = 0.0
                if views.check():  # a new folder
                    activity = now
                if xbmc.getCondVisibility('Window.IsTopMost(videos) + ' + RATINGS_ON):
                    uid = xbmc.getInfoLabel('ListItem.UniqueID(tmdb)')
                    watch.tick(uid)
                    if lib.tick(now):
                        activity = now
                    ident = xbmc.getInfoLabel('ListItem.FileNameAndPath') or xbmc.getInfoLabel('ListItem.Label')
                    if ident != seen:
                        seen, activity = ident, now
                else:
                    lib.fetch.pause(dt)
            else:
                away += dt
                if away > 3:
                    break
            if (now - activity >= IDLE_AFTER and not lib.fetch.busy and (watch.uid is None or home.getProperty('moonrise.tmdb.timeout') == watch.uid)
                    and xbmc.getCondVisibility(rest_cond)):
                resting = True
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

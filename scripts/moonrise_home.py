"""Moonrise Home service: one loop instead of three (spotlight rotation, award counts, TMDb cache).

home_main     Home: a task of moonrise_service.py (Home.xml, MR_PyRun task "home")
player_main   Video OSD / fullscreen info: task "player" (Includes_OSD_Moonrise.xml)
On their own, as before: RunScript(special://skin/scripts/moonrise_home.py[,player])

Spotlight rotation
    Advances the Home spotlight (list 9101) every Skin.String(moonrise.herorotate) seconds. Paused
    while the spotlight buttons have focus, and while a card below (9120/9140) has focus only when the
    hero follows the cards (!Skin.HasSetting(moonrise.hero.stay)).

Award counts
    Window(Home).Property(moonrise.heroaw.*), read from TMDb Helper's awards database.

TMDb cache
    Ratings (TMDb Helper "details" with ratings=true) of the item the hero shows (the spotlight item,
    or a focused film, show, season or episode card below) and the spotlight item's trailer are kept in a cache: in memory and on disk (special://profile/addon_data/skin.moonrise/), so a
    film already seen never starts the TMDb Helper plugin again until the entry has expired.
    The skin reads the result from Window(Home).Property(moonrise.rt.*) / (moonrise.tr.*).
    An item missing from the cache is not looked up by this script: TMDb Helper's service already
    looks up the focused item (the spotlight, TMDbHelper.WidgetContainer 9101, or the focused row,
    which the rows set on focus), so its ratings are taken from Window(Home).Property(TMDbHelper.ListItem.*)
    once the service has finished that very item (ServiceRatings) and cached. Starting the plugin for it
    as well cost a second Python start per title, which slow boxes (CoreELEC) feel. Only the spotlight
    falls back to a plugin call of its own (hidden list 9102, moonrise.rt.path) when the service has
    not answered within FETCH_TIMEOUT seconds; a card or library item then shows the Kodi rating.
    The service only has some of the ratings (not Rotten Tomatoes, Trakt and the like): once a spotlight
    item or card has stood UPGRADE_AFTER seconds, one plugin call fetches all of them, cached as "full"
    (a partial entry never replaces a full one, and the info dialog shows the full set from here too).
"""
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper module (Kodi does not always add it to sys.path)
SCRIPTS_DIR = xbmcvfs.translatePath('special://skin/scripts/')
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from moonrise_common import HOME, TMDBH, flag, info_labels, logger, open_image, read_items, window_labels, write_items  # noqa: E402,F401


HERO = 9101
TOKEN = 'moonrise.home.token'
PLAYER_TOKEN = 'moonrise.player.token'
# the playing file whose OSD ratings are written and need nothing more: the OSD does not start this
# script again for it (MROSD_PlayerDone), so opening the OSD starts no Python at all
PLAYER_DONE = 'moonrise.player.done'
TICK = 0.2            # while something moves (focus, spotlight, a plugin call)
IDLE_AFTER = 3.0      # nothing changed this long: look only every IDLE_TICK seconds
IDLE_TICK = 0.5       # a new title is noticed within this time (its cached ratings then show)
SLOW_EVERY = 5.0      # settings (rotation interval, ratings / trailer on) are read this often
SETTLE = 0.6          # seconds an item must stand before anything is fetched for it
TOKEN_EVERY = 1.0     # the token property (a newer run takes over) is looked at this often
DARK_EVERY = 1.0      # at idle the art under the button bar (DarkArt) is looked at this often
# rest: nobody has touched the remote for 15 seconds and nothing loads ($VAR[MRPy_HomeRest] in
# Includes_Moonrise.xml) -> the loop only checks whether that is still so (one label per tick), and TMDb
# Helper's service skips its focus lookups (TMDbHelper.ServicePause on the window, as in Moonrise's own
# dialogs; its properties, the logo and the colour stay). The first key press ends it within IDLE_TICK seconds.
REST_LEAD = 1.0       # the rest ends this long before the spotlight rotates, so TMDb Helper sees the new item
PAUSE = 'TMDbHelper.ServicePause'
FETCH_TIMEOUT = 8.0   # give up on a plugin call after this many seconds (not cached: an error)
# the second page (Next Up, own rows) loads only once the spotlight is there, so the spotlight has the
# box to itself first: ROWS_AFTER seconds after it loaded, at once when a card below gets focus,
# at the latest ROWS_MAX seconds after Home opened (Home.xml also sets it by AlarmClock, in case)
ROWS = 'moonrise.home.rows'
ROWS_AFTER = 0.0
ROWS_MAX = 4.0
ROWS_NOW = 'Control.HasFocus(9120) | Control.HasFocus(9140)'
HERO_LOADED = 'Integer.IsGreater(Container(9101).NumItems,0) + !Container(9101).IsUpdating'
# a row of the second page takes the focus while it still loads; one that then stays empty is hidden
# with the focus on it: $VAR[MRPy_HomeRowsLost] holds 1 then (Home_RowsLost, scripts/moonrise_rowsgen.py),
# and $VAR[Home_RowsRescue] names where the focus goes instead

# --- cache -----------------------------------------------------------------------------------
CACHE_DIR = 'special://profile/addon_data/skin.moonrise/'
CACHE_FILE = CACHE_DIR + 'tmdbcache.json'
# 2: drops entries that may hold the previous title's ratings (taken from the service too early)
# 3: entries carry "f" (full: from a plugin call); drops the partial ones taken from the service
CACHE_VERSION = 3
# TMDb Helper's service fills only some of the ratings (IMDb, TMDb, Metacritic; not Rotten Tomatoes,
# Trakt and the like): its answer shows at once, then one plugin call per title (TMDb Helper "details" with
# ratings=true) fetches all of them, once the item has stood this long; cached as full, never asked again
UPGRADE_AFTER = 1.5
TTL_RATINGS = 3 * 24 * 3600   # online ratings change slowly
TTL_TRAILER = 30 * 24 * 3600
TTL_EMPTY = 3600              # nothing found (online): try again after an hour
CACHE_MAX = 1500              # entries kept on disk (oldest dropped)
RATINGS = ('imdb_rating', 'tmdb_rating', 'metacritic_rating', 'rottentomatoes_rating',
           'rottentomatoes_usermeter', 'rottentomatoes_image', 'trakt_rating', 'letterboxd_rating',
           'metacriticuser_rating', 'rogerebert_rating', 'myanimelist_rating', 'top250')
RT = 'moonrise.rt.'
TR = 'moonrise.tr.'
PLUGIN = 'plugin://plugin.video.themoviedb.helper/'

# --- conditions --------------------------------------------------------------------------------
# TMDb Helper is optional: without it nothing is asked of it (no plugin calls, no waiting for its
# service); the skin then shows the Kodi rating and only the item's own trailer
# (and not switched off in Skin settings > Online data; as $EXP[MR_TMDbH] in Includes_Moonrise.xml)
# (TMDBH comes from moonrise_common)
# Cycle fanart runs on TMDb Helper's image monitor, which ServicePause stops too: no pause while it is on
FANART_CYCLE = TMDBH + ' + !String.IsEmpty(Skin.String(moonrise.fanart.cycle))'
RATINGS_ON = TMDBH + ' + !Skin.HasSetting(moonrise.info.hide.ratings) + !Skin.HasSetting(moonrise.home.hideratings)'
OSD_RATINGS_ON = TMDBH + ' + !Skin.HasSetting(moonrise.info.hide.ratings) + !Skin.HasSetting(moonrise.osd.hideratings)'
TRAILER_ON = TMDBH + ' + !Skin.HasSetting(moonrise.hidetrailer)'
# The conditions each tick looks at are skin variables (Includes_Moonrise.xml), read with the tick's labels:
#   MRPy_HomeReady     the spotlight may turn (Home in front, no menu or dialog, the focus not on the hero's
#                      buttons or on a card the hero shows)
#   MRPy_HomeFront     Home in front: Container(id) is read from the window in front, Home's hidden lists
#                      only while Home is
#   MRPy_HomeCard      a card is focused whose item the hero shows (only while the hero follows the cards)
ONLINE = 'System.InternetState'
OSD_VISIBLE = 'Window.IsVisible(videoosd) | Window.IsVisible(fullscreeninfo)'

# --- awards ------------------------------------------------------------------------------------
AWARDS_DB = 'special://home/addons/plugin.video.themoviedb.helper/resources/databases/awards.db'
AW = 'moonrise.heroaw.'
AWARDS = {
    'Academy Awards': 'academy',
    'Golden Globe Awards': 'goldenglobe',
    'BAFTA Awards': 'bafta',
    'Primetime Emmy Awards': 'emmy',
}
AWARD_KEYS = ['%s_awards_%s' % (key, kind) for key in AWARDS.values() for kind in ('won', 'nominated')]
AWARD_QUERY = '''SELECT category.award, nomination.is_winner, COUNT(*)
           FROM nomination JOIN category ON category.tvdb_id=nomination.category_id
           WHERE nomination.tmdb_type=? AND nomination.tvdb_id IN (
               SELECT tvdb_id FROM item WHERE tmdb_type=? AND tmdb_id=?)
           GROUP BY category.award, nomination.is_winner'''



# ==============================================================================================
# dark art under the hero buttons (formerly moonrise_artdark.py)
# ==============================================================================================
# Is the artwork dark where the hero's buttons sit? Then the skin lifts the button bar and the
# Regie/Genre chip to a lighter tone, so they do not sink into black art.
#
# No loop of its own: the loops that already run there call DarkArt.update() -
# moonrise_home.py on Home, moonrise_studio.py in the info dialog. The art each hero shows is read
# from a hidden label with id ART_LABEL (Control.GetLabel, so the window in front decides): the home
# hero (Includes_Home.xml, Home_Hero) and the video info hero (Includes_VideoInfo.xml, VidInfo_Hero).
# The average brightness of the corner under the buttons (REGION, as a share of the art box, mapped
# through the "scale" crop of that box) decides:
#
#     Window(Home).Property(moonrise.dark.home)   '1' while the home hero art is dark there
#     Window(Home).Property(moonrise.dark.info)   '1' while the info dialog art is dark there
#
# Needs PIL (script.module.pil, which TMDb Helper depends on); without it nothing is set and the
# bar keeps its normal tone.
ART_LABEL = 9198
HOME_PROP, HOME_ASPECT = 'moonrise.dark.home', 980.0 / 468.0
INFO_PROP, INFO_ASPECT = 'moonrise.dark.info', 980.0 / 520.0
# the corner under the buttons and the chip, as a share of the art box (x0, y0, x1, y1):
# buttons/chip span about x 1170-1640 of the box 700-1680 and y 75-93 % of its height
REGION = (0.48, 0.74, 0.96, 0.95)
# average brightness (0-255) below which the bar would vanish into the art
DARK_BELOW = 56


def corner_brightness(path, box_aspect):
    """Average brightness (0-255) of REGION of the art as the skin shows it, or None."""
    try:
        img = open_image(path)
        img.draft('L', (320, 320))  # JPEG: decode at reduced size
        img = img.convert('L')
        w, h = img.size
        img_aspect = float(w) / h
        x0, y0, x1, y1 = REGION
        # aspectratio "scale": the art fills the box, the overhang is cut off evenly on both sides
        if img_aspect > box_aspect:   # wider than the box: sides cut
            k = box_aspect / img_aspect
            x0, x1 = 0.5 + (x0 - 0.5) * k, 0.5 + (x1 - 0.5) * k
        else:                         # taller than the box: top and bottom cut
            k = img_aspect / box_aspect
            y0, y1 = 0.5 + (y0 - 0.5) * k, 0.5 + (y1 - 0.5) * k
        crop = img.crop((int(x0 * w), int(y0 * h), max(int(x1 * w), int(x0 * w) + 1), max(int(y1 * h), int(y0 * h) + 1)))
        value = sum(i * n for i, n in enumerate(crop.histogram())) / float(crop.size[0] * crop.size[1])
        img.close()
        return value
    except Exception as exc:  # no PIL, unreadable image, ...
        xbmc.log('moonrise_home (dark art): no brightness for %s (%s)' % (path, exc), xbmc.LOGDEBUG)
        return None


class DarkArt(object):
    """Keeps one Window(Home).Property(moonrise.dark.*) in step with the art of one hero."""

    def __init__(self, home, prop, aspect):
        self.home = home
        self.prop = prop
        self.aspect = aspect
        self.shown = None   # art path the property was last set for
        self.cache = {}

    def update(self, path=None):
        """Call while the hero's window is in front: one label read (none when the caller has read
        Control.GetLabel(ART_LABEL) already and passes it as path), PIL only for new art."""
        if path is None:
            path = xbmc.getInfoLabel('Control.GetLabel(%d)' % ART_LABEL)
        if not path or path == self.shown:
            return
        if path not in self.cache:
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[path] = corner_brightness(path, self.aspect)
        value = self.cache[path]
        self.home.setProperty(self.prop, '1' if value is not None and value < DARK_BELOW else '')
        self.shown = path

log = logger('moonrise_home')


# ==============================================================================================
# cache
# ==============================================================================================
class Cache(object):
    """{key: {'t': saved, 'r': {ratings} | None, 'rt': saved, 'tr': url | '' , 'trt': saved}}"""

    def __init__(self):
        self.path = xbmcvfs.translatePath(CACHE_FILE)
        self.data = {}
        self.dirty = False
        self.load()

    def load(self):
        self.data = read_items(self.path, CACHE_VERSION)

    def save(self):
        if not self.dirty:
            return
        # the library loop (moonrise_studio.py) keeps a cache of its own: merge, newer entries win
        disk = read_items(self.path, CACHE_VERSION)
        for key, entry in self.data.items():
            old = disk.get(key)
            if not isinstance(old, dict):
                disk[key] = entry
                continue
            for stamp, value in (('rt', 'r'), ('trt', 'tr')):
                if entry.get(stamp, 0) > old.get(stamp, 0):
                    if value == 'r' and old.get('f') and not entry.get('f') and self._fresh(old, 'rt', 'r', TTL_RATINGS):
                        continue  # a full entry is not replaced by a partial one (the service's)
                    old[stamp] = entry[stamp]
                    old[value] = entry.get(value)
                    if value == 'r':
                        old['f'] = entry.get('f', False)
        self.data = disk
        if len(self.data) > CACHE_MAX:
            newest = sorted(self.data.items(), key=lambda kv: -max(kv[1].get('rt', 0), kv[1].get('trt', 0)))
            self.data = dict(newest[:CACHE_MAX])
        try:
            write_items(self.path, CACHE_VERSION, self.data)
            self.dirty = False
        except OSError as exc:
            log('cache not saved (%s)' % exc, xbmc.LOGWARNING)

    def _fresh(self, entry, stamp, value, ttl):
        if not entry or stamp not in entry:
            return False
        age = time.time() - entry[stamp]
        return age < (ttl if entry.get(value) else TTL_EMPTY)

    def ratings(self, key):
        """dict of ratings ({} = nothing found) or None when not cached."""
        entry = self.data.get(key)
        if self._fresh(entry, 'rt', 'r', TTL_RATINGS):
            return entry.get('r') or {}
        return None

    def set_ratings(self, key, ratings, full=False):
        """full: all ratings (a plugin call); else what TMDb Helper's service had, which never
        replaces a full entry that is still fresh."""
        entry = self.data.setdefault(key, {})
        if not full and self.full(key):
            return
        entry.update({'r': ratings or {}, 'rt': time.time(), 'f': full})
        self.dirty = True

    def full(self, key):
        """True when the cached ratings of key are fresh and came from a plugin call (all of them)."""
        entry = self.data.get(key)
        return bool(entry and entry.get('f')) and self._fresh(entry, 'rt', 'r', TTL_RATINGS)

    def trailer(self, key):
        """url ('' = none found) or None when not cached."""
        entry = self.data.get(key)
        if self._fresh(entry, 'trt', 'tr', TTL_TRAILER):
            return entry.get('tr') or ''
        return None

    def set_trailer(self, key, url):
        self.data.setdefault(key, {}).update({'tr': url or '', 'trt': time.time()})
        self.dirty = True


def write_ratings(home, ratings, tmdb_id, src, item=''):
    """item: what the skin compares a focused card with (its path, else its label; see listitem_item)."""
    for name in RATINGS:
        value = (ratings or {}).get(name)
        if value:
            home.setProperty(RT + name, value)
        else:
            home.clearProperty(RT + name)
    if ratings is None:
        home.clearProperty(RT + 'tmdb_id')
        home.clearProperty(RT + 'src')
        home.clearProperty(RT + 'item')
    else:
        home.setProperty(RT + 'item', item or '')
        home.setProperty(RT + 'tmdb_id', tmdb_id or '-')
        home.setProperty(RT + 'src', src)


# TMDb Helper's service: what it has looked up (set before the details), and whether it is done
SVC = 'TMDbHelper.ListItem.'
SVC_DONE = ('String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))'
            ' + String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdatingRatings))')
# read with one info label call each (see moonrise_common.info_labels)
SVC_IDENT = window_labels(*(SVC + name for name in ('monitor.tmdb_id', 'monitor.tmdb_type', 'monitor.season',
                                                    'monitor.episode', 'title', 'tvshowtitle')))
# the item and the ratings last taken from the service ("key#name=value|...")
SVC_LAST = 'moonrise.svc.last'
SVC_RATINGS = window_labels(*(SVC + name for name in RATINGS))


def service_key(tmdb_id, tmdb_type, season, episode):
    """The cache key (as listitem_item / hero_item build it) of the item TMDb Helper's service shows."""
    if not tmdb_id or not tmdb_type:
        return None
    tmdb_type = 'movie' if tmdb_type == 'movie' else 'tv'
    key = '%s:%s' % (tmdb_type, tmdb_id)
    if tmdb_type == 'tv' and season:
        key += ':s%s' % season + ('e%s' % episode if episode else '')
    return key


def service_matches(key):
    """True when the service's item is the one behind key (an id key, or a title query key)."""
    tmdb_id, tmdb_type, season, episode, title, show = info_labels(*SVC_IDENT)
    if not key.startswith('q:'):
        return service_key(tmdb_id, tmdb_type, season, episode) == key
    rest = key[2:].split(':', 1)[1]
    name, last = rest.rsplit(':', 1)
    if last.startswith('s') and last[1:2].isdigit():  # season / episode of a show without a TMDb id
        part = 's%s' % season + ('e%s' % episode if episode else '')
        return part == last and show.lower() == name
    return title.lower() == name


class ServiceRatings(object):
    """The ratings TMDb Helper's service has written for the item behind key: a dict once the
    service has finished it (two looks in a row, so a ratings thread that is only starting is
    not taken for a finished one), else None."""

    def __init__(self, home):
        self.home = home
        self.key = None
        self.seen = 0
        self.before = None   # the ratings standing there while the service was still on another item

    def _read(self):
        got = dict((name, value) for name, value in zip(RATINGS, info_labels(*SVC_RATINGS)) if value)
        return got, '|'.join('%s=%s' % pair for pair in sorted(got.items()))

    def poll(self, key):
        matches = service_matches(key)
        if key != self.key:
            self.key, self.seen = key, 0
            self.before = None if matches else self._read()[1]
        if matches and xbmc.getCondVisibility(SVC_DONE):
            self.seen += 1
        else:
            self.seen = 0
        if self.seen < 2:
            return None
        got, sig = self._read()
        # TMDb Helper names the new item (monitor.*) before it replaces the ratings, and its "updating"
        # flags can be clear for a moment in between: then the previous item's ratings still stand there
        # and would be taken (and cached for days) as this item's. Two titles with the very same set of
        # several ratings do not happen: such an answer is the previous one, so wait (FETCH_TIMEOUT).
        # Compared with what stood there before the service turned to this item, and with the ratings
        # last taken (kept on the window, so the Home loop and the library loop, moonrise_studio.py, both see it).
        last_key, _sep, last_sig = self.home.getProperty(SVC_LAST).partition('#')
        if len(got) > 1 and (sig == self.before or (last_key != key and sig == last_sig)):
            return None
        self.home.setProperty(SVC_LAST, '%s#%s' % (key, sig))
        return got


def read_list(list_id):
    """The first item of a hidden data list as ratings dict (one info label call for all ratings)."""
    values = info_labels(*('Container(%d).ListItem(0).Property(%s)' % (list_id, name) for name in RATINGS))
    return dict((name, value) for name, value in zip(RATINGS, values) if value)


class Fetch(object):
    """One plugin call through a hidden list: path written to a property, result read back."""

    def __init__(self, home, prop, list_id):
        self.home = home
        self.prop = prop
        self.list_id = list_id
        self.key = None
        self.began = 0.0

    @property
    def busy(self):
        return self.key is not None

    def start(self, key, path):
        self.key = key
        self.began = time.time()
        self.home.setProperty(self.prop, path)

    def stop(self):
        self.key = None
        self.home.clearProperty(self.prop)

    def pause(self, secs):
        """Another window is in front: the list cannot be read, the timeout waits too."""
        if self.key is not None:
            self.began += secs

    def poll(self):
        """None while loading, else 'done' / 'empty' / 'timeout'."""
        if self.key is None:
            return None
        waited = time.time() - self.began
        if waited < 0.3 or xbmc.getCondVisibility('Container(%d).IsUpdating' % self.list_id):
            return 'timeout' if waited > FETCH_TIMEOUT else None
        if xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % self.list_id):
            return 'done'
        # not updating, no items: the list may not have started yet; empty after a grace
        return 'empty' if waited > 2.5 else None


def details_path(tmdb_type, tmdb_id):
    return '%s?info=details&tmdb_type=%s&tmdb_id=%s&ratings=true' % (PLUGIN, tmdb_type, tmdb_id)


def videos_path(tmdb_type, tmdb_id):
    return '%s?info=videos&nextpage=false&tmdb_type=%s&tmdb_id=%s' % (PLUGIN, tmdb_type, tmdb_id)


# ==============================================================================================
# awards
# ==============================================================================================
def awards_db():
    path = xbmcvfs.translatePath(AWARDS_DB)
    return path if os.path.exists(path) else None


def get_awards(path, tmdb_type, tmdb_id):
    counts = {}
    if not path or not tmdb_type or not tmdb_id:
        return counts
    try:
        uri = Path(path).as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            rows = connection.execute(AWARD_QUERY, (tmdb_type, tmdb_type, int(tmdb_id))).fetchall()
    except (sqlite3.Error, ValueError) as exc:
        log('awards: %s' % exc, xbmc.LOGWARNING)
        return counts
    for award, is_winner, count in rows:
        key = AWARDS.get(award)
        if key:
            counts['%s_awards_%s' % (key, 'won' if is_winner else 'nominated')] = count
    return counts


def write_awards(home, tmdb_id, counts):
    for key in AWARD_KEYS:
        if counts.get(key):
            home.setProperty(AW + key, str(counts[key]))
        else:
            home.clearProperty(AW + key)
    if tmdb_id:
        home.setProperty(AW + 'tmdb_id', tmdb_id)
    else:
        home.clearProperty(AW + 'tmdb_id')


# ==============================================================================================
# Home
# ==============================================================================================
def rotate_interval():
    value = xbmc.getInfoLabel('Skin.String(moonrise.herorotate)').strip()
    if not value:
        return 10
    try:
        return max(0, int(value))
    except ValueError:
        return 10


# a focused card on Home (9120, 9140): film, show, season or episode. The hero shows it ("card hero",
# $EXP[Home_CardHero] + $EXP[VidInfo_RCard]); its ratings come from this cache too, so the previous ones
# stay while it loads. Seasons and episodes: TMDb Helper's details of that season / episode of the show
# (by the show's TMDb id when the item has it, else by the show's title).
CARD_ITEMS = {}  # cache key -> (plugin path or None, what the skin compares the card with)
# the focused item's labels listitem_item() needs, read with one info label call
LISTITEM = ('ListItem.FileNameAndPath', 'ListItem.Label', 'ListItem.DBType', 'ListItem.UniqueID(tmdb)',
            'ListItem.Title', 'ListItem.Year', 'ListItem.Property(tvshow.tmdb_id)', 'ListItem.TVShowTitle',
            'ListItem.Season', 'ListItem.Episode')
# what one tick of the Home loop looks at: the spotlight's position, the probe of the spotlight item
# (hero_key) and of a focused card (its path, else its label), the focused item's TMDb id, the spotlight
# item's own trailer, the art under the button bar (DarkArt), who wrote the ratings last (src), the
# item TMDb Helper's service has answered for, and the conditions (MRPy_*, see above)
TICK_LABELS = (('Container(%d).CurrentItem' % HERO, 'Container(%d).ListItem(0).UniqueID(tmdb)' % HERO,
                'Container(%d).ListItem(0).DBType' % HERO, 'ListItem.FileNameAndPath', 'ListItem.Label',
                'ListItem.UniqueID(tmdb)', 'Container(%d).ListItem.Trailer' % HERO, 'Control.GetLabel(%d)' % ART_LABEL)
               + window_labels(RT + 'src', SVC + 'tmdb_id')
               + ('$VAR[MRPy_HomeFront]', '$VAR[MRPy_HomeReady]', '$VAR[MRPy_HomeCard]', '$VAR[MRPy_HomeRowsLost]'))


def listitem_item():
    """(key, type, id) of the focused item (ListItem.*): film, show, season or episode. The plugin
    path (None: nothing to ask TMDb) and the item's identity (path, else label: $EXP[VidInfo_RCardIs])
    go to CARD_ITEMS[key]. Also used by moonrise_studio.py for the video library."""
    file_path, label, dbtype, uid, title, year, show_id, show, season, episode = info_labels(*LISTITEM)
    ident = file_path or label
    path = None
    tmdb_type, tmdb_id = None, None
    if dbtype in ('movie', 'tvshow'):
        tmdb_type = 'movie' if dbtype == 'movie' else 'tv'
        tmdb_id = uid
        if tmdb_id:
            key = '%s:%s' % (tmdb_type, tmdb_id)
            path = details_path(tmdb_type, tmdb_id)
        elif title:  # no TMDb id: TMDb Helper looks it up by title and year
            key = 'q:%s:%s:%s' % (tmdb_type, title.lower(), year)
            path = '%s?info=details&tmdb_type=%s&query=%s&year=%s&ratings=true' % (
                PLUGIN, tmdb_type, quote(title, safe=''), year)
    elif dbtype in ('season', 'episode'):
        tmdb_type, tmdb_id = dbtype, show_id
        part = 's%s' % season + ('e%s' % episode if dbtype == 'episode' else '')
        extra = '&season=%s' % season + ('&episode=%s' % episode if dbtype == 'episode' else '')
        if season and (dbtype == 'season' or episode):
            if tmdb_id:
                key = 'tv:%s:%s' % (tmdb_id, part)
                path = '%s?info=details&tmdb_type=tv&tmdb_id=%s%s&ratings=true' % (PLUGIN, tmdb_id, extra)
            elif show:
                key = 'q:tv:%s:%s' % (show.lower(), part)
                path = '%s?info=details&tmdb_type=tv&query=%s%s&ratings=true' % (PLUGIN, quote(show, safe=''), extra)
    if not path:  # nothing to ask TMDb for: no ratings (the skin shows the Kodi rating)
        tmdb_type, tmdb_id = None, None
        key = 'none:%s' % ident
    if len(CARD_ITEMS) > 500:
        CARD_ITEMS.clear()
    CARD_ITEMS[key] = (path, ident)
    return key, tmdb_type, tmdb_id


def hero_key(tmdb_id, dbtype):
    """(key, type, id) of a spotlight item from its TMDb id and DBType, or Nones."""
    tmdb_type = {'movie': 'movie', 'tvshow': 'tv'}.get(dbtype)
    if not tmdb_id or not tmdb_type:
        return None, None, None
    return '%s:%s' % (tmdb_type, tmdb_id), tmdb_type, tmdb_id


def hero_item(offset=0):
    label = 'Container(%d).ListItem(%d).' % (HERO, offset)
    return hero_key(*info_labels(label + 'UniqueID(tmdb)', label + 'DBType'))


def home_main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    cache = Cache()
    db = awards_db()
    fetch = Fetch(home, RT + 'path', 9102)  # the spotlight's fallback when the service does not answer
    service = ServiceRatings(home)
    trailer = Fetch(home, TR + 'path', 9157)

    away = 0.0
    waited = 0.0       # rotation timer
    last_pos = None
    item = None        # (key, type, id) of the item the hero shows: the spotlight item or a focused card
    is_card = False
    item_ident = ''    # the card's identity (the same film can sit on two cards: each its own)
    card_path, ident = None, ''
    since = 0.0        # when it became the spotlight item
    done_ratings = done_trailer = done_awards = None
    fetch_tried = None
    last_save = time.time()

    tmdb_wait = [None, 0.0]  # TMDb Helper's service for the focused card: (tmdb id, since)
    tmdb_settled = None      # uid the service answered for or that is marked as timed out: not read again
    # Each getInfoLabel / getCondVisibility takes Kodi's GUI lock and competes with drawing. While the
    # focus or the spotlight moves, a tick reads only what tells it so (the probe); the item behind it is
    # read once the probe has stood still for a tick, and only again when the probe changes.
    probe = read_probe = None
    token_at = 0.0
    dark_at = 0.0          # at idle the art under the button bar is looked at only this often
    dark = DarkArt(home, HOME_PROP, HOME_ASPECT)
    now = time.time()
    tick_at = now          # when the last tick ran: timers count the real time between ticks
    activity = now         # last time something changed (focus, spotlight item, a plugin call)
    slow_due = 0.0         # settings are read again from then on
    secs = 10
    ratings_on = trailer_on = True
    last_uid = None
    rows_at = None if home.getProperty(ROWS) else now + ROWS_MAX  # when the second page may load
    write_ratings(home, None, None, 'hero')
    home.clearProperty(TR + 'url')
    home.clearProperty(TR + 'tmdb_id')
    resting = False

    while not monitor.abortRequested():
        now = time.time()
        if now - token_at >= TOKEN_EVERY:
            token_at = now
            if home.getProperty(TOKEN) != token:
                break
        dt, tick_at = now - tick_at, now

        # --- rest: one condition per tick until a key is pressed or the spotlight is about to rotate
        if resting:
            due = secs > 0 and secs - (waited + dt) < REST_LEAD
            if not due and flag('MRPy_HomeRest'):
                if secs > 0:
                    waited += dt
                if monitor.waitForAbort(IDLE_TICK):
                    break
                continue
            resting = False
            home.clearProperty(PAUSE)
            activity = now
        # one info label call for everything this tick reads (TICK_LABELS)
        (pos, hero_id, hero_type, li_path, li_label, li_uid, hero_trailer, dark_art,
         rt_src, svc_id, front, ready, card_on, rows_lost) = info_labels(*TICK_LABELS)
        front, ready, card_on, rows_lost = front == '1', ready == '1', card_on == '1', rows_lost == '1'
        # Home in front implies Window.IsActive(home): the condition only while something covers Home
        if front or xbmc.getCondVisibility('Window.IsActive(home)'):
            away = 0.0
        else:
            away += dt
            if away > 3:
                break
            # Home is not shown (e.g. the library opened): touch nothing until this loop ends, above all
            # not the ratings the library writes meanwhile (src "lib"), which the item section below
            # would clear for the hero
            if monitor.waitForAbort(TICK):
                break
            continue

        # --- settings: rarely --------------------------------------------------------------
        if now >= slow_due:
            slow_due = now + SLOW_EVERY
            secs = rotate_interval()
            ratings_on = xbmc.getCondVisibility(RATINGS_ON)
            trailer_on = xbmc.getCondVisibility(TRAILER_ON)

        # --- spotlight rotation ------------------------------------------------------------
        if pos != last_pos:
            activity = now
        if secs <= 0 or pos != last_pos or not ready:
            last_pos = pos
            waited = 0.0
        elif waited >= secs:
            xbmc.executebuiltin('Control.Move(%d,1)' % HERO)
            waited = 0.0
        else:
            waited += dt

        # --- the item the hero shows: a focused card, else the spotlight item ----------------------
        # looked at only while Home is in front. With a dialog over it (the menu, the library panel, ...)
        # Container(9101), ListItem and Control.HasFocus read here ask that dialog first (Kodi looks in the
        # topmost modal dialog before Home), so the spotlight read as empty and its ratings were cleared
        # under the dialog. Meanwhile the hero keeps its item, as the library loop does (LIB_FRONT)
        if front:
            if card_on:
                now_probe = ('card', li_path or li_label)
            elif not hero_type and item is not None:
                # the spotlight read as nothing at all (no DBType: not even an item without a TMDb id).
                # Then the labels came from a dialog over Home (the system menu on OK on the clock), not
                # from the spotlight: the item stays. Taken as a new item without a key, it cleared the
                # ratings under the dialog (moonrise.rt.*), while the awards stayed (done_awards is reset
                # on every new item), and the cached ratings only came back once the dialog closed.
                # A spotlight item really without DBType shows no ratings row anyway (VidInfo_RatingsOn)
                now_probe = probe
            else:
                now_probe = ('hero', hero_key(hero_id, hero_type))
            if now_probe != probe:
                # still moving: nothing more this tick (the hero follows once the focus rests)
                probe = now_probe
                activity = now
                if monitor.waitForAbort(TICK):
                    break
                continue
        elif item is None:
            # nothing read yet: wait until Home is in front
            if monitor.waitForAbort(TICK):
                break
            continue
        if front and (probe != read_probe or item is None):
            read_probe = probe
            card = listitem_item() if card_on else None
            current = card or (hero_item() if card_on else probe[1])
            if not current[0] and item is not None and not flag('MRPy_HomeFront'):
                # a dialog opened between the probe and this read and answered it: keep the item (and
                # read it again once Home is in front)
                current, read_probe = item, None
            else:
                is_card = card is not None
        else:
            current = item
        now_ident = (CARD_ITEMS.get(current[0], (None, ''))[1] if is_card else '') if current is not item else item_ident
        # the library or the info dialog (moonrise_studio.py, src "lib" / "info") wrote the ratings meanwhile: write them again
        lib_wrote = rt_src in ('lib', 'info')
        if lib_wrote:
            write_ratings(home, None, None, 'hero')  # once: an uncached title then waits as usual
        if current != item or now_ident != item_ident or lib_wrote:
            item, item_ident = current, now_ident
            since = now
            activity = now
            done_ratings = done_trailer = done_awards = None
            key, tmdb_type, tmdb_id = item
            # cached: shown at once. Not cached yet: the previous item's ratings stay until the new ones
            # are there (the skin shows them only while nothing newer exists, see VidInfo_RHeroList),
            # so the row never goes empty while switching titles. No TMDb id: nothing to show.
            card_path, ident = CARD_ITEMS.get(key, (None, '')) if is_card else (None, '')
            cached = cache.ratings(key) if key else None
            if is_card and not card_path:
                write_ratings(home, {}, None, 'hero', ident)  # nothing to ask TMDb: the Kodi rating
                done_ratings = key
            elif cached is not None:
                write_ratings(home, cached, tmdb_id, 'hero', ident)
                done_ratings = key
            elif not key:
                write_ratings(home, None, None, 'hero')
            # the trailer button belongs to the spotlight only: a card leaves it alone
            url = cache.trailer(key) if key and not is_card else None
            if url is not None:
                home.setProperty(TR + 'url', url)
                home.setProperty(TR + 'tmdb_id', tmdb_id)
                done_trailer = key
            elif not is_card:
                home.clearProperty(TR + 'url')
                home.clearProperty(TR + 'tmdb_id')
        key, tmdb_type, tmdb_id = item
        settled = key and now - since >= SETTLE

        if not front:
            for job in (fetch, trailer):
                job.pause(dt)
        else:
            if now - activity < IDLE_AFTER or now >= dark_at:
                dark_at = now + DARK_EVERY
                dark.update(dark_art)  # button bar over dark art: PIL only for new art
            if rows_at is not None:
                if xbmc.getCondVisibility(ROWS_NOW):
                    rows_at = now
                elif rows_at - now > ROWS_AFTER and xbmc.getCondVisibility(HERO_LOADED):
                    rows_at = now + ROWS_AFTER
        if rows_at is not None and now >= rows_at:
            home.setProperty(ROWS, '1')
            rows_at = None
        elif rows_at is None and rows_lost:
            rescue = xbmc.getInfoLabel('$VAR[Home_RowsRescue]')
            xbmc.executebuiltin(rescue if rescue.startswith('SetFocus(') else 'SetFocus(9000)')

        # awards (local database): written together with the ratings, so both switch at the same time
        if key and done_awards != key and (done_ratings == key or not ratings_on):
            done_awards = key
            if ratings_on and tmdb_type in ('movie', 'tv') and tmdb_id:
                write_awards(home, tmdb_id, get_awards(db, tmdb_type, tmdb_id))
            elif ratings_on:
                write_awards(home, None, {})  # seasons, episodes: no award counts
        elif not key and done_awards is not None:
            done_awards = None
            write_awards(home, None, {})

        # ratings: from TMDb Helper's service, which looks the item up anyway; the spotlight falls back
        # to a plugin call of its own when the service has not answered within FETCH_TIMEOUT seconds
        if key and done_ratings != key and ratings_on and front and not fetch.busy:
            got = service.poll(key)
            if got is not None:
                if got:  # an empty answer may only mean the service was not done: show it, do not cache it
                    cache.set_ratings(key, got)
                write_ratings(home, got, tmdb_id, 'hero', ident)
                done_ratings = key  # the rest: the plugin call below (UPGRADE_AFTER)
            elif now - since >= FETCH_TIMEOUT and fetch_tried != key:
                fetch_tried = key
                if is_card:
                    write_ratings(home, {}, tmdb_id, 'hero', ident)  # the Kodi rating, not cached
                    done_ratings = key
                else:
                    fetch.start(key, details_path(tmdb_type, tmdb_id))
        # all ratings: one plugin call for a title whose ratings are shown but not all there (the service's,
        # or a partial cache entry written by the library loop), once it has stood UPGRADE_AFTER seconds
        if (key and done_ratings == key and ratings_on and front and not fetch.busy and fetch_tried != key
                and now - since >= UPGRADE_AFTER and not cache.full(key)):
            fetch_tried = key
            path = CARD_ITEMS.get(key, (None, ''))[0] if is_card else (details_path(tmdb_type, tmdb_id) if tmdb_id else None)
            if path:
                fetch.start(key, path)
        if fetch.busy and front:
            state = fetch.poll()
            if state:
                result = read_list(9102) if state == 'done' else {}
                # what the service had stays where the plugin call has nothing of its own
                merged = dict(cache.ratings(fetch.key) or {})
                merged.update(result)
                # an error (timeout, offline) is shown as "nothing" (the Kodi rating) but not cached
                if state == 'done' or (state == 'empty' and xbmc.getCondVisibility(ONLINE)):
                    cache.set_ratings(fetch.key, merged, full=True)
                if fetch.key == key:
                    write_ratings(home, merged, tmdb_id, 'hero', ident)
                    done_ratings = key
                fetch.stop()
            elif fetch.key != key and now - fetch.began > 1.0:
                fetch.stop()  # the spotlight moved on: drop it

        # trailer (only when the item has no trailer of its own)
        if (settled and front and not is_card and done_trailer != key and not trailer.busy and trailer_on
                and not hero_trailer):  # hero_trailer is read from Home only while it is in front
            trailer.start(key, videos_path(tmdb_type, tmdb_id))
        if trailer.busy and front:
            state = trailer.poll()
            if state:
                url = ''
                if state == 'done':
                    url = xbmc.getInfoLabel('Container(9157).ListItemAbsolute(0).FileNameAndPath')
                if state == 'done' or (state == 'empty' and xbmc.getCondVisibility(ONLINE)):
                    cache.set_trailer(trailer.key, url)
                if trailer.key == key:
                    home.setProperty(TR + 'url', url)
                    home.setProperty(TR + 'tmdb_id', tmdb_id)
                    done_trailer = key
                trailer.stop()
            elif trailer.key != key and now - trailer.began > 1.0:
                trailer.stop()

        # focused card (not the spotlight): TMDb Helper's service has not answered -> Kodi rating
        if front and ratings_on:
            uid = li_uid  # read with the tick's labels
            if uid != last_uid:
                last_uid, activity = uid, now
            if not uid or uid == tmdb_settled:
                tmdb_wait[0] = None
            elif svc_id == uid:
                tmdb_wait[0], tmdb_settled = None, uid
            elif uid != tmdb_wait[0]:
                tmdb_wait[:] = [uid, now]
            elif now - tmdb_wait[1] >= FETCH_TIMEOUT:
                if home.getProperty('moonrise.tmdb.timeout') != uid:
                    home.setProperty('moonrise.tmdb.timeout', uid)
                tmdb_wait[0], tmdb_settled = None, uid

        if cache.dirty and now - last_save > 10:
            cache.save()
            last_save = now
        # short ticks while something moves or waits: a plugin call, an item settling, rotation due soon
        busy = (fetch.busy or trailer.busy or (key and ratings_on and done_ratings != key and front)
                or (key and not settled) or rows_at is not None
                or (secs > 0 and secs - waited < IDLE_TICK))
        if busy:
            activity = now
        elif now - activity >= IDLE_AFTER and flag('MRPy_HomeRest'):
            resting = True
            if not xbmc.getCondVisibility(FANART_CYCLE):
                home.setProperty(PAUSE, 'True')
            if cache.dirty:
                cache.save()
                last_save = now
        if monitor.waitForAbort(TICK if now - activity < IDLE_AFTER else IDLE_TICK):
            break

    if resting:
        home.clearProperty(PAUSE)
    cache.save()
    for job in (fetch, trailer):
        job.stop()
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


# ==============================================================================================
# Video OSD / fullscreen info
# ==============================================================================================
def player_item():
    """(cache key, plugin path, tmdb id) for the playing video, or Nones."""
    tmdb_id, title, year, show = info_labels('VideoPlayer.UniqueID(tmdb)', 'VideoPlayer.Title',
                                             'VideoPlayer.Year', 'VideoPlayer.TvShowTitle')
    if xbmc.getCondVisibility('VideoPlayer.Content(movies)'):
        if tmdb_id:
            return 'movie:%s' % tmdb_id, details_path('movie', tmdb_id), tmdb_id
        if title:
            path = '%s?info=details&tmdb_type=movie&query=%s&year=%s&ratings=true' % (
                PLUGIN, quote(title, safe=''), year)
            return 'q:movie:%s:%s' % (title.lower(), year), path, ''
    elif xbmc.getCondVisibility('VideoPlayer.Content(episodes)'):
        if show:
            path = '%s?info=details&tmdb_type=tv&query=%s&ratings=true' % (PLUGIN, quote(show, safe=''))
            return 'q:tv:%s' % show.lower(), path, ''
    return None, None, None


def player_main():
    """The OSD sets moonrise.player.token to "pending" before starting this; while the token is set
    the skin's Kodi-rating fallback waits (no flash before TMDb answers)."""
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(PLAYER_TOKEN, token)
    try:
        _player(home, token)
    finally:
        if home.getProperty(PLAYER_TOKEN) == token:
            home.clearProperty(PLAYER_TOKEN)


def _player(home, token):
    monitor = xbmc.Monitor()

    # awards (movies with a TMDb id)
    tmdb_id = xbmc.getInfoLabel('VideoPlayer.UniqueID(tmdb)')
    if (xbmc.getCondVisibility(OSD_RATINGS_ON + ' + VideoPlayer.Content(movies)') and tmdb_id
            and home.getProperty(AW + 'tmdb_id') != tmdb_id):
        write_awards(home, tmdb_id, get_awards(awards_db(), 'movie', tmdb_id))

    playing = xbmc.getInfoLabel('Player.FilenameAndPath')
    home.clearProperty(PLAYER_DONE)
    key, path, tmdb_id = None, None, None
    if xbmc.getCondVisibility(OSD_RATINGS_ON) and not xbmc.getCondVisibility('VideoPlayer.HasEpg'):
        key, path, tmdb_id = player_item()
    cache = Cache() if key else None
    cached = cache.ratings(key) if key else None
    # an empty cache entry (e.g. taken from TMDb Helper's service before it had the ratings) is not
    # trusted here: the OSD asks TMDb Helper itself, once per file (MROSD_PlayerDone)
    # no key: written as "nothing" (not cleared), so moonrise.rt.src stays "player" (MROSD_PlayerDone)
    write_ratings(home, (cached or None) if key else {}, tmdb_id, 'player')
    if cached or not key:
        home.clearProperty(RT + 'osdpath')  # nothing to fetch: no plugin call
        home.setProperty(PLAYER_DONE, playing)
        return

    fetch = Fetch(home, RT + 'osdpath', 9102)
    fetch.start(key, path)
    while not monitor.abortRequested():
        if home.getProperty(PLAYER_TOKEN) != token:
            break
        state = fetch.poll()
        if state == 'done':
            result = read_list(9102)
            cache.set_ratings(key, result, full=True)
            cache.save()
            write_ratings(home, result, tmdb_id, 'player')
            home.setProperty(PLAYER_DONE, playing)
            fetch.stop()
            break
        if state in ('empty', 'timeout'):
            # nothing readable: no ratings, an error, or the OSD's list cannot be read from a script
            # (Container(id) looks at the active window). The skin reads list 9102 itself
            # ($EXP[VidInfo_ROSDList]), so keep the path and cache nothing. The token (= "TMDb still
            # loading", no Kodi fallback yet) stays until FETCH_TIMEOUT, then the Kodi rating shows.
            write_ratings(home, None, None, 'player')
            while (time.time() - fetch.began < FETCH_TIMEOUT and home.getProperty(PLAYER_TOKEN) == token
                   and xbmc.getCondVisibility(ONLINE) and not monitor.waitForAbort(TICK)):
                pass
            fetch.key = None
            break
        if not xbmc.getCondVisibility(OSD_VISIBLE):
            break  # closed before the result came: the next opening tries again
        if monitor.waitForAbort(TICK):
            break
    if fetch.busy:
        fetch.stop()


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'player':
        player_main()
    else:
        home_main()

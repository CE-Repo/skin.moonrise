"""Reviews for the info dialog, in every language that is there (Kodi's language first, then English).

TMDb Helper asks TMDb for reviews in Kodi's language only, and TMDb filters reviews by that language,
so most titles showed one review or none (nearly all reviews on TMDb are English). This loop fetches
them itself, while the info dialog is open, and writes them to Window(Home):

    moonrise.reviews.count        number of reviews (0 while none / loading)
    moonrise.reviews.loading      '1' while they are fetched
    moonrise.review.<n>.author    n = 1 .. MAX
    moonrise.review.<n>.text
    moonrise.review.<n>.rating    "8.0" or empty
    moonrise.review.<n>.date      "24.12.2023" or empty

The static list 9470 in Includes_VideoInfo.xml (VidInfo_ReviewItems) shows them. TMDb Helper's own
API key is read from its add-on folder, so nothing has to be set up.

Found reviews are also kept in Window(Home).Property(moonrise.reviews.cache) (JSON, the last CACHE_ITEMS
titles), so opening the same title again in this Kodi session asks TMDb nothing. Titles without reviews
(or a failed request) are not kept there and are asked for again next time, as before.
RunScript(special://skin/scripts/moonrise_reviews.py)   (DialogVideoInfo.xml onload)
"""
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import urlopen

import xbmc
import xbmcgui
import xbmcvfs

HOME = 10000
TOKEN = 'moonrise.reviews.token'
TICK = 0.33           # while the item changes
IDLE_AFTER = 3.0      # nothing changed this long: look only every IDLE_TICK seconds
IDLE_TICK = 1.0
MAX = 20
TIMEOUT = 10
API = 'https://api.themoviedb.org/3/'
KEY_FILE = 'special://home/addons/plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api/api_keys/tmdb.py'
FIELDS = ('author', 'text', 'rating', 'date')
CACHE_PROP = 'moonrise.reviews.cache'
CACHE_ITEMS = 12  # review texts are long: keep the property small


def _api_key():
    try:
        with xbmcvfs.File(KEY_FILE) as handle:
            source = handle.read()
        match = re.search(r"API_KEY\s*=\s*'([0-9a-f]{32})'", source)
        return match.group(1) if match else ''
    except Exception:
        return ''


def _get(key, path, **params):
    params['api_key'] = key
    try:
        with urlopen(API + path + '?' + urlencode(params), timeout=TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        xbmc.log('moonrise_reviews: %s failed (%s)' % (path, exc), xbmc.LOGDEBUG)
        return {}


def _info(name):
    return xbmc.getInfoLabel('ListItem.' + name)


def current_item():
    """(tmdb type, what identifies it) of the dialog's item, or None for items without reviews."""
    dbtype = _info('DBType')
    if dbtype == 'movie':
        return ('movie', _info('UniqueID(tmdb)'), _info('IMDBNumber'), _info('Title'), _info('Year'))
    if dbtype == 'tvshow':
        return ('tv', _info('UniqueID(tmdb)'), '', _info('Title'), _info('Year'))
    if dbtype in ('season', 'episode'):
        return ('tv', _info('Property(tvshow.tmdb_id)'), '', _info('TVShowTitle'), '')
    return None


def resolve(key, item):
    """The TMDb id of the item: its own, else found by IMDb number, else by title (and year)."""
    tmdb_type, tmdb_id, imdb, title, year = item
    if tmdb_id.isdigit():
        return tmdb_id
    if imdb.startswith('tt'):
        found = _get(key, 'find/' + imdb, external_source='imdb_id').get(tmdb_type + '_results') or []
        if found:
            return str(found[0]['id'])
    if title:
        params = {'query': title}
        if year.isdigit():
            params['year' if tmdb_type == 'movie' else 'first_air_date_year'] = year
        found = _get(key, 'search/' + tmdb_type, **params).get('results') or []
        if found:
            return str(found[0]['id'])
    return ''


def _clean(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'[B]\1[/B]', text, flags=re.S)
    text = re.sub(r'(?<![\w*])[*_](\S.*?\S|\S)[*_](?![\w*])', r'[I]\1[/I]', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _date(stamp):
    match = re.match(r'(\d{4})-(\d{2})-(\d{2})', stamp or '')
    return '%s.%s.%s' % (match.group(3), match.group(2), match.group(1)) if match else ''


def fetch(key, tmdb_type, tmdb_id):
    """Reviews in Kodi's language first, then English (newest first within each), at most MAX."""
    lang = xbmc.getLanguage(xbmc.ISO_639_1) or 'en'
    reviews, seen = [], set()
    for language in (lang, 'en') if lang != 'en' else ('en',):
        results = _get(key, '%s/%s/reviews' % (tmdb_type, tmdb_id), language=language).get('results') or []
        for review in sorted(results, key=lambda r: r.get('created_at') or '', reverse=True):
            if review.get('id') in seen or not (review.get('content') or '').strip():
                continue
            seen.add(review.get('id'))
            details = review.get('author_details') or {}
            rating = details.get('rating')
            reviews.append({
                'author': review.get('author') or details.get('username') or '',
                'text': _clean(review['content']),
                'rating': '%.1f' % float(rating) if rating else '',
                'date': _date(review.get('created_at')),
            })
    return reviews[:MAX]


def load_cache(home):
    """{item: reviews} kept by earlier runs in this Kodi session."""
    try:
        return dict((tuple(item), reviews) for item, reviews in json.loads(home.getProperty(CACHE_PROP) or '[]'))
    except (ValueError, TypeError):
        return {}


def save_cache(home, cache):
    kept = [[list(item), reviews] for item, reviews in cache.items() if reviews][-CACHE_ITEMS:]
    home.setProperty(CACHE_PROP, json.dumps(kept, separators=(',', ':')))


def show(home, reviews, written):
    """Write the review properties; `written` remembers what is set, so unchanged ones are not written again."""
    values = {'moonrise.reviews.count': str(len(reviews))}
    for n in range(1, MAX + 1):
        review = reviews[n - 1] if n <= len(reviews) else {}
        for field in FIELDS:
            values['moonrise.review.%d.%s' % (n, field)] = review.get(field, '')
    for name, value in values.items():
        if written.get(name) != value:
            written[name] = value
            home.setProperty(name, value)


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    key = _api_key()
    cache = load_cache(home)
    written = {}
    shown = None
    activity = time.time()
    show(home, [], written)
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token or not xbmc.getCondVisibility('Window.IsActive(movieinformation)'):
            break
        # only the info dialog in front: not while a dialog on top of it (context menu, ...) changes ListItem
        if xbmc.getCondVisibility('Window.IsTopMost(movieinformation)'):
            item = current_item()
            if item != shown:
                shown = item
                activity = time.time()
                wanted = item and key and not xbmc.getCondVisibility('Skin.HasSetting(moonrise.info.hide.reviews)')
                if not (wanted and item in cache):  # cached: straight to the reviews, no empty step between
                    show(home, [], written)
                if wanted:
                    if item not in cache:
                        home.setProperty('moonrise.reviews.loading', '1')
                        tmdb_id = resolve(key, item)
                        cache[item] = fetch(key, item[0], tmdb_id) if tmdb_id else []
                        home.clearProperty('moonrise.reviews.loading')
                        if cache[item]:
                            save_cache(home, cache)
                    if home.getProperty(TOKEN) != token:
                        break
                    if current_item() == item:
                        show(home, cache[item], written)
                    else:
                        shown = None
        if monitor.waitForAbort(TICK if time.time() - activity < IDLE_AFTER else IDLE_TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
        home.clearProperty('moonrise.reviews.loading')
        show(home, [], written)


if __name__ == '__main__':
    main()

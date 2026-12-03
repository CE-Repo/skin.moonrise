"""Info dialog helper loop.

- Writes the first studio of the info dialog's item to Window(Home).Property(moonrise.studio.first).
- Lazy loading on person pages: the rows "films", "TV shows" and "behind the camera" load page 1
  (20 titles) at once; the next page is only asked for (Window(Home).Property(moonrise.lazy.<row>))
  once the focus comes within PREFETCH titles of the end of what is loaded. Includes_VideoInfo.xml
  loads page N only while that property is >= N, for the person in Window(Home).Property(moonrise.lazy.id).

RunScript(special://skin/scripts/moonrise_studio.py)
"""
import time

import xbmc
import xbmcgui

HOME = 10000
TOKEN = 'moonrise.studio.token'
TICK = 0.25
SEPARATORS = (' / ', '/')
PAGE = 20
PAGES = 15
PREFETCH = 8
LAZY = 'moonrise.lazy.'
LAZY_ROWS = (('pmovies', 9480), ('ptv', 9485), ('pcrew', 9490))


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def lazy_pages(home):
    """Ask for the next page of a person row once the focus nears the end of what is loaded."""
    if xbmc.getInfoLabel('ListItem.Property(tmdb_type)') != 'person':
        return
    person = xbmc.getInfoLabel('ListItem.UniqueID(tmdb)')
    if not person:
        return
    if home.getProperty(LAZY + 'id') != person:
        for row, _list_id in LAZY_ROWS:
            home.clearProperty(LAZY + row)
        home.setProperty(LAZY + 'id', person)
    for row, list_id in LAZY_ROWS:
        if not xbmc.getCondVisibility('Control.HasFocus(%d)' % list_id):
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
    away = 0.0
    last = None
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            break
        if xbmc.getCondVisibility('Window.IsActive(movieinformation)'):
            away = 0.0
            # ListItem.* resolves to the topmost window, so only read while the info dialog is on top
            topmost = xbmc.getCondVisibility('Window.IsTopMost(movieinformation)')
            studio = xbmc.getInfoLabel('ListItem.Studio') if topmost else last
            if topmost:
                lazy_pages(home)
            if studio != last:
                last = studio
                if studio:
                    home.setProperty('moonrise.studio.first', first_studio(studio))
                    home.setProperty('moonrise.studio.src', studio)
                else:
                    home.clearProperty('moonrise.studio.first')
                    home.clearProperty('moonrise.studio.src')
        else:
            away += TICK
            if away > 3:
                break
        if monitor.waitForAbort(TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


if __name__ == '__main__':
    main()

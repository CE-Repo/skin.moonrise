"""Write the first studio of the info dialog's item to Window(Home).Property(moonrise.studio.first).

RunScript(special://skin/scripts/moonrise_studio.py)
"""
import time

import xbmc
import xbmcgui

HOME = 10000
TOKEN = 'moonrise.studio.token'
TICK = 0.25
SEPARATORS = (' / ', '/')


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

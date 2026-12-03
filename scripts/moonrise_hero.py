"""Advance the Home spotlight (list 9101) every Skin.String(moonrise.herorotate) seconds.

Paused while a card below (9120/9140) has focus: the hero then shows that card's item.

RunScript(special://skin/scripts/moonrise_hero.py)
"""
import time

import xbmc
import xbmcgui

HOME = 10000
HERO = 9101
TOKEN = 'moonrise.herorotate.token'
TICK = 0.5
READY = ('Window.IsActive(home) + !System.HasActiveModalDialog + !System.HasVisibleModalDialog'
         ' + !Window.IsVisible(1151) + !Window.IsVisible(1160) + !Window.IsVisible(1161)'
         ' + !Skin.HasSetting(HideMenu.Movies)'
         ' + Integer.IsGreater(Container(9101).NumItems,1)'
         ' + !Control.HasFocus(9110) + !Control.HasFocus(9111) + !Control.HasFocus(9112)'
         ' + !Control.HasFocus(9101) + !Control.HasFocus(9120) + !Control.HasFocus(9140)')


def interval():
    value = xbmc.getInfoLabel('Skin.String(moonrise.herorotate)').strip()
    if not value:
        return 10
    try:
        return max(0, int(value))
    except ValueError:
        return 10


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    waited = 0.0
    away = 0.0
    last = None
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            break
        # Home closed (a short grace covers the window change while Home opens)
        if xbmc.getCondVisibility('Window.IsActive(home)'):
            away = 0.0
        else:
            away += TICK
            if away > 3:
                break
        secs = interval()
        if secs <= 0:
            break
        current = xbmc.getInfoLabel('Container(%d).CurrentItem' % HERO)
        if current != last or not xbmc.getCondVisibility(READY):
            last = current
            waited = 0.0
        elif waited >= secs:
            xbmc.executebuiltin('Control.Move(%d,1)' % HERO)
            waited = 0.0
            monitor.waitForAbort(TICK)
            last = xbmc.getInfoLabel('Container(%d).CurrentItem' % HERO)
            continue
        if monitor.waitForAbort(TICK):
            break
        waited += TICK
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


if __name__ == '__main__':
    main()

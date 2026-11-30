# -*- coding: utf-8 -*-
"""Moonrise: spotlight auto-advance on Home.

RunScript(special://skin/scripts/moonrise_hero.py)   (Home.xml onload)

Every Skin.String(moonrise.herorotate) seconds (empty = 10, 0 = off) the hero list 9101 moves on to its
next pick (Control.Move wraps). The countdown only runs while Home itself has focus (no dialog on top:
Control.Move acts on the focused window, and id 9101 exists in other windows too), the spotlight has more
than one pick and none of its buttons has focus; a manual change of pick starts it again. The loop ends when
Home closes, the setting is Off, or a newer run (Home opened again) took over.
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
         ' + !Control.HasFocus(9101)')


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
            # read the new item next tick without treating it as a manual change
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

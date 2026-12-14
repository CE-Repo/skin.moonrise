"""Cycle fanart: the big fanart of the focused item changes every few seconds through its extra fanart.

Skin settings > Artwork > "Cycle fanart" (Skin.String(moonrise.fanart.cycle): '' off, else the seconds
per picture). While the focus rests on an item, its pictures are taken from Kodi's own artwork
(fanart, fanart1 ... fanart9; for episodes and seasons tvshow.fanart*, in the music library
artist.fanart*) in a shuffled order: no picture comes twice before all were shown, empty slots are left
out. An item with one fanart only changes nothing. Kodi has the extra pictures only when the scraper
gave them and the artwork settings keep them.

Which item counts is decided by the skin ($VAR[MR_CycleArt0] ... $VAR[MR_CycleArt9] in
Includes_Moonrise.xml): the Home spotlight (Container(9101)), else the focused item (ListItem: a card
on Home, the library, an info dialog). The script writes

    Window(Home).Property(moonrise.fanart.base)   the item's own fanart (what the skin would show)
    Window(Home).Property(moonrise.fanart)        the picture to show instead

and the skin's fanart variables (Home hero, info dialogs, library spotlights) show it only while
moonrise.fanart.base is their own item's fanart, so a stale picture never shows on another item.

Cheap while it runs: one getInfoLabel per tick (the item's base fanart); the ten slots are read once per
item, after it has rested for one interval. During full screen video it sleeps. It ends when the
setting is switched off, a newer run takes over (moonrise.fanart.token) or Kodi quits.

RunScript(special://skin/scripts/moonrise_fanart.py)   (Home.xml, MyVideoNav.xml, MyMusicNav.xml, settings)
"""
import random
import time

import xbmc
import xbmcgui

HOME = 10000
TOKEN = 'moonrise.fanart.token'
VERSION = 'moonrise.fanart.version'
SKIN_VERSION = 'System.AddonVersion(skin.moonrise)'
PROP = 'moonrise.fanart'
BASE = 'moonrise.fanart.base'
SETTING = 'Skin.String(moonrise.fanart.cycle)'
SLOTS = 10            # $VAR[MR_CycleArt0] (the base) ... $VAR[MR_CycleArt9]
SEP = '\x1f'          # between the slots of one getInfoLabel call
TICK = 0.5            # how often the focused item is looked at
PARKED = 2.0          # full screen video: looked at this seldom
SETTING_EVERY = 2.0   # the setting and the token are looked at this often
FULLSCREEN = 'Window.IsActive(fullscreenvideo) | Window.IsActive(visualisation) | Window.IsActive(slideshow)'


def interval():
    """Seconds per picture, or 0 when cycling is switched off."""
    try:
        return max(5, int(xbmc.getInfoLabel(SETTING)))
    except ValueError:
        return 0


def base_fanart():
    return xbmc.getInfoLabel('$VAR[MR_CycleArt0]')


def all_fanart():
    """The item's pictures (base first), empty slots and repeats left out, in one getInfoLabel call."""
    values = xbmc.getInfoLabel(SEP.join('$VAR[MR_CycleArt%d]' % i for i in range(SLOTS))).split(SEP)
    if len(values) != SLOTS:  # a path held the separator: read them one by one
        values = [xbmc.getInfoLabel('$VAR[MR_CycleArt%d]' % i) for i in range(SLOTS)]
    found = []
    for value in values:
        if value and value not in found:
            found.append(value)
    return found


class Cycle(object):
    """Shuffled pictures of one item: none twice before all were shown, the one on screen never next."""

    def __init__(self, pictures, shown):
        self.pictures = pictures
        self.shown = shown
        self.order = []

    def next(self):
        if not self.order:
            self.order = [p for p in self.pictures if p != self.shown]
            random.shuffle(self.order)
        self.shown = self.order.pop()
        return self.shown


def main():
    home = xbmcgui.Window(HOME)
    if not interval():
        home.clearProperty(PROP)
        home.clearProperty(BASE)
        return
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    home.setProperty(VERSION, xbmc.getInfoLabel(SKIN_VERSION))
    try:
        run(home, token)
    finally:
        if home.getProperty(TOKEN) == token:
            home.clearProperty(TOKEN)
            home.clearProperty(VERSION)
            home.clearProperty(PROP)
            home.clearProperty(BASE)


def run(home, token):
    monitor = xbmc.Monitor()
    secs = interval()
    checked = time.time()
    base = None       # the focused item's own fanart
    since = 0.0       # when the focus came to it, or the last picture changed
    cycle = None      # its pictures, once read (False: only one, nothing to cycle)
    while not monitor.abortRequested():
        now = time.time()
        if now - checked >= SETTING_EVERY:
            checked = now
            if home.getProperty(TOKEN) != token:
                return
            secs = interval()
            if not secs:
                return
        if xbmc.getCondVisibility(FULLSCREEN):
            if monitor.waitForAbort(PARKED):
                return
            since = time.time()  # back from full screen: the picture on screen gets its full time
            continue

        current = base_fanart()
        if current != base:
            base, since, cycle = current, now, None
            home.clearProperty(PROP)  # the item's own fanart first
            home.setProperty(BASE, base)
        elif base and cycle is not False and now - since >= secs:
            if cycle is None:
                pictures = all_fanart()
                cycle = Cycle(pictures, base) if len(pictures) > 1 else False
            if cycle:
                picture = cycle.next()
                if picture == base:
                    home.clearProperty(PROP)
                else:
                    home.setProperty(PROP, picture)
            since = now
        if monitor.waitForAbort(TICK):
            return


if __name__ == '__main__':
    main()

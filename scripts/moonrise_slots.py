# -*- coding: utf-8 -*-
"""Moonrise: order of the main menu, the custom rows and the custom menu items.

RunScript(special://skin/scripts/moonrise_slots.py,<arg>)
  menu:<n>                 Skin settings > Main menu, OK on position n: move up / move down / show or hide
  move:<kind>:<n>:<up|down>  swap custom slot n with its neighbour; kind = CustomRow | CustomMenu
  rating:<n>               Skin settings > Ratings, OK on position n: move up / move down / show or hide
  probe                    Home onload: which plugin custom rows have their add-on installed and enabled
                           (Window(Home).Property(moonrise.customrow.<n>.addon / .probed), Includes_CustomRows.xml)

Main menu order: Skin.String(moonrise.nav.1 .. moonrise.nav.9) = item keys (all nine written at once;
moonrise.nav.1 empty = the default order). Show / hide: the skin bools the rest of the skin already reads
(HideMenu.* = hidden when set, ShowMenu.* = shown when set). Custom slots: Skin.String(<kind>.<n>.<field>).
Ratings row on the info page: Skin.String(moonrise.rating.1 .. 14) = source keys (all written at once;
moonrise.rating.1 empty = the default order); moonrise.rating.hide.<key> hides a source, except the ones off by
default (RATING_OFF), which moonrise.rating.show.<key> shows.
"""
import sys

import xbmc
import xbmcgui

NAV_DEFAULT = ['home', 'films', 'search', 'shows', 'livetv', 'music', 'pictures', 'favourites', 'files']
# key: (skin bool, True = the bool hides the item / False = the bool shows it); home always shows
NAV_BOOL = {
    'films': ('HideMenu.Movies', True), 'shows': ('HideMenu.TVShows', True),
    'music': ('HideMenu.Music', True), 'search': ('HideMenu.Search', True),
    'livetv': ('ShowMenu.LiveTV', False), 'pictures': ('ShowMenu.Pictures', False),
    'favourites': ('ShowMenu.Favourites', False), 'files': ('ShowMenu.Files', False),
}
SLOT_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon', 'Art', 'Hidden']
SLOTS = 8
# 0.9.23: six custom rows, eight custom menu items
KIND_SLOTS = {'CustomRow': 6, 'CustomMenu': 8}
MENU_LIST = 9560
RATING_DEFAULT = ['imdb', 'tmdb', 'metacritic', 'rottentomatoes', 'popcorn', 'trakt', 'letterboxd', 'metacriticuser',
                  'rogerebert', 'myanimelist', 'oscar', 'globe', 'bafta', 'emmy']
RATING_OFF = ('metacritic', 'letterboxd', 'metacriticuser', 'rogerebert', 'globe', 'bafta', 'emmy')
RATING_LIST = 9576
RATING_LIST_FIRST = 4  # list index of position 1 (after Online ratings, Rating icons, On the home screen, In the player)


def builtin(cmd):
    xbmc.executebuiltin(cmd, True)


def skin_string(name):
    return xbmc.getInfoLabel('Skin.String(%s)' % name)


def set_string(name, value):
    if value:
        # quoted so commas, brackets and quotes inside a stored command survive Kodi's parameter split
        builtin('Skin.SetString(%s,"%s")' % (name, value.replace('\\', '\\\\').replace('"', '\\"')))
    else:
        builtin('Skin.Reset(%s)' % name)


def loc(num):
    return xbmc.getLocalizedString(num)


# ------------------------------------------------------------------ main menu
def nav_order():
    order = [skin_string('moonrise.nav.%d' % i) for i in range(1, len(NAV_DEFAULT) + 1)]
    if sorted(order) != sorted(NAV_DEFAULT):
        return list(NAV_DEFAULT)
    return order


def save_nav(order):
    for i, key in enumerate(order, 1):
        builtin('Skin.SetString(moonrise.nav.%d,%s)' % (i, key))


def nav_shown(key):
    if key not in NAV_BOOL:
        return True
    name, hides = NAV_BOOL[key]
    on = xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)
    return not on if hides else on


def nav_toggle(key):
    name, hides = NAV_BOOL[key]
    on = xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)
    builtin(('Skin.Reset(%s)' if on else 'Skin.SetBool(%s)') % name)


def menu(pos):
    order = nav_order()
    if not 1 <= pos <= len(order):
        return
    key = order[pos - 1]
    options, actions = [], []
    if pos > 1:
        options.append(loc(31001))
        actions.append('up')
    if pos < len(order):
        options.append(loc(31002))
        actions.append('down')
    if key in NAV_BOOL:
        options.append(loc(31341) if nav_shown(key) else loc(31340))
        actions.append('toggle')
    heading = xbmc.getInfoLabel('Container(%d).ListItem.Label' % MENU_LIST) or loc(31330)
    choice = xbmcgui.Dialog().select(heading, options)
    if choice < 0:
        return
    action = actions[choice]
    if action == 'toggle':
        nav_toggle(key)
        return
    other = pos - 1 if action == 'up' else pos + 1
    order[pos - 1], order[other - 1] = order[other - 1], order[pos - 1]
    save_nav(order)
    builtin('SetFocus(%d,%d,absolute)' % (MENU_LIST, other - 1))


# ------------------------------------------------------------------ custom slots
def move(kind, num, direction):
    other = num - 1 if direction == 'up' else num + 1
    slots = KIND_SLOTS.get(kind, 0)
    if not (1 <= num <= slots and 1 <= other <= slots):
        return
    a = dict((f, skin_string('%s.%d.%s' % (kind, num, f))) for f in SLOT_FIELDS)
    b = dict((f, skin_string('%s.%d.%s' % (kind, other, f))) for f in SLOT_FIELDS)
    for f in SLOT_FIELDS:
        set_string('%s.%d.%s' % (kind, num, f), b[f])
        set_string('%s.%d.%s' % (kind, other, f), a[f])


def probe():
    home = xbmcgui.Window(10000)
    for n in range(1, KIND_SLOTS['CustomRow'] + 1):
        addon = skin_string('CustomRow.%d.Addon' % n)
        ok = bool(addon) and xbmc.getCondVisibility('System.HasAddon(%s) + System.AddonIsEnabled(%s)' % (addon, addon))
        # .addon first: the row path follows it, .probed only ends the onload re-check
        home.setProperty('moonrise.customrow.%d.addon' % n, addon if ok else '')
        home.setProperty('moonrise.customrow.%d.probed' % n, addon)


# ------------------------------------------------------------------ ratings row
def rating_order():
    order = [skin_string('moonrise.rating.%d' % i) for i in range(1, len(RATING_DEFAULT) + 1)]
    if sorted(order) != sorted(RATING_DEFAULT):
        return list(RATING_DEFAULT)
    return order


def rating_bool(key):
    """(skin bool, True = the bool hides the source)"""
    if key in RATING_OFF:
        return 'moonrise.rating.show.%s' % key, False
    return 'moonrise.rating.hide.%s' % key, True


def rating(pos):
    order = rating_order()
    if not 1 <= pos <= len(order):
        return
    key = order[pos - 1]
    name, hides = rating_bool(key)
    on = xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)
    shown = not on if hides else on
    options, actions = [], []
    if pos > 1:
        options.append(loc(31001))
        actions.append('up')
    if pos < len(order):
        options.append(loc(31002))
        actions.append('down')
    options.append(loc(31341) if shown else loc(31340))
    actions.append('toggle')
    heading = xbmc.getInfoLabel('Container(%d).ListItem.Label' % RATING_LIST) or loc(31886)
    choice = xbmcgui.Dialog().select(heading, options)
    if choice < 0:
        return
    action = actions[choice]
    if action == 'toggle':
        builtin(('Skin.Reset(%s)' if on else 'Skin.SetBool(%s)') % name)
        return
    other = pos - 1 if action == 'up' else pos + 1
    order[pos - 1], order[other - 1] = order[other - 1], order[pos - 1]
    for i, k in enumerate(order, 1):
        builtin('Skin.SetString(moonrise.rating.%d,%s)' % (i, k))
    builtin('SetFocus(%d,%d,absolute)' % (RATING_LIST, RATING_LIST_FIRST + other - 1))


def main(args):
    if not args:
        return
    parts = args[0].split(':')
    if parts[0] == 'menu' and len(parts) == 2:
        menu(int(parts[1]))
    elif parts[0] == 'rating' and len(parts) == 2:
        rating(int(parts[1]))
    elif parts[0] == 'probe':
        probe()
    elif parts[0] == 'move' and len(parts) == 4:
        move(parts[1], int(parts[2]), parts[3])


if __name__ == '__main__':
    main(sys.argv[1:])

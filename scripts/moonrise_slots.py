"""Order of the main menu, the ratings row and the custom rows / menu items.

RunScript(special://skin/scripts/moonrise_slots.py,<arg>)
  menu:<n>                    move / show / hide main menu item n
  rating:<n>                  move / show / hide rating source n
  move:<kind>:<n>:<up|down>   swap custom slot n with its neighbour (kind = CustomRow | CustomMenu)
  pill:<n> / pill2:<n>        move / show / hide info pill n of row 1 / row 2 (home hero, library, info page)
  migrate:<kind>              fill keys missing from a saved order (e.g. Atmos after audio)
  migrate:rating              drop the old Kodi source from a saved ratings order
  osdpill:<n>                 move / show / hide pill n of the video OSD
  panelC:<n> / panelT:<n>     move / show / hide chip n of row 1 / row 2 in the grid / list panel
  probe                       check which plugin custom rows have their add-on installed
"""
import sys

import xbmc
import xbmcgui

NAV_DEFAULT = ['home', 'films', 'search', 'shows', 'livetv', 'music', 'pictures', 'favourites', 'files']
NAV_BOOL = {
    'films': ('HideMenu.Movies', True), 'shows': ('HideMenu.TVShows', True),
    'music': ('HideMenu.Music', True), 'search': ('HideMenu.Search', True),
    'livetv': ('ShowMenu.LiveTV', False), 'pictures': ('ShowMenu.Pictures', False),
    'favourites': ('ShowMenu.Favourites', False), 'files': ('ShowMenu.Files', False),
}
SLOT_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon', 'Art', 'Hidden']
KIND_SLOTS = {'CustomRow': 6, 'CustomMenu': 8}
MENU_LIST = 9560
RATING_DEFAULT = ['imdb', 'tmdb', 'rottentomatoes', 'popcorn', 'trakt', 'metacriticuser', 'rogerebert', 'myanimelist',
                  'metacritic', 'letterboxd', 'oscar', 'globe', 'bafta', 'emmy']
RATING_OFF = ('metacriticuser', 'rogerebert', 'globe', 'bafta', 'emmy')
RATING_SLOTS = 15  # slots a saved order may use (15 while the own Kodi rating was a source of its own)
RATING_LIST = 9576
RATING_LIST_FIRST = 4
# kind: (order prefix, default order, hide-bool prefix, settings list, heading string[, fixed items above in the list])
ORDER_KINDS = {
    'pill': ('moonrise.pill', ['res', 'hdr', 'audio', 'atmos'], 'moonrise.hero.hide', 9577, 31152),
    'pill2': ('moonrise.pill2', ['runtime', 'age', 'year'], 'moonrise.hero.hide', 9574, 31153, 1),
    'osdpill': ('moonrise.osdpill', ['res', 'hdr', 'audio', 'atmos', 'episode', 'eptitle', 'artist', 'album', 'age',
                                      'year', 'rating', 'genre'], 'moonrise.osdpill.hide', 9579, 31145),
    # grid / list panel: own order and switches; row 1 after the fixed stars, row 2 the technical chips
    'panelC': ('moonrise.panelC', ['runtime', 'age', 'year'], 'moonrise.panel.hide', 9573, 31159, 1),
    'panelT': ('moonrise.panelT', ['res', 'hdr', 'audio', 'atmos'], 'moonrise.panel.hide', 9571, 31160),
}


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
        home.setProperty('moonrise.customrow.%d.addon' % n, addon if ok else '')
        home.setProperty('moonrise.customrow.%d.probed' % n, addon)


def rating_order():
    # the own Kodi rating is no source of its own any more (TMDb / Kodi covers it): drop it from saved orders
    order = [skin_string('moonrise.rating.%d' % i) for i in range(1, RATING_SLOTS + 1)]
    order = [key for key in order if key and key != 'kodi']
    if sorted(order) == sorted(RATING_DEFAULT):
        return order
    return list(RATING_DEFAULT)


def migrate_rating():
    """a 15-slot order (with "kodi"): drop it, Metacritic and Letterboxd go in front of the Oscars"""
    order = rating_order()
    for key in ('metacritic', 'letterboxd'):
        order.remove(key)
    at = order.index('oscar')
    order[at:at] = ['metacritic', 'letterboxd']
    for i, key in enumerate(order, 1):
        builtin('Skin.SetString(moonrise.rating.%d,%s)' % (i, key))
    for i in range(len(order) + 1, RATING_SLOTS + 1):
        builtin('Skin.Reset(moonrise.rating.%d)' % i)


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


SLOT_SCAN = 12  # saved orders may hold keys that were dropped later


def kind_order_from(prefix, default):
    stored = [skin_string('%s.%d' % (prefix, i)) for i in range(1, SLOT_SCAN + 1)]
    order = []
    for k in stored:
        if k in default and k not in order:
            order.append(k)
    if not order:
        return list(default)
    # keys added after the order was saved go right after their neighbour in the default order
    for i, k in enumerate(default):
        if k not in order:
            prev = [d for d in default[:i] if d in order]
            order.insert(order.index(prev[-1]) + 1 if prev else 0, k)
    return order


def kind_order(kind):
    prefix, default = ORDER_KINDS[kind][:2]
    return kind_order_from(prefix, default)


def save_order(kind, order):
    prefix = ORDER_KINDS[kind][0]
    for i in range(1, SLOT_SCAN + 1):
        if i <= len(order):
            builtin('Skin.SetString(%s.%d,%s)' % (prefix, i, order[i - 1]))
        elif skin_string('%s.%d' % (prefix, i)):
            builtin('Skin.Reset(%s.%d)' % (prefix, i))


def migrate(kind):
    """rewrite a saved order: add newer keys in place, drop keys that no longer exist"""
    prefix = ORDER_KINDS[kind][0]
    if kind == 'panelT' and not skin_string('moonrise.panelT.1'):
        # the separate picture / sound orders (moonrise.panelA / panelB) become one technical row
        order = kind_order_from('moonrise.panelA', ['res', 'hdr']) + kind_order_from('moonrise.panelB', ['audio', 'atmos'])
        save_order('panelT', order)
        for old in ('moonrise.panelA', 'moonrise.panelB'):
            for i in range(1, 3):
                builtin('Skin.Reset(%s.%d)' % (old, i))
        return
    if not skin_string('%s.1' % prefix):
        return
    if kind == 'pill' and not skin_string('moonrise.pill2.1'):
        # one 7-pill order from before the two rows: its runtime / age / year part becomes row 2
        save_order('pill2', kind_order_from('moonrise.pill', ORDER_KINDS['pill2'][1]))
    save_order(kind, kind_order(kind))


def order_item(kind, pos):
    """move / show / hide entry pos of an ordered on/off list (info pills)"""
    prefix, _, hide, list_id, heading_id = ORDER_KINDS[kind][:5]
    offset = ORDER_KINDS[kind][5] if len(ORDER_KINDS[kind]) > 5 else 0
    order = kind_order(kind)
    if not 1 <= pos <= len(order):
        return
    key = order[pos - 1]
    name = '%s.%s' % (hide, key)
    hidden = xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)
    options, actions = [], []
    if pos > 1:
        options.append(loc(31001))
        actions.append('up')
    if pos < len(order):
        options.append(loc(31002))
        actions.append('down')
    options.append(loc(31340) if hidden else loc(31341))
    actions.append('toggle')
    heading = xbmc.getInfoLabel('Container(%d).ListItem.Label' % list_id) or loc(heading_id)
    choice = xbmcgui.Dialog().select(heading, options)
    if choice < 0:
        return
    action = actions[choice]
    if action == 'toggle':
        builtin('Skin.ToggleSetting(%s)' % name)
        return
    other = pos - 1 if action == 'up' else pos + 1
    order[pos - 1], order[other - 1] = order[other - 1], order[pos - 1]
    save_order(kind, order)
    builtin('SetFocus(%d,%d,absolute)' % (list_id, other - 1 + offset))


def main(args):
    if not args:
        return
    parts = args[0].split(':')
    if parts[0] == 'menu' and len(parts) == 2:
        menu(int(parts[1]))
    elif parts[0] == 'rating' and len(parts) == 2:
        rating(int(parts[1]))
    elif parts[0] == 'migrate' and len(parts) == 2 and parts[1] == 'rating':
        migrate_rating()
    elif parts[0] == 'migrate' and len(parts) == 2 and parts[1] in ORDER_KINDS:
        migrate(parts[1])
    elif parts[0] in ORDER_KINDS and len(parts) == 2:
        order_item(parts[0], int(parts[1]))
    elif parts[0] == 'probe':
        probe()
    elif parts[0] == 'move' and len(parts) == 4:
        move(parts[1], int(parts[2]), parts[3])


if __name__ == '__main__':
    main(sys.argv[1:])

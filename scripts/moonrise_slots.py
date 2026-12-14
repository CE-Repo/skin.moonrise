"""Order of the main menu, the ratings row and the custom rows / menu items.

RunScript(special://skin/scripts/moonrise_slots.py,<arg>)
  menu:<n>                    move / show / hide main menu item n
  menu:migrate                complete a saved order from before a button was added (Home's onload)
  rating:<n>                  move / show / hide rating source n
  move:<kind>:<n>:<up|down>   swap custom slot n with its neighbour (kind = CustomRow)
  remove:CustomRow:<n>        clear custom row n, the rows after it move up one slot
  reset:<Hero|CardA|CardC>    the Home spotlight / right card / left card shows the skin's own choice again
  row:<n>                     options of custom row n (what it shows, rename, hide, remove, move)
  row:add                     + Add row: choose what a new row shows
  source:<Hero|CardA|CardC>   what the Home spotlight / right card / left card shows
  cmenu:add                   add an item to the own main menu items (up to 10)
  cmenu:edit:<n>              options of own menu item n (1-based)
  pill:<n> / pill2:<n>        move / show / hide info pill n of row 1 / row 2 (home hero, library, info page)
  osdpill:<n>                 move / show / hide pill n of the video OSD
  panelC:<n> / panelT:<n>     move / show / hide chip n of row 1 / row 2 in the grid / list panel
  probe                       check which plugin custom rows have their add-on installed
"""
import json
import os
import re
import sys

import xbmc
import xbmcgui

# the skin's scripts folder, for the browser module (Kodi does not always add it to sys.path)
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from moonrise_browse import browse  # noqa: E402

NAV_DEFAULT = ['home', 'films', 'shows', 'livetv', 'weather', 'radio', 'music', 'musicvideos', 'pictures', 'games',
               'programs', 'favourites', 'files']
NAV_BOOL = {
    'films': ('HideMenu.Movies', True), 'shows': ('HideMenu.TVShows', True),
    'music': ('HideMenu.Music', True), 'weather': ('ShowMenu.Weather', False),
    'livetv': ('ShowMenu.LiveTV', False), 'pictures': ('ShowMenu.Pictures', False),
    'favourites': ('ShowMenu.Favourites', False), 'files': ('ShowMenu.Files', False),
    'radio': ('ShowMenu.Radio', False), 'musicvideos': ('ShowMenu.MusicVideos', False),
    'games': ('ShowMenu.Games', False), 'programs': ('ShowMenu.Programs', False),
}
SLOT_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon', 'Art', 'Hidden']
KIND_SLOTS = {'CustomRow': 10}  # scripts/moonrise_rowsgen.py, MAX_ROWS
ROWS_LIST = 9580  # settings: spotlight and the two cards, then one item per used row, packed from slot 1
ROWS_LIST_FIRST = 4  # items above the rows in ROWS_LIST (spotlight, left card, right card, Moonrise's second row)
SOURCES = ('Hero', 'CardA', 'CardC')  # own sources of the Home spotlight and cards (Skin.String(CustomRow.<name>.*))
# format and caption of the cards (Includes_Home.xml: Home_LandA / C, Home_CaptionTitleA / C): posters and the title
# unless set otherwise
CARD_KEYS = {'CardA': 'A', 'CardC': 'C'}
MENU_LIST = 9560
RATING_DEFAULT = ['imdb', 'tmdb', 'rottentomatoes', 'popcorn', 'trakt', 'metacriticuser', 'rogerebert', 'myanimelist',
                  'metacritic', 'letterboxd', 'oscar', 'globe', 'bafta', 'emmy']
RATING_OFF = ('letterboxd', 'metacriticuser', 'rogerebert', 'globe', 'bafta', 'emmy')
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


def nav_stored():
    return [skin_string('moonrise.nav.%d' % i) for i in range(1, len(NAV_DEFAULT) + 1)]


def nav_order():
    """The saved main menu order. One saved before a button was added keeps its order: search's old slot
    goes, every missing button goes in right after the one it follows in NAV_DEFAULT."""
    order = [k for k in nav_stored() if k]
    if 'search' in order:
        order.remove('search')  # search sits fixed at the far left of the bar
    if not order or len(set(order)) != len(order) or not set(order) <= set(NAV_DEFAULT):
        return list(NAV_DEFAULT)
    for i, key in enumerate(NAV_DEFAULT):
        if key not in order:
            before = [k for k in NAV_DEFAULT[:i] if k in order]
            order.insert(order.index(before[-1]) + 1 if before else 0, key)
    return order


def nav_migrate():
    """Home's onload, while the saved order lacks a button (or still holds search): store it complete"""
    stored = nav_stored()
    if stored[0] and stored != nav_order():
        save_nav(nav_order())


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
    name = NAV_BOOL[key][0]
    on = xbmc.getCondVisibility('Skin.HasSetting(%s)' % name)
    builtin(('Skin.Reset(%s)' if on else 'Skin.SetBool(%s)') % name)


def menu(pos):
    """Move or switch the item at slot pos."""
    order = nav_order()
    if not 1 <= pos <= len(order):
        return
    key = order[pos - 1]
    listed = list(range(1, len(order) + 1))
    at = listed.index(pos)
    options, actions = [], []
    if at > 0:
        options.append(loc(31001))
        actions.append('up')
    if at < len(listed) - 1:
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
    to = at - 1 if action == 'up' else at + 1
    other = listed[to]
    order[pos - 1], order[other - 1] = order[other - 1], order[pos - 1]
    save_nav(order)
    builtin('SetFocus(%d,%d,absolute)' % (MENU_LIST, to))


def read_slot(kind, num):
    return dict((f, skin_string('%s.%d.%s' % (kind, num, f))) for f in SLOT_FIELDS)


def write_slot(kind, num, values):
    for f in SLOT_FIELDS:
        set_string('%s.%d.%s' % (kind, num, f), values.get(f, ''))


def move(kind, num, direction):
    other = num - 1 if direction == 'up' else num + 1
    slots = KIND_SLOTS.get(kind, 0)
    if not (1 <= num <= slots and 1 <= other <= slots):
        return
    a, b = read_slot(kind, num), read_slot(kind, other)
    if not a['Path'] or not b['Path']:
        return  # rows stay packed: never move into an empty slot
    write_slot(kind, num, b)
    write_slot(kind, other, a)
    if kind == 'CustomRow':
        builtin('SetFocus(%d,%d,absolute)' % (ROWS_LIST, other - 1 + ROWS_LIST_FIRST))


def remove(kind, num):
    """clear slot num; the used slots after it move up, so the rows stay packed"""
    slots = KIND_SLOTS.get(kind, 0)
    if not 1 <= num <= slots:
        return
    for n in range(num, slots):
        nxt = read_slot(kind, n + 1)
        write_slot(kind, n, nxt)
        if not nxt['Path']:
            break
    else:
        write_slot(kind, slots, {})
    if kind == 'CustomRow':
        used = sum(1 for n in range(1, slots + 1) if skin_string('CustomRow.%d.Path' % n))
        builtin('SetFocus(%d,%d,absolute)' % (ROWS_LIST, min(num, max(used, 1)) - 1 + ROWS_LIST_FIRST))


def reset_source(name):
    """the Home spotlight / a card goes back to the skin's own contextual choice"""
    if name not in SOURCES:
        return
    for f in SLOT_FIELDS:
        set_string('CustomRow.%s.%s' % (name, f), '')


def probe():
    home = xbmcgui.Window(10000)
    for n in range(1, KIND_SLOTS['CustomRow'] + 1):
        addon = skin_string('CustomRow.%d.Addon' % n)
        ok = bool(addon) and xbmc.getCondVisibility('System.HasAddon(%s) + System.AddonIsEnabled(%s)' % (addon, addon))
        home.setProperty('moonrise.customrow.%d.addon' % n, addon if ok else '')
        home.setProperty('moonrise.customrow.%d.probed' % n, addon)


# what a custom row (CustomRow.<n>.*) or the Home spotlight / a card (CustomRow.<Hero|CardA|CardC>.*) shows
SOURCE_HEADINGS = {'Hero': 31163, 'CardC': 31164, 'CardA': 31165}


def row_heading(name):
    return loc(SOURCE_HEADINGS[name]) if name in SOURCE_HEADINGS else '%s %s' % (loc(31000), name)


def row_store(name, values):
    for f in ('Path', 'Label', 'Target', 'Icon', 'Addon'):
        set_string('CustomRow.%s.%s' % (name, f), values.get(f.lower(), ''))


def row_pick(name):
    """choose a folder for row / source name with the browser"""
    chosen = browse(row_heading(name), folders_only=True)
    if chosen:
        row_store(name, dict(chosen, addon=addon_of(chosen['path'])))
    return bool(chosen)


def row_favourite(name):
    """use a favourite that opens a folder for row / source name"""
    favs = favourites()
    if not favs:
        return False
    rows = []
    for fav in favs:
        li = xbmcgui.ListItem(fav.get('title', ''))
        li.setArt({'icon': fav.get('thumbnail', ''), 'thumb': fav.get('thumbnail', '')})
        rows.append(li)
    choice = xbmcgui.Dialog().select(loc(1036), rows, useDetails=True)
    if choice < 0:
        return False
    item = favourite_item(favs[choice])
    if not item or not item['target'] or not re.match(r'[a-z]+://', item['path']):
        xbmcgui.Dialog().notification(row_heading(name), loc(31949))
        return False
    if item['addon'] and not xbmc.getCondVisibility('System.HasAddon(%s)' % item['addon']):
        xbmcgui.Dialog().notification(row_heading(name), loc(31956))
    row_store(name, dict(item, icon=''))
    return True


def row_choose(name, options, actions):
    """the options every row and source starts with: browse, a favourite"""
    options.append(loc(31945))
    actions.append('pick')
    if favourites():
        options.append(loc(31946))
        actions.append('fav')


def row_run(name, action):
    if action == 'pick':
        row_pick(name)
    elif action == 'fav':
        row_favourite(name)
    elif action == 'rename':
        label = xbmcgui.Dialog().input(loc(31947), skin_string('CustomRow.%s.Label' % name))
        if label:
            set_string('CustomRow.%s.Label' % name, label)
    elif action == 'hide':
        hidden = skin_string('CustomRow.%s.Hidden' % name)
        set_string('CustomRow.%s.Hidden' % name, '' if hidden else '1')
    elif action == 'reset':
        reset_source(name)
    elif action.startswith('format:'):
        key = action[7:]
        set_string(key, 'poster' if skin_string(key) == 'landscape' else 'landscape')
    elif action.startswith('caption:'):
        key = action[8:]
        set_string(key, '' if skin_string(key) == 'info' else 'info')


def format_option(key, options, actions):
    """posters / landscape images of a card or widget (stored 'landscape', else posters)"""
    options.append(loc(31139) if skin_string(key) == 'landscape' else loc(31138))
    actions.append('format:' + key)


def row_options(num):
    """options of used custom row num (Skin settings > Custom rows)"""
    if not 1 <= num <= KIND_SLOTS['CustomRow'] or not skin_string('CustomRow.%d.Path' % num):
        return
    options, actions = [], []
    row_choose(num, options, actions)
    options += [loc(31947), loc(31785) if skin_string('CustomRow.%d.Hidden' % num) else loc(31784)]
    actions += ['rename', 'hide']
    format_option('CustomRow.%d.Art' % num, options, actions)
    options.append(loc(31032))
    actions.append('remove')
    if num > 1:
        options.append(loc(31001))
        actions.append('up')
    if num < KIND_SLOTS['CustomRow'] and skin_string('CustomRow.%d.Path' % (num + 1)):
        options.append(loc(31002))
        actions.append('down')
    choice = xbmcgui.Dialog().select(row_heading(num), options)
    if choice < 0:
        return
    action = actions[choice]
    if action == 'remove':
        remove('CustomRow', num)
    elif action in ('up', 'down'):
        move('CustomRow', num, action)
    else:
        row_run(str(num), action)


def source_options(name):
    """what the Home spotlight / a card shows: an own source, its name (cards), its format and caption (cards), or
    the skin's choice"""
    if name not in SOURCES:
        return
    options, actions = [], []
    row_choose(name, options, actions)
    has = bool(skin_string('CustomRow.%s.Path' % name))
    if has and name != 'Hero':
        options.append(loc(31947))
        actions.append('rename')
    if name in CARD_KEYS:
        format_option('moonrise.rowart.' + CARD_KEYS[name], options, actions)
        caption = 'moonrise.caption.' + CARD_KEYS[name]
        options.append(loc(31161) if skin_string(caption) == 'info' else loc(31171))
        actions.append('caption:' + caption)
    if has:
        options.append(loc(31167))
        actions.append('reset')
    choice = xbmcgui.Dialog().select(row_heading(name), options)
    if choice >= 0:
        row_run(name, actions[choice])


def row_add():
    """+ Add row: what the new row shows; it goes into the first free slot"""
    free = [n for n in range(1, KIND_SLOTS['CustomRow'] + 1) if not skin_string('CustomRow.%d.Path' % n)]
    if not free:
        return
    num = free[0]
    options, actions = [], []
    row_choose(num, options, actions)
    choice = xbmcgui.Dialog().select(row_heading(num), options)
    if choice >= 0:
        row_run(str(num), actions[choice])


# own main menu items: up to CMENU_SLOTS, packed from 1, in Skin.String(CustomMenu.<n>.Path / Label / ...).
# Home holds a pill for every slot (Includes_CustomRowsGenerated.xml), so nothing here needs a skin reload.
CMENU_SLOTS = 10  # scripts/moonrise_rowsgen.py, MAX_PILLS
CMENU_LIST = 9591  # settings list of the items
CMENU_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon']


def cmenu_load():
    items = []
    for n in range(1, CMENU_SLOTS + 1):
        item = dict((f.lower(), skin_string('CustomMenu.%d.%s' % (n, f))) for f in CMENU_FIELDS)
        if not item['path']:
            break
        items.append(item)
    return items


def cmenu_save(items, focus=None):
    items = items[:CMENU_SLOTS]
    for n in range(1, CMENU_SLOTS + 1):
        item = items[n - 1] if n <= len(items) else {}
        for f in CMENU_FIELDS:
            name = 'CustomMenu.%d.%s' % (n, f)
            value = item.get(f.lower(), '')
            if value != skin_string(name):
                set_string(name, value)
    if focus is not None and items:
        builtin('SetFocus(%d,%d,absolute)' % (CMENU_LIST, max(0, min(focus, len(items) - 1))))


def cmenu_full():
    if len(cmenu_load()) < CMENU_SLOTS:
        return False
    xbmcgui.Dialog().notification(loc(31021), loc(31094) % CMENU_SLOTS)
    return True


def addon_of(path):
    m = re.search(r'plugin://([^/?"\s,)]+)', path or '')
    if m:
        return m.group(1)
    m = re.match(r'(?is)\s*run(?:addon|script)\(\s*"?([^",)/\s]+)/?"?\s*[,)]', path or '')
    if m and not re.search(r'[/:]', m.group(1)):
        return m.group(1)
    return ''


def cmenu_item(path, label, target='', icon='', addon=''):
    addon = addon or addon_of(path)
    if not label and addon:
        label = xbmc.getInfoLabel('System.AddonTitle(%s)' % addon)
    return {'label': label or loc(31987), 'icon': icon or '', 'path': path, 'target': target or '', 'addon': addon}


def cmenu_pick(num):
    """choose what own menu item num (1-based, 'new' for a new one) opens"""
    chosen = browse(loc(31987), folders_only=False)
    if not chosen:
        return
    item = cmenu_item(chosen['path'], chosen['label'], chosen['target'], chosen['icon'])
    items = cmenu_load()
    if num == 'new' or not 1 <= num <= len(items):
        items.append(item)
        cmenu_save(items, len(items) - 1)
        return
    items[num - 1] = item
    cmenu_save(items, num - 1)


def favourites():
    query = {'jsonrpc': '2.0', 'id': 1, 'method': 'Favourites.GetFavourites',
             'params': {'properties': ['window', 'windowparameter', 'path', 'thumbnail']}}
    try:
        result = json.loads(xbmc.executeJSONRPC(json.dumps(query)))
        return result.get('result', {}).get('favourites') or []
    except Exception:
        return []


def favourite_item(fav):
    kind, title, icon = fav.get('type'), fav.get('title', ''), fav.get('thumbnail', '')
    if kind == 'window':
        window, param = fav.get('window', ''), fav.get('windowparameter', '')
        if param:
            return cmenu_item(param, title, window, icon)
        return cmenu_item('ActivateWindow(%s)' % window, title, '', icon)
    path = fav.get('path', '')
    if not path:
        return None
    if kind == 'media':
        return cmenu_item('PlayMedia("%s")' % path, title, '', icon)
    if kind == 'script':
        return cmenu_item('RunScript("%s")' % path, title, '', icon)
    if kind == 'androidapp':
        return cmenu_item('StartAndroidActivity("%s")' % path, title, '', icon)
    return cmenu_item(path, title, '', icon)


def cmenu_favourite(index):
    """index: 0-based position of the item to replace, None for a new one"""
    favs = favourites()
    if not favs:
        return
    rows = []
    for fav in favs:
        li = xbmcgui.ListItem(fav.get('title', ''))
        li.setArt({'icon': fav.get('thumbnail', ''), 'thumb': fav.get('thumbnail', '')})
        rows.append(li)
    choice = xbmcgui.Dialog().select(loc(1036), rows, useDetails=True)
    if choice < 0:
        return
    item = favourite_item(favs[choice])
    if not item:
        return
    if item['addon'] and not xbmc.getCondVisibility('System.HasAddon(%s)' % item['addon']):
        xbmcgui.Dialog().notification(item['label'], loc(31956))
    items = cmenu_load()
    if index is None or index >= len(items):
        items.append(item)
        cmenu_save(items, len(items) - 1)
        return
    items[index] = item
    cmenu_save(items, index)


def cmenu_add():
    if cmenu_full():
        return
    options, actions = [loc(31945)], ['pick']
    if favourites():
        options.append(loc(31946))
        actions.append('fav')
    choice = xbmcgui.Dialog().select(loc(31021), options)
    if choice < 0:
        return
    if actions[choice] == 'pick':
        cmenu_pick('new')
    else:
        cmenu_favourite(None)


def cmenu_edit(num):
    """options of own menu item num (1-based)"""
    index = num - 1
    items = cmenu_load()
    if not 0 <= index < len(items):
        return
    item = items[index]
    options, actions = [loc(31945)], ['pick']
    if favourites():
        options.append(loc(31946))
        actions.append('fav')
    options += [loc(31947), loc(31032)]
    actions += ['rename', 'remove']
    if index > 0:
        options.append(loc(31001))
        actions.append('up')
    if index < len(items) - 1:
        options.append(loc(31002))
        actions.append('down')
    choice = xbmcgui.Dialog().select(item.get('label') or loc(31987), options)
    if choice < 0:
        return
    action = actions[choice]
    if action == 'pick':
        cmenu_pick(num)
    elif action == 'fav':
        cmenu_favourite(index)
    elif action == 'rename':
        label = xbmcgui.Dialog().input(loc(31947), item.get('label', ''))
        if label:
            item['label'] = label
            cmenu_save(items, index)
    elif action == 'remove':
        items.pop(index)
        cmenu_save(items, index)
    else:
        other = index - 1 if action == 'up' else index + 1
        items[index], items[other] = items[other], items[index]
        cmenu_save(items, other)


def rating_order():
    # the own Kodi rating is no source of its own any more (TMDb / Kodi covers it): drop it from saved orders
    order = [skin_string('moonrise.rating.%d' % i) for i in range(1, RATING_SLOTS + 1)]
    order = [key for key in order if key and key != 'kodi']
    if sorted(order) == sorted(RATING_DEFAULT):
        return order
    return list(RATING_DEFAULT)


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


def order_item(kind, pos):
    """move / show / hide entry pos of an ordered on/off list (info pills)"""
    hide, list_id, heading_id = ORDER_KINDS[kind][2:5]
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
    if parts[0] == 'menu' and len(parts) == 2 and parts[1] == 'migrate':
        nav_migrate()
    elif parts[0] == 'menu' and len(parts) == 2:
        menu(int(parts[1]))
    elif parts[0] == 'rating' and len(parts) == 2:
        rating(int(parts[1]))
    elif parts[0] in ORDER_KINDS and len(parts) == 2:
        order_item(parts[0], int(parts[1]))
    elif parts[0] == 'probe':
        probe()
    elif parts[0] == 'move' and len(parts) == 4:
        move(parts[1], int(parts[2]), parts[3])
    elif parts[0] == 'remove' and len(parts) == 3:
        remove(parts[1], int(parts[2]))
    elif parts[0] == 'reset' and len(parts) == 2:
        reset_source(parts[1])
    elif parts[0] == 'row' and len(parts) == 2 and parts[1].isdigit():
        row_options(int(parts[1]))
    elif parts[0] == 'row' and len(parts) == 2 and parts[1] == 'add':
        row_add()
    elif parts[0] == 'source' and len(parts) == 2:
        source_options(parts[1])
    elif parts[0] == 'cmenu' and len(parts) >= 2:
        if parts[1] == 'add':
            cmenu_add()
        elif parts[1] == 'edit' and len(parts) == 3 and parts[2].isdigit():
            cmenu_edit(int(parts[2]))


if __name__ == '__main__':
    main(sys.argv[1:])

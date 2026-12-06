"""Order of the main menu, the ratings row and the custom rows / menu items.

RunScript(special://skin/scripts/moonrise_slots.py,<arg>)
  menu:<n>                    move / show / hide main menu item n
  rating:<n>                  move / show / hide rating source n
  move:<kind>:<n>:<up|down>   swap custom slot n with its neighbour (kind = CustomRow)
  remove:CustomRow:<n>        clear custom row n, the rows after it move up one slot
  cmenu:add                   add an item to the own main menu items (a list of any length)
  cmenu:edit:<i>              options of own menu item i (0-based)
  cmenu:commit:<i|new>        store the shortcut just picked into CustomMenu.Tmp as item i / a new item
  cmenu:focus:<i>             focus own menu item i in the main menu once its list has loaded
  cmenu:migrate               move the old CustomMenu.1-8 slots into the list
  pill:<n> / pill2:<n>        move / show / hide info pill n of row 1 / row 2 (home hero, library, info page)
  migrate:<kind>              fill keys missing from a saved order (e.g. Atmos after audio)
  migrate:rating              drop the old Kodi source from a saved ratings order
  osdpill:<n>                 move / show / hide pill n of the video OSD
  panelC:<n> / panelT:<n>     move / show / hide chip n of row 1 / row 2 in the grid / list panel
  probe                       check which plugin custom rows have their add-on installed
"""
import json
import re
import sys
import time

import xbmc
import xbmcgui
import xbmcvfs

NAV_DEFAULT = ['home', 'films', 'search', 'shows', 'livetv', 'music', 'pictures', 'favourites', 'files']
NAV_BOOL = {
    'films': ('HideMenu.Movies', True), 'shows': ('HideMenu.TVShows', True),
    'music': ('HideMenu.Music', True), 'search': ('HideMenu.Search', True),
    'livetv': ('ShowMenu.LiveTV', False), 'pictures': ('ShowMenu.Pictures', False),
    'favourites': ('ShowMenu.Favourites', False), 'files': ('ShowMenu.Files', False),
}
SLOT_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon', 'Art', 'Hidden']
KIND_SLOTS = {'CustomRow': 18}
ROWS_LIST = 9580  # settings: one item per used row, packed from slot 1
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
        builtin('SetFocus(%d,%d,absolute)' % (ROWS_LIST, other - 1))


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
        builtin('SetFocus(%d,%d,absolute)' % (ROWS_LIST, min(num, max(used, 1)) - 1))


def probe():
    home = xbmcgui.Window(10000)
    for n in range(1, KIND_SLOTS['CustomRow'] + 1):
        addon = skin_string('CustomRow.%d.Addon' % n)
        ok = bool(addon) and xbmc.getCondVisibility('System.HasAddon(%s) + System.AddonIsEnabled(%s)' % (addon, addon))
        home.setProperty('moonrise.customrow.%d.addon' % n, addon if ok else '')
        home.setProperty('moonrise.customrow.%d.probed' % n, addon)


# own main menu items: a list of any length, kept in the shortcut file script.skinvariables reads
# (plugin://script.skinvariables/?info=get_shortcuts_node&menu=custommenu&skin=skin.moonrise)
CMENU_SKIN = 'skin.moonrise'
CMENU_FILE = 'skinvariables-shortcut-custommenu.json'
CMENU_DIR = 'special://profile/addon_data/script.skinvariables/nodes/%s/' % CMENU_SKIN
CMENU_PROP = 'SkinVariables.ShortcutsNode.%s-%s' % (CMENU_SKIN, CMENU_FILE)
CMENU_RELOAD = 'SkinVariables.ShortcutsNode.Reload'
CMENU_LIST = 9591  # settings list of the items
CMENU_TMP = 'CustomMenu.Tmp'
CMENU_FIELDS = ['Path', 'Label', 'Target', 'Icon', 'Addon']
# number of items, so Home starts the skinvariables plugin only when there is something to show
# (empty: not counted yet, Home loads the list and runs cmenu:count)
CMENU_COUNT = 'moonrise.cmenu.n'
OLD_MENU_SLOTS = 8


def cmenu_load():
    try:
        f = xbmcvfs.File(CMENU_DIR + CMENU_FILE)
        data = f.read()
        f.close()
        items = json.loads(data) if data else []
    except Exception:
        items = []
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def cmenu_save(items, focus=None):
    if not xbmcvfs.exists(CMENU_DIR):
        xbmcvfs.mkdirs(CMENU_DIR)
    f = xbmcvfs.File(CMENU_DIR + CMENU_FILE, 'w')
    f.write(json.dumps(items, indent=4))
    f.close()
    cmenu_count(items)
    home = xbmcgui.Window(10000)
    home.clearProperty(CMENU_PROP)  # skinvariables caches the file here: read it again
    home.setProperty(CMENU_RELOAD, str(time.time()))
    if focus is not None and items:
        xbmc.sleep(300)
        builtin('SetFocus(%d,%d,absolute)' % (CMENU_LIST, max(0, min(focus, len(items) - 1))))


def cmenu_count(items=None):
    builtin('Skin.SetString(%s,%d)' % (CMENU_COUNT, len(cmenu_load() if items is None else items)))


def addon_of(path):
    m = re.search(r'plugin://([^/?"\s,)]+)', path or '')
    if m:
        return m.group(1)
    m = re.match(r'(?is)\s*run(?:addon|script)\(\s*"?([^",)/\s]+)/?"?\s*[,)]', path or '')
    if m and m.group(1) != 'script.skinvariables' and not re.search(r'[/:]', m.group(1)):
        return m.group(1)
    return ''


def cmenu_item(path, label, target='', icon='', addon=''):
    addon = addon or addon_of(path)
    if not label and addon:
        label = xbmc.getInfoLabel('System.AddonTitle(%s)' % addon)
    return {'label': label or loc(31987), 'icon': icon or '', 'path': path, 'target': target or '', 'addon': addon}


def cmenu_pick(index):
    """choose a shortcut with script.skinvariables, then store it via cmenu:commit"""
    for f in CMENU_FIELDS:
        builtin('Skin.Reset(%s.%s)' % (CMENU_TMP, f))
    chain = '||'.join([
        'route=set_shortcut=%s' % CMENU_TMP,
        'sleep=0.5',
        'route=run_executebuiltin=special://skin/shortcuts/custommenu-addon.json&use_rules=True&item=Tmp',
        'RunScript(special://skin/scripts/moonrise_slots.py,cmenu:commit:%s)' % index])
    xbmc.executebuiltin('RunScript(script.skinvariables,run_executebuiltin=%s)' % chain)


def cmenu_commit(index):
    tmp = dict((f, skin_string('%s.%s' % (CMENU_TMP, f))) for f in CMENU_FIELDS)
    for f in CMENU_FIELDS:
        builtin('Skin.Reset(%s.%s)' % (CMENU_TMP, f))
    if not tmp['Path']:
        return
    item = cmenu_item(tmp['Path'], tmp['Label'], tmp['Target'], tmp['Icon'], tmp['Addon'])
    items = cmenu_load()
    if index == 'new' or not index.isdigit() or int(index) >= len(items):
        items.append(item)
        cmenu_save(items, len(items) - 1)
        return
    items[int(index)] = item
    cmenu_save(items, int(index))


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


def cmenu_edit(index):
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
        cmenu_pick(str(index))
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


def cmenu_focus(index):
    """back on Home from an own menu item: focus it again once the bar's list has loaded (up to 3 s)"""
    monitor = xbmc.Monitor()
    for _ in range(60):
        if not xbmc.getCondVisibility('Window.IsActive(home)'):
            return
        count = xbmc.getInfoLabel('Container(9098).NumItems')
        if count.isdigit() and int(count) > 0:
            break
        if monitor.waitForAbort(0.05):
            return
    else:
        return
    count = int(count)
    list_id = 9014 if count > 3 else 9010 + count
    if index >= count:
        return
    for _ in range(40):
        if xbmc.getInfoLabel('Container(%d).NumItems' % list_id) == str(count):
            builtin('SetFocus(%d,%d,absolute)' % (list_id, index))
            return
        if monitor.waitForAbort(0.05):
            return


def cmenu_migrate():
    """the eight fixed CustomMenu slots of older versions become the first items of the list"""
    old = []
    for n in range(1, OLD_MENU_SLOTS + 1):
        slot = dict((f, skin_string('CustomMenu.%d.%s' % (n, f))) for f in CMENU_FIELDS)
        if slot['Path']:
            old.append(cmenu_item(slot['Path'], slot['Label'], slot['Target'], slot['Icon'], slot['Addon']))
    if old:
        cmenu_save(old + cmenu_load())
    for n in range(1, OLD_MENU_SLOTS + 1):
        for f in CMENU_FIELDS:
            if skin_string('CustomMenu.%d.%s' % (n, f)):
                builtin('Skin.Reset(CustomMenu.%d.%s)' % (n, f))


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
    elif parts[0] == 'remove' and len(parts) == 3:
        remove(parts[1], int(parts[2]))
    elif parts[0] == 'cmenu' and len(parts) >= 2:
        if parts[1] == 'add':
            cmenu_add()
        elif parts[1] == 'edit' and len(parts) == 3 and parts[2].isdigit():
            cmenu_edit(int(parts[2]))
        elif parts[1] == 'commit' and len(parts) == 3:
            cmenu_commit(parts[2])
        elif parts[1] == 'focus' and len(parts) == 3 and parts[2].isdigit():
            cmenu_focus(int(parts[2]))
        elif parts[1] == 'migrate':
            cmenu_migrate()
        elif parts[1] == 'count':
            cmenu_count()


if __name__ == '__main__':
    main(sys.argv[1:])

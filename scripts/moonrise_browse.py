"""Choose what a custom row, the Home spotlight / a card or an own main-menu item shows (imported by
moonrise_slots.py, never run).

browse(heading, folders_only)
    Kodi's select dialog, one level at a time: the groups below (add-ons, playlists, library, sources),
    then the folders of the chosen one (JSON-RPC Files.GetDirectory; add-ons from Addons.GetAddons).
    Above the entries of a folder sits "Use this folder"; Back goes up one level, Back on the groups ends.
    folders_only (rows): only folders and playlists can be chosen. Otherwise (menu items) a file plays
    (PlayMedia) and a script add-on runs (RunAddon).
    Returns {'path', 'label', 'target', 'icon'} or None. target is the window of a folder (videos, music,
    programs, pictures) and empty for a command.
"""
import json

import xbmc
import xbmcgui

# group: (string id, path, window, add-on content type or None)
GROUPS = [
    (31095, 'addons://video/', 'videos', 'xbmc.addon.video'),
    (31096, 'addons://audio/', 'music', 'xbmc.addon.audio'),
    (31097, 'addons://executable/', 'programs', 'xbmc.addon.executable'),
    (31098, 'addons://image/', 'pictures', 'xbmc.addon.image'),
    (31099, 'special://videoplaylists/', 'videos', None),
    (31100, 'special://musicplaylists/', 'music', None),
    (31101, 'videodb://', 'videos', None),
    (31102, 'library://video/', 'videos', None),
    (31103, 'musicdb://', 'music', None),
    (31104, 'library://music/', 'music', None),
    (31106, 'sources://video/', 'videos', None),
    (31107, 'sources://music/', 'music', None),
]
MEDIA = {'videos': 'video', 'music': 'music', 'pictures': 'pictures', 'programs': 'files'}
PLAYLISTS = ('.xsp', '.m3u', '.m3u8', '.pls', '.strm')


def loc(num):
    return xbmc.getLocalizedString(num)


def rpc(method, params):
    query = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(query))).get('result') or {}
    except Exception:
        return {}


def busy(on):
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)' if on else 'Dialog.Close(busydialognocancel)')


def entry(label, path, icon='', kind='folder', target='', command=''):
    """kind: folder (opens), pick (chosen as it is), use (the folder shown)"""
    return {'label': label, 'path': path, 'icon': icon, 'kind': kind, 'target': target, 'command': command}


def addons(content, target, folders_only):
    result = rpc('Addons.GetAddons', {'type': content, 'enabled': True, 'properties': ['name', 'thumbnail']})
    out = []
    for addon in sorted(result.get('addons') or [], key=lambda a: a.get('name', '').lower()):
        aid, name, icon = addon.get('addonid', ''), addon.get('name', ''), addon.get('thumbnail', '')
        if content == 'xbmc.addon.executable' and not aid.startswith('plugin.'):
            # a script: nothing to browse, it runs
            if not folders_only:
                out.append(entry(name, 'RunAddon(%s)' % aid, icon, 'pick', '', 'RunAddon(%s)' % aid))
            continue
        out.append(entry(name, 'plugin://%s/' % aid, icon, 'folder', target))
    return out


def directory(path, target, folders_only):
    busy(True)
    try:
        result = rpc('Files.GetDirectory', {'directory': path, 'media': MEDIA.get(target, 'files'),
                                            'properties': ['title', 'thumbnail']})
    finally:
        busy(False)
    out = []
    for item in result.get('files') or []:
        file_path, label = item.get('file', ''), item.get('label') or item.get('title') or ''
        icon = item.get('thumbnail', '')
        if not file_path or file_path.rstrip('/').endswith('..'):
            continue
        if item.get('filetype') == 'directory':
            out.append(entry(label, file_path, icon, 'folder', target))
        elif file_path.lower().endswith(PLAYLISTS):
            out.append(entry(label, file_path, icon, 'pick', target))
        elif not folders_only:
            out.append(entry(label, file_path, icon, 'pick', '', 'PlayMedia("%s")' % file_path))
    return out


def show(heading, entries):
    rows = []
    for e in entries:
        li = xbmcgui.ListItem(e['label'])
        li.setArt({'icon': e['icon'] or 'DefaultFolder.png', 'thumb': e['icon'] or 'DefaultFolder.png'})
        rows.append(li)
    return xbmcgui.Dialog().select(heading, rows, useDetails=True)


def result(e):
    if e['command']:
        return {'path': e['command'], 'label': e['label'], 'target': '', 'icon': e['icon']}
    return {'path': e['path'], 'label': e['label'], 'target': e['target'], 'icon': e['icon']}


def browse(heading, folders_only=True):
    groups = [entry(loc(num), path, '', 'folder', target, content or '') for num, path, target, content in GROUPS]
    stack = []  # the folders opened, each an entry
    while True:
        if not stack:
            choice = show(heading, groups)
            if choice < 0:
                return None
            stack.append(groups[choice])
            continue
        here = stack[-1]
        if len(stack) == 1 and here['command']:  # an add-on group: the add-ons themselves
            entries = addons(here['command'], here['target'], folders_only)
        else:
            entries = directory(here['path'], here['target'], folders_only)
        if len(stack) > 1:  # a group itself cannot be chosen
            entries.insert(0, entry(loc(31108) % here['label'], here['path'], here['icon'], 'use', here['target']))
        if not entries:
            xbmcgui.Dialog().notification(heading, loc(31012))
            stack.pop()
            continue
        choice = show(here['label'], entries)
        if choice < 0:
            stack.pop()
            continue
        chosen = entries[choice]
        if chosen['kind'] == 'use':
            return result(here)
        if chosen['kind'] == 'pick':
            return result(chosen)
        stack.append(chosen)

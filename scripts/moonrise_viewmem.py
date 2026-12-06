"""Remember the view per add-on, so page 2, 3, ... of a plugin keeps the view picked on page 1.

Kodi stores the view per folder path, and every page or sub folder of a plugin has a path of its
own, so each new page fell back to the default view. The view picker (Custom_1161_ViewPicker.xml)
saves the picked view per plugin and content type:

    RunScript(special://skin/scripts/moonrise_viewmem.py,save,<view id>,plugin=<id>,content=<type>)
        -> Skin.String(moonrise.view.<plugin id>.<content type or "none">) = <view id>

and MyVideoNav.xml starts the watcher (no arguments): while the video window is open, each new
plugin folder gets the saved view of its plugin and content type. One instance at a time: a new
start takes over and the old loop ends.
"""
import sys
import time

import xbmc
import xbmcgui

HOME = 10000
TOKEN = 'moonrise.viewmem.token'
TICK = 0.25


def _key(plugin, content):
    return 'moonrise.view.%s.%s' % (plugin, content or 'none')


def save(args):
    view = args[0] if args else ''
    opts = dict(a.split('=', 1) for a in args[1:] if '=' in a)
    plugin = opts.get('plugin', '').strip()
    if plugin and view.isdigit():
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (_key(plugin, opts.get('content', '').strip()), view))


def watch():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    done = None  # folder path the saved view was applied to
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token or not xbmc.getCondVisibility('Window.IsActive(videos)'):
            break
        if not xbmc.getCondVisibility('Container.IsUpdating'):
            path = xbmc.getInfoLabel('Container.FolderPath')
            if path != done:
                done = path
                plugin = xbmc.getInfoLabel('Container.PluginName')  # only on a new folder
                if plugin:
                    view = xbmc.getInfoLabel('Skin.String(%s)' % _key(plugin, xbmc.getInfoLabel('Container.Content')))
                    if view.isdigit() and not xbmc.getCondVisibility('Control.IsVisible(%s)' % view):
                        xbmc.executebuiltin('Container.SetViewMode(%s)' % view)
        if monitor.waitForAbort(TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'save':
        save(sys.argv[2:])
    else:
        watch()

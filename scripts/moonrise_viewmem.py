"""Remember the view per add-on, so page 2, 3, ... of a plugin keeps the view picked on page 1.

Kodi stores the view per folder path, and every page or sub folder of a plugin has a path of its
own, so each new page fell back to the default view. The view picker (Custom_1161_ViewPicker.xml)
saves the picked view per plugin and content type:

    RunScript(special://skin/scripts/moonrise_viewmem.py,save,<view id>,plugin=<id>,content=<type>)
        -> Skin.String(moonrise.view.<plugin id>.<content type or "none">) = <view id>

Applying it has no loop of its own: the video library loop that runs anyway (moonrise_studio.py,
videos) calls ViewMemory.check(), so each new plugin folder gets the saved view of its plugin and
content type.
"""
import sys

import xbmc

# the watcher loop of older versions: ending it is enough to clear this property
OLD_TOKEN = 'moonrise.viewmem.token'


def _key(plugin, content):
    return 'moonrise.view.%s.%s' % (plugin, content or 'none')


def save(args):
    view = args[0] if args else ''
    opts = dict(a.split('=', 1) for a in args[1:] if '=' in a)
    plugin = opts.get('plugin', '').strip()
    if plugin and view.isdigit():
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (_key(plugin, opts.get('content', '').strip()), view))


class ViewMemory(object):
    """Call check() from a loop while the video window is in front."""

    def __init__(self):
        self.done = None    # folder path the saved view was applied to
        self.plugin = ''    # plugin of that folder ('' outside add-ons)

    def check(self):
        """True while it matters to look again soon: a folder is loading or new, or inside an add-on
        (its next page can come any moment)."""
        if xbmc.getCondVisibility('Container.IsUpdating'):
            return True
        path = xbmc.getInfoLabel('Container.FolderPath')
        if path == self.done:
            return bool(self.plugin)
        self.done = path
        self.plugin = xbmc.getInfoLabel('Container.PluginName')  # only on a new folder
        if self.plugin:
            view = xbmc.getInfoLabel('Skin.String(%s)' % _key(self.plugin, xbmc.getInfoLabel('Container.Content')))
            if view.isdigit() and not xbmc.getCondVisibility('Control.IsVisible(%s)' % view):
                xbmc.executebuiltin('Container.SetViewMode(%s)' % view)
        return True


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'save':
        save(sys.argv[2:])

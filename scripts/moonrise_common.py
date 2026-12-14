"""Helpers shared by Moonrise's scripts (imported, never run).

info_labels
    Several info labels from one xbmc.getInfoLabel call. Every getInfoLabel / getProperty takes Kodi's
    GUI lock and so competes with drawing; one call with all labels as $INFO[...] parts takes it once
    instead of once per label. Window properties are read the same way: Window(Home).Property(name).

open_image
    An artwork path read through Kodi's texture cache as a PIL image (as TMDb Helper does).

read_items / write_items
    The JSON cache files ({'v': version, 'items': {...}}) of the colour and ratings caches.

HOME, TMDBH, logger
    What every script needs: Window(Home)'s id, the condition "TMDb Helper there and not switched off"
    ($EXP[MR_TMDbH]) and a log function with the script's name.

The scripts import this after putting the skin's scripts folder on sys.path themselves (Kodi does not
always add it).
"""
import io
import json
import os
from urllib.parse import quote

import xbmc
import xbmcvfs

HOME = 10000
# TMDb Helper there and not switched off in Skin settings > Online data (as $EXP[MR_TMDbH] in Includes_Moonrise.xml)
TMDBH = 'System.AddonIsEnabled(plugin.video.themoviedb.helper) + !Skin.HasSetting(moonrise.tmdbh.off)'

# between the values of one info_labels call: a control character no title, path or rating holds
SEP = '\x1f'


def logger(name):
    """A log(msg, level) function that puts the script's name in front."""
    def log(msg, level=xbmc.LOGDEBUG):
        xbmc.log('%s: %s' % (name, msg), level)
    return log


def info_labels(*labels):
    """The values of the given info labels, in their order, from one getInfoLabel call.

    The labels are plain info labels (e.g. ListItem.Art(poster), Window(Home).Property(name)), with no
    commas or square brackets, which $INFO[...] would read as its own syntax; or a skin variable as
    $VAR[name], taken as it is. A condition is read this way through a variable that holds 1 while it is
    true (the MRPy_* variables in Includes_Moonrise.xml), so it costs no getCondVisibility call of its own."""
    if not labels:
        return []
    values = xbmc.getInfoLabel(SEP.join(label if label.startswith('$') else '$INFO[%s]' % label
                                        for label in labels)).split(SEP)
    if len(values) != len(labels):  # a value held the separator itself: read them one by one
        values = [xbmc.getInfoLabel(label) for label in labels]
    return values


def flag(name):
    """A condition of the scripts (a MRPy_* variable, see info_labels) on its own: True while it holds."""
    return xbmc.getInfoLabel('$VAR[%s]' % name) == '1'


def window_labels(*names):
    """Info labels of Window(Home) properties, for info_labels()."""
    return tuple('Window(Home).Property(%s)' % name for name in names)


def first_label(*labels):
    """The first of the given info labels that is set ('' when none is), from one getInfoLabel call."""
    for value in info_labels(*labels):
        if value:
            return value
    return ''


def open_image(path):
    """Read an artwork path through Kodi's texture cache (as TMDb Helper does) as a PIL image."""
    from PIL import Image
    if not path.startswith('image://'):
        path = 'image://%s/' % quote(path, safe='')
    with xbmcvfs.File(path, 'rb') as handle:
        data = handle.readBytes()
    return Image.open(io.BytesIO(bytes(data)))


def read_items(path, version):
    """The items of a JSON cache file, {} when it is missing, unreadable or of another version."""
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            raw = json.load(handle)
        items = raw.get('items') if raw.get('v') == version else None
        return items if isinstance(items, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def write_items(path, version, items):
    """Write a JSON cache file in one step (a temporary file replaces it). Raises OSError."""
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump({'v': version, 'items': items}, handle, separators=(',', ':'))
    os.replace(tmp, path)

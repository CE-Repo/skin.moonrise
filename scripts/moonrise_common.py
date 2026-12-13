"""Helpers shared by Moonrise's scripts (imported, never run).

info_labels
    Several info labels from one xbmc.getInfoLabel call. Every getInfoLabel / getProperty takes Kodi's
    GUI lock and so competes with drawing; one call with all labels as $INFO[...] parts takes it once
    instead of once per label. Window properties are read the same way: Window(Home).Property(name).

open_image
    An artwork path read through Kodi's texture cache as a PIL image (as TMDb Helper does).

The scripts import this after putting the skin's scripts folder on sys.path themselves (Kodi does not
always add it).
"""
import io
from urllib.parse import quote

import xbmc
import xbmcvfs

# between the values of one info_labels call: a control character no title, path or rating holds
SEP = '\x1f'


def info_labels(*labels):
    """The values of the given info labels, in their order, from one getInfoLabel call.

    The labels must be plain info labels (e.g. ListItem.Art(poster), Window(Home).Property(name)):
    no $INFO / $VAR of their own and no commas or square brackets, which $INFO[...] would read as its
    own syntax."""
    if not labels:
        return []
    values = xbmc.getInfoLabel(SEP.join('$INFO[%s]' % label for label in labels)).split(SEP)
    if len(values) != len(labels):  # a value held the separator itself: read them one by one
        values = [xbmc.getInfoLabel(label) for label in labels]
    return values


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

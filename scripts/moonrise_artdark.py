"""Is the artwork dark where the hero's buttons sit? Then the skin lifts the button bar and the
Regie/Genre chip to a lighter tone, so they do not sink into black art.

The art each hero shows is read from a hidden label with id ART_LABEL (Control.GetLabel, so the
window in front decides): the home hero (Includes_Home.xml, Home_Hero) and the video info hero
(Includes_VideoInfo.xml, VidInfo_Hero). The average brightness of the corner under the buttons
(REGION, as a share of the art box, mapped through the "scale" crop of that box) decides:

    Window(Home).Property(moonrise.dark.home)   '1' while the home hero art is dark there
    Window(Home).Property(moonrise.dark.info)   '1' while the info dialog art is dark there

Needs PIL (script.module.pil, which TMDb Helper depends on); without it nothing is set and the
bar keeps its normal tone. One instance at a time: a new start takes over and the old loop ends.
RunScript(special://skin/scripts/moonrise_artdark.py)   (Home.xml onload)
"""
import io
import time
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

HOME = 10000
TOKEN = 'moonrise.artdark.token'
ART_LABEL = 9198
TICK = 0.3
# window in front -> (property, art box width / height as drawn in the skin)
TARGETS = (
    ('Window.IsActive(movieinformation)', 'moonrise.dark.info', 1140.0 / 520.0),
    ('Window.IsActive(home)', 'moonrise.dark.home', 1140.0 / 468.0),
)
# the corner under the buttons and the chip, as a share of the art box (x0, y0, x1, y1):
# buttons/chip span about x 1170-1640 of the box 540-1680 and y 75-93 % of its height
REGION = (0.55, 0.74, 0.97, 0.95)
# average brightness (0-255) below which the bar would vanish into the art
DARK_BELOW = 56


def _open(path):
    """Read an artwork path through Kodi's texture cache (as TMDb Helper does)."""
    from PIL import Image
    if not path.startswith('image://'):
        path = 'image://%s/' % quote(path, safe='')
    with xbmcvfs.File(path, 'rb') as handle:
        data = handle.readBytes()
    return Image.open(io.BytesIO(bytes(data)))


def corner_brightness(path, box_aspect):
    """Average brightness (0-255) of REGION of the art as the skin shows it, or None."""
    try:
        img = _open(path)
        img.draft('L', (320, 320))  # JPEG: decode at reduced size
        img = img.convert('L')
        w, h = img.size
        img_aspect = float(w) / h
        x0, y0, x1, y1 = REGION
        # aspectratio "scale": the art fills the box, the overhang is cut off evenly on both sides
        if img_aspect > box_aspect:   # wider than the box: sides cut
            k = box_aspect / img_aspect
            x0, x1 = 0.5 + (x0 - 0.5) * k, 0.5 + (x1 - 0.5) * k
        else:                         # taller than the box: top and bottom cut
            k = img_aspect / box_aspect
            y0, y1 = 0.5 + (y0 - 0.5) * k, 0.5 + (y1 - 0.5) * k
        crop = img.crop((int(x0 * w), int(y0 * h), max(int(x1 * w), int(x0 * w) + 1), max(int(y1 * h), int(y0 * h) + 1)))
        value = sum(i * n for i, n in enumerate(crop.histogram())) / float(crop.size[0] * crop.size[1])
        img.close()
        return value
    except Exception as exc:  # no PIL, unreadable image, ...
        xbmc.log('moonrise_artdark: no brightness for %s (%s)' % (path, exc), xbmc.LOGDEBUG)
        return None


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    cache = {}
    shown = {}  # property -> art path it was last set for
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            return
        for cond, prop, aspect in TARGETS:
            if not xbmc.getCondVisibility(cond):
                continue
            path = xbmc.getInfoLabel('Control.GetLabel(%d)' % ART_LABEL)
            if path and shown.get(prop) != path:
                key = (path, aspect)
                if key not in cache:
                    if len(cache) > 400:
                        cache.clear()
                    cache[key] = corner_brightness(path, aspect)
                value = cache[key]
                home.setProperty(prop, '1' if value is not None and value < DARK_BELOW else '')
                shown[prop] = path
            break
        if monitor.waitForAbort(TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


if __name__ == '__main__':
    main()

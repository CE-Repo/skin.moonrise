"""Tint the whole skin with the focused film's colour ("Borrowed colour").

TMDb Helper writes the main colour of the focused artwork to
Window(Home).Property(TMDbHelper.ListItem.Colors.Main). This loop turns that one colour into
the neutral tokens of the mood shown now (ground, surfaces, lines, ink tints, panels) and stores
them as Window(Home).Property(moonrise.art.<token>); Includes_Moonrise.xml picks them up while
$EXP[MR_ArtPalette] is true. Only the active mood is written (half the property writes); when the
mood changes (22:00 / 06:00 or a pinned mood) the palette is rewritten for the new one. The accent (buttons, accent text, halo, glow) takes the film's hue
too, at the lightness and saturation of the mood's own accent.

During video playback the colour comes from the playing video's own fanart instead (TMDb Helper
sits idle in fullscreen and keeps the last focused item's colour), so the OSD matches the film
even after autoplay, a playlist or a start from outside the library. That needs PIL
(script.module.pil, which TMDb Helper depends on); without it the last focused colour stays.

The last colour stays everywhere (settings included) until another film brings a new one: when
TMDb Helper clears its colour, the palette keeps the last one. It is also saved in
Skin.String(moonrise.art.last), once it has stood for SAVE_AFTER seconds, so it comes back after
a restart.

One instance at a time: a new start takes over and the old loop ends.
RunScript(special://skin/scripts/moonrise_artcolour.py)
"""
import colorsys
import io
import time
from urllib.parse import quote

import xbmc
import xbmcgui
import xbmcvfs

HOME = 10000
TOKEN = 'moonrise.artcolour.token'
SOURCE = 'TMDbHelper.ListItem.Colors.Main'
# TMDb Helper writes the finished colour here at once and only then fades Colors.Main over ~1 s;
# reading the target directly lets this loop do one short fade of its own
TARGET = 'TMDbHelper.ListItem.colorsimage'
PREFIX = 'moonrise.art.'
# idle poll: TMDb Helper itself needs ~1 s per colour, a quarter second is plenty
TICK = 0.25
LAST = 'moonrise.art.last'
SAVE_AFTER = 3.0
# palette changes are eased in by this loop: FADE seconds, FRAME seconds per step
# (5 steps instead of 10: every step rewrites ~23 properties and makes Kodi re-resolve every
# colour variable on screen); no fade at all with "Reduce motion"
FADE = 0.4
FRAME = 0.08
NOFADE = 'Skin.HasSetting(moonrise.reducemotion)'
# same as $EXP[MR_IsNight] (Includes_Moonrise.xml)
NIGHT = ('String.IsEqual(Skin.String(moonrise.mood),night) | [[String.IsEmpty(Skin.String(moonrise.mood))'
         ' | [!String.IsEqual(Skin.String(moonrise.mood),evening) + !String.IsEqual(Skin.String(moonrise.mood),night)]]'
         ' + System.Time(22:00,06:00)]')
PLAYING = 'Player.HasVideo'
PLAYER_ART = ('Player.Art(fanart)', 'Player.Art(tvshow.fanart)', 'Player.Art(poster)',
              'Player.Art(tvshow.poster)', 'Player.Art(thumb)')
ENABLED = '!Skin.HasSetting(moonrise.noartcolour)'

# neutral tokens per mood (same values as colors/defaults.xml); the accent tokens are left alone
BASE = {
    'e': {
        'ground': 'ff2a2220', 'surface': 'ff3a2e2a', 'raised': 'ff4a3a33',
        'ink': 'fff6e9df', 'body': 'ffe2d3c7', 'ink2': 'ffbbaa9e', 'ink3': 'ffad9b8f',
        'disabled': 'ff6e5d54', 'line': 'ff44362f', 'line2': 'ff5a483f',
        'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615', 'shadow': '73120a08',
        'rain': '1ef6e9df', 'chiptext': 'fff6e9df', 'panel': 'f03a2e2a',
    },
    'n': {
        'ground': 'ff0e1424', 'surface': 'ff151d31', 'raised': 'ff1f2a47',
        'ink': 'ffb9c3d6', 'body': 'ffa7b2c7', 'ink2': 'ff8a96ad', 'ink3': 'ff7e8aa2',
        'disabled': 'ff3d4864', 'line': 'ff1b2440', 'line2': 'ff2a3556',
        'scrimtrack': 'cc0e1424', 'dimdialog': 'cc070a14', 'shadow': '8c02040a',
        'rain': '14b9c3d6', 'chiptext': 'ffb9c3d6', 'panel': 'f0151d31',
    },
}
# saturation factor per mood for the dark tokens: the evening neutrals are nearly grey and need a
# little more colour to show the film's hue; the night ones are already saturated. Light tokens
# (text) keep their saturation so text stays near-white
SAT = {'e': 1.7, 'n': 1.1}
# the film's accent is a little calmer than the mood's own one
ACCENT_SAT = 0.76
# the mood's own accent: its lightness and saturation are kept, only the hue follows the film
ACCENT = {'e': 'f2a65a', 'n': '7a9cff'}
# alpha of the accent-derived tokens (colors/defaults.xml)
ACCENT_ALPHA = {'e': {'halo': '59', 'glowa': '42'}, 'n': {'halo': '4d', 'glowa': '1f'}}


def _hls(rgb):
    return colorsys.rgb_to_hls(*[int(rgb[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def _hex(h, l, s):
    return ''.join('%02x' % int(round(max(0.0, min(1.0, c)) * 255)) for c in colorsys.hls_to_rgb(h % 1.0, l, s))


def _luminance(rgb):
    def lin(c):
        c = int(c, 16) / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(rgb[i:i + 2]) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


TOKENS = list(BASE['e']) + ['paneltint', 'accent', 'accenttext', 'halo', 'glowa', 'onaccent', 'main']


def warp(hue):
    """Pull crimson/magenta hues (300-360 deg) halfway towards red: dark tints of them read mauve
    and bright ones pink, while the film's colour is usually a red."""
    deg = hue * 360.0
    if deg > 300.0:
        deg = 360.0 - (360.0 - deg) * 0.5
    return (deg % 360.0) / 360.0


def redness(hue):
    """1.0 at pure red, falling to 0.0 at 40 deg either side."""
    deg = hue * 360.0
    dist = min(deg, 360.0 - deg)
    return max(0.0, 1.0 - dist / 40.0)


# how much darker a red accent gets than the mood's own accent: a red as light as amber reads pink
RED_DARKEN = {'e': 0.10, 'n': 0.14}


def palette(mood, rgb):
    """Rotate the mood's neutrals so its ground takes the film's hue; lightness stays."""
    base = BASE[mood]
    hue = warp(_hls(rgb)[0])
    shift = hue - _hls(base['ground'][2:])[0]
    out = {}
    for name, argb in base.items():
        h, l, s = _hls(argb[2:])
        out[name] = argb[:2] + _hex(h + shift, l, min(1.0, s * (SAT[mood] if l < 0.5 else 1.0)))
    out['paneltint'] = out['surface']
    _h, al, as_ = _hls(ACCENT[mood])
    accent = _hex(hue, al - RED_DARKEN[mood] * redness(hue), as_ * ACCENT_SAT)
    out['accent'] = 'ff' + accent
    out['accenttext'] = 'ff' + accent
    out['halo'] = ACCENT_ALPHA[mood]['halo'] + accent
    out['glowa'] = ACCENT_ALPHA[mood]['glowa'] + accent
    out['onaccent'] = 'ff' + (out['ground'][2:] if _luminance(accent) > 0.18 else out['ink'][2:])
    out['main'] = 'ff' + rgb  # the film's colour itself, for the glows behind the page
    return out


def clean(value):
    value = (value or '').strip().lower()
    if len(value) == 8:
        value = value[2:]
    if len(value) != 6:
        return None
    try:
        int(value, 16)
    except ValueError:
        return None
    return value


def _open(path):
    """Read an artwork path through Kodi's texture cache (as TMDb Helper does)."""
    from PIL import Image
    if not path.startswith('image://'):
        path = 'image://%s/' % quote(path, safe='')
    with xbmcvfs.File(path, 'rb') as handle:
        data = handle.readBytes()
    return Image.open(io.BytesIO(bytes(data)))


def image_colour(path):
    """Average colour of an image as rrggbb, or None."""
    try:
        from PIL import Image
        img = _open(path)
        img.draft('RGB', (64, 64))  # JPEG: decode at reduced size (much faster)
        img = img.convert('RGB')
        # box filter down to one pixel = the average colour, computed in C instead of Python
        r, g, b = img.resize((1, 1), Image.BOX).getpixel((0, 0))
        img.close()
        return '%02x%02x%02x' % (r, g, b)
    except Exception as exc:  # no PIL, unreadable image, ...
        xbmc.log('moonrise_artcolour: no colour from %s (%s)' % (path, exc), xbmc.LOGDEBUG)
        return None


def player_art():
    for label in PLAYER_ART:
        art = xbmc.getInfoLabel(label)
        if art:
            return art
    return ''


def _argb(value):
    return [int(value[i:i + 2], 16) for i in (0, 2, 4, 6)]


def _mix(a, b, t):
    return ''.join('%02x' % int(round(x + (y - x) * t)) for x, y in zip(a, b))


def mood():
    return 'n' if xbmc.getCondVisibility(NIGHT) else 'e'


def full_palette(rgb, mood_key):
    """{property name: argb} for the given mood."""
    return dict(('%s%s' % (PREFIX, name), value) for name, value in palette(mood_key, rgb).items())


class Fader(object):
    """Eases the stored palette from what is shown now to a new target (ease-out cubic)."""

    def __init__(self, home):
        self.home = home
        self.shown = {}     # property -> [a, r, g, b] currently written
        self.start = {}
        self.target = {}
        self.began = 0.0

    @property
    def busy(self):
        return bool(self.target) and time.time() - self.began < FADE

    def go(self, palette_map, instant=False):
        if not self.shown or instant:  # nothing shown yet: no fade from the plain palette's absence
            self.shown = dict((k, _argb(v)) for k, v in palette_map.items())
            for key, value in palette_map.items():
                self.home.setProperty(key, value)
            self.target = {}
            return
        if all(self.shown.get(k) == _argb(v) for k, v in palette_map.items()):
            return
        self.start = dict(self.shown)
        self.target = dict((k, _argb(v)) for k, v in palette_map.items())
        self.began = time.time()

    def step(self):
        if not self.target:
            return
        t = min(1.0, (time.time() - self.began) / FADE)
        eased = 1.0 - (1.0 - t) ** 3
        for key, end in self.target.items():
            begin = self.start.get(key, end)
            value = _mix(begin, end, eased)
            argb = _argb(value)
            if self.shown.get(key) != argb:  # unchanged channels: no write, no GUI update
                self.shown[key] = argb
                self.home.setProperty(key, value)
        if t >= 1.0:
            self.target = {}

    def reset(self):
        self.shown, self.start, self.target = {}, {}, {}


def clear(home):
    for name in TOKENS:
        home.clearProperty('%s%s' % (PREFIX, name))
    for mood_key in BASE:  # properties of older versions (both moods)
        for name in TOKENS:
            home.clearProperty('%s%s.%s' % (PREFIX, mood_key, name))


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    played = None      # artwork of the playing video that player_rgb belongs to
    player_rgb = None
    cache = {}
    fader = Fader(home)
    saved = last = clean(xbmc.getInfoLabel('Skin.String(%s)' % LAST))
    changed = 0.0
    current_mood = mood()
    if last:  # restore the last film's colour at once (after a restart)
        fader.go(full_palette(last, current_mood))
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            return
        if not xbmc.getCondVisibility(ENABLED):
            break
        rgb = None
        if xbmc.getCondVisibility(PLAYING):
            art = player_art()
            if art != played:
                played = art
                if art and art not in cache:
                    cache[art] = image_colour(art)
                player_rgb = cache.get(art) if art else None
            rgb = player_rgb
        else:
            played = player_rgb = None
        # no colour from TMDb Helper (cleared, other window, fresh start): keep the last one
        rgb = rgb or clean(home.getProperty(TARGET)) or clean(home.getProperty(SOURCE)) or last
        new_mood = mood()
        if rgb and rgb != last:
            last = rgb
            changed = time.time()
            current_mood = new_mood
            fader.go(full_palette(rgb, current_mood), instant=xbmc.getCondVisibility(NOFADE))
        elif last and new_mood != current_mood:
            current_mood = new_mood
            fader.go(full_palette(last, current_mood), instant=True)
        if last and last != saved and time.time() - changed > SAVE_AFTER:
            saved = last
            xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LAST, last))
        fader.step()
        if monitor.waitForAbort(FRAME if fader.busy else TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
        clear(home)


if __name__ == '__main__':
    main()

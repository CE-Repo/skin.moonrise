"""Tint the whole skin with the focused film's colour ("Borrowed colour").

TMDb Helper writes the main colour of the focused artwork to
Window(Home).Property(TMDbHelper.ListItem.Colors.Main). This loop turns that one colour into
the neutral tokens of both moods (ground, surfaces, lines, ink tints, panels) and stores them as
Window(Home).Property(moonrise.art.<e|n>.<token>); Includes_Moonrise.xml picks them up while
$EXP[MR_ArtPalette] is true. The accent (buttons, accent text, halo, glow) takes the film's hue
too, at the lightness and saturation of the mood's own accent.

One instance at a time: a new start takes over and the old loop ends.
RunScript(special://skin/scripts/moonrise_artcolour.py)
"""
import colorsys
import time

import xbmc
import xbmcgui

HOME = 10000
TOKEN = 'moonrise.artcolour.token'
SOURCE = 'TMDbHelper.ListItem.Colors.Main'
PREFIX = 'moonrise.art.'
TICK = 0.1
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
SAT = {'e': 1.8, 'n': 1.15}
# the film's accent is a little calmer than the mood's own one
ACCENT_SAT = 0.78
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


TOKENS = list(BASE['e']) + ['paneltint', 'accent', 'accenttext', 'halo', 'glowa', 'onaccent']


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


def clear(home):
    for mood in BASE:
        for name in TOKENS:
            home.clearProperty('%s%s.%s' % (PREFIX, mood, name))


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    last = None
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            return
        if not xbmc.getCondVisibility(ENABLED):
            break
        rgb = clean(home.getProperty(SOURCE))
        if rgb != last:
            last = rgb
            if rgb:
                for mood in BASE:
                    for name, value in palette(mood, rgb).items():
                        home.setProperty('%s%s.%s' % (PREFIX, mood, name), value)
            else:
                clear(home)
        if monitor.waitForAbort(TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
        clear(home)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Daylight: evening accent colour.

Derives the whole Evening palette from one accent colour (RRGGBB) and stores it in skin strings
daylight.eve.<token> (AARRGGBB), read by the colour tokens in 1080i/Includes_Daylight.xml.
Every evening colour keeps its lightness, takes the accent's hue (offset kept for the secondary glow)
and a saturation scaled by the accent's saturation, so Amber (f2a65a) gives the original palette.

RunScript(special://skin/scripts/daylight_accent.py,<arg>)
  pick    Kodi's colour picker (Kodi 20+): a HEX tile first (keyboard), Amber (the default), then the palette;
          without the picker the keyboard opens
  RRGGBB  use this colour (f2a65a = reset to the original Amber palette)
  input   ask for a colour with the keyboard (6 hex digits, a leading # is fine)
  reset   back to the original Amber palette
The chosen tile's name goes to Skin.String(daylight.eveningaccentname) (empty for a typed colour: the
settings show #RRGGBB then).
"""
import colorsys
import re
import sys

import xbmc
import xbmcgui

AMBER = 'f2a65a'
# the original Evening palette (colors/defaults.xml, e_*) without the accent tokens
EVENING = {
    'ground': 'ff2a2220', 'surface': 'ff3a2e2a', 'raised': 'ff4a3a33',
    'ink': 'fff6e9df', 'body': 'ffe2d3c7', 'ink2': 'ffbbaa9e', 'ink3': 'ffad9b8f',
    'disabled': 'ff6e5d54', 'line': 'ff44362f', 'line2': 'ff5a483f',
    'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615', 'shadow': '73120a08',
    'glowb': '29d67680', 'rain': '1ef6e9df', 'chiptext': 'fff6e9df', 'panel': 'f03a2e2a',
}
TOKENS = list(EVENING) + ['accent', 'accenttext', 'halo', 'glowa', 'onaccent', 'paneltint']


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


def palette(accent):
    ah, _al, as_ = _hls(accent)
    bh, _bl, bs = _hls(AMBER)
    # sqrt: softer accents still tint the surfaces visibly (a grey accent gives a neutral palette)
    sat = (as_ / bs) ** 0.5 if bs else 1.0
    out = {}
    for name, argb in EVENING.items():
        h, l, s = _hls(argb[2:])
        out[name] = argb[:2] + _hex(ah + (h - bh), l, min(1.0, s * sat))
    out['accent'] = 'ff' + accent
    out['accenttext'] = 'ff' + accent
    out['halo'] = '59' + accent
    out['glowa'] = '42' + accent
    # text on the accent: the dark ground on light accents, the light ink on dark ones
    out['onaccent'] = 'ff' + (out['ground'][2:] if _luminance(accent) > 0.18 else out['ink'][2:])
    # multiplies the neutral context-menu panel texture (dialogs/panel_w.png) to the derived surface
    out['paneltint'] = out['surface']
    return out


# the picker's palette: 25 families round the colour wheel plus earthy tones and grey, each in five shades
# (pastel, light, mid, vivid, dark). (family string id, hue in degrees, saturation); the shades are made
# from it in HLS, so every family covers the same lightness steps and the families stay clearly apart.
FAMILIES = [
    (31791, 0, 0.85),     # red
    (31806, 345, 0.75),   # crimson
    (31792, 10, 0.88),    # coral
    (31793, 24, 0.92),    # orange
    (31794, 32, 0.86),    # amber
    (31795, 44, 0.80),    # gold
    (31807, 54, 0.92),    # yellow
    (31796, 80, 0.65),    # lime
    (31798, 95, 0.25),    # sage
    (31797, 120, 0.45),   # green
    (31808, 145, 0.62),   # emerald
    (31809, 160, 0.55),   # mint
    (31799, 176, 0.60),   # teal
    (31800, 188, 0.80),   # cyan
    (31810, 200, 0.85),   # sky blue
    (31801, 215, 0.80),   # blue
    (31802, 235, 0.55),   # indigo
    (31803, 258, 0.70),   # violet
    (31811, 280, 0.60),   # purple
    (31812, 300, 0.70),   # magenta
    (31804, 330, 0.80),   # pink
    (31813, 350, 0.42),   # rose
    (31814, 25, 0.38),    # brown
    (31815, 38, 0.30),    # sand
    (31805, 30, 0.06),    # grey
]
# (shade name string id or None, lightness): pastel, light, mid, vivid, dark
SHADES = [(31816, 0.86), (31789, 0.75), (None, 0.64), (31817, 0.53), (31790, 0.42)]
HEX_TILE_EMPTY = '00000000'


def loc(num):
    return xbmc.getLocalizedString(num)


def palette_tiles():
    """(name, rrggbb) in picker order: Amber first, then each family pastel to dark."""
    tiles = [('%s %s' % (loc(31998), loc(31788)), AMBER)]
    seen = {AMBER}
    for family, hue, sat in FAMILIES:
        name = loc(family)
        for shade, light in SHADES:
            rgb = _hex(hue / 360.0, light, sat)
            if rgb in seen:
                continue
            seen.add(rgb)
            tiles.append(((name + ' ' + loc(shade)).strip() if shade else name, rgb))
    return tiles


def builtin(cmd):
    xbmc.executebuiltin(cmd, True)


def reset():
    builtin('Skin.Reset(daylight.eveningaccent)')
    builtin('Skin.Reset(daylight.eveningaccentname)')
    for name in TOKENS:
        builtin('Skin.Reset(daylight.eve.%s)' % name)


def apply(accent, label=''):
    accent = accent.lower()
    if accent == AMBER:
        reset()
        return
    for name, value in palette(accent).items():
        builtin('Skin.SetString(daylight.eve.%s,%s)' % (name, value))
    builtin('Skin.SetString(daylight.eveningaccent,%s)' % accent)
    if label:
        builtin('Skin.SetString(daylight.eveningaccentname,"%s")' % label.replace('"', ''))
    else:
        builtin('Skin.Reset(daylight.eveningaccentname)')


def clean(text):
    text = (text or '').strip().lstrip('#').strip()
    if text.lower().startswith('0x'):
        text = text[2:]
    return text if re.match(r'^[0-9a-fA-F]{6}$', text) else None


def ask():
    current = xbmc.getInfoLabel('Skin.String(daylight.eveningaccent)') or AMBER
    heading = xbmc.getLocalizedString(31037)
    value = current
    while True:
        value = xbmcgui.Dialog().input(heading, value.upper())
        if not value:
            return
        accent = clean(value)
        if accent:
            apply(accent)
            return
        xbmcgui.Dialog().ok(heading, xbmc.getLocalizedString(31038))


def pick():
    """Kodi's colour picker with the palette; the first tile types a HEX colour."""
    dialog = xbmcgui.Dialog()
    if not hasattr(dialog, 'colorpicker'):
        ask()
        return
    current = (xbmc.getInfoLabel('Skin.String(daylight.eveningaccent)') or AMBER).lower()
    tiles = palette_tiles()
    known = dict((rgb, name) for name, rgb in tiles)
    # the HEX tile shows a typed colour that is not in the palette; otherwise it is empty
    hex_tile = ('ff' + current) if current not in known else HEX_TILE_EMPTY
    items = [xbmcgui.ListItem(loc(31787), hex_tile, offscreen=True)]
    items += [xbmcgui.ListItem(name, 'ff' + rgb, offscreen=True) for name, rgb in tiles]
    selected = ('ff' + current) if current in known else hex_tile
    chosen = dialog.colorpicker(loc(31996), selected, colorlist=items)
    if not chosen:
        return
    chosen = chosen.lower()
    if chosen == hex_tile.lower():
        ask()
        return
    rgb = chosen[-6:]
    if rgb in known:
        apply(rgb, '' if rgb == AMBER else known[rgb])


def main(args):
    arg = args[0] if args else 'pick'
    if arg == 'pick':
        pick()
    elif arg == 'input':
        ask()
    elif arg == 'reset':
        reset()
    else:
        accent = clean(arg)
        if accent:
            apply(accent)


if __name__ == '__main__':
    main(sys.argv[1:])

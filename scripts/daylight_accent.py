# -*- coding: utf-8 -*-
"""Daylight: evening accent colour.

Derives the whole Evening palette from one accent colour (RRGGBB) and stores it in skin strings
daylight.eve.<token> (AARRGGBB), read by the colour tokens in 1080i/Includes_Daylight.xml.
Every evening colour keeps its lightness, takes the accent's hue (offset kept for the secondary glow)
and a saturation scaled by the accent's saturation, so Amber (f2a65a) gives the original palette.

RunScript(special://skin/scripts/daylight_accent.py,<arg>)
  RRGGBB  use this colour (f2a65a = reset to the original Amber palette)
  input   ask for a colour with the keyboard (6 hex digits, a leading # is fine)
  reset   back to the original Amber palette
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


def builtin(cmd):
    xbmc.executebuiltin(cmd, True)


def reset():
    builtin('Skin.Reset(daylight.eveningaccent)')
    for name in TOKENS:
        builtin('Skin.Reset(daylight.eve.%s)' % name)


def apply(accent):
    accent = accent.lower()
    if accent == AMBER:
        reset()
        return
    for name, value in palette(accent).items():
        builtin('Skin.SetString(daylight.eve.%s,%s)' % (name, value))
    builtin('Skin.SetString(daylight.eveningaccent,%s)' % accent)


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


def main(args):
    arg = args[0] if args else 'input'
    if arg == 'input':
        ask()
    elif arg == 'reset':
        reset()
    else:
        accent = clean(arg)
        if accent:
            apply(accent)


if __name__ == '__main__':
    main(sys.argv[1:])

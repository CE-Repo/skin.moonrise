"""Derive the Evening palette from one accent colour and store it as Skin.String(moonrise.eve.<token>).

RunScript(special://skin/scripts/moonrise_accent.py,<pick|input|reset|refresh|RRGGBB>)
refresh re-derives a stored custom palette when PALETTE_VERSION has changed (run from Startup.xml).
"""
import colorsys
import re
import sys

import xbmc
import xbmcgui

AMBER = 'f2a65a'
# bump when EVENING changes, so palettes stored for a custom accent are derived again
PALETTE_VERSION = '3'
EVENING = {
    'ground': 'ff2a2220', 'surface': 'ff423530', 'raised': 'ff524139',
    'ink': 'fff6e9df', 'body': 'ffe2d3c7', 'ink2': 'ffc5b6ac', 'ink3': 'ffa49183',
    'disabled': 'ff8a7469', 'line': 'ff5c4940', 'line2': 'ff715b4f',
    'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615', 'shadow': '73120a08',
    'glowb': '29d67680', 'rain': '1ef6e9df', 'chiptext': 'fff6e9df', 'panel': 'f0423530',
    'veil': 'a62a2220',
}
TOKENS = list(EVENING) + ['accent', 'accenttext', 'halo', 'glowa', 'onaccent', 'paneltint', 'version']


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
    sat = (as_ / bs) ** 0.5 if bs else 1.0
    out = {}
    for name, argb in EVENING.items():
        h, l, s = _hls(argb[2:])
        out[name] = argb[:2] + _hex(ah + (h - bh), l, min(1.0, s * sat))
    out['accent'] = 'ff' + accent
    out['accenttext'] = 'ff' + accent
    out['halo'] = '59' + accent
    out['glowa'] = '42' + accent
    out['onaccent'] = 'ff' + (out['ground'][2:] if _luminance(accent) > 0.18 else out['ink'][2:])
    out['paneltint'] = out['surface']
    return out


FAMILIES = [
    (31791, 0, 0.85),
    (31806, 345, 0.75),
    (31792, 10, 0.88),
    (31793, 24, 0.92),
    (31794, 32, 0.86),
    (31795, 44, 0.80),
    (31807, 54, 0.92),
    (31796, 80, 0.65),
    (31798, 95, 0.25),
    (31797, 120, 0.45),
    (31808, 145, 0.62),
    (31809, 160, 0.55),
    (31799, 176, 0.60),
    (31800, 188, 0.80),
    (31810, 200, 0.85),
    (31801, 215, 0.80),
    (31802, 235, 0.55),
    (31803, 258, 0.70),
    (31811, 280, 0.60),
    (31812, 300, 0.70),
    (31804, 330, 0.80),
    (31813, 350, 0.42),
    (31814, 25, 0.38),
    (31815, 38, 0.30),
    (31805, 30, 0.06),
]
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
    builtin('Skin.Reset(moonrise.eveningaccent)')
    builtin('Skin.Reset(moonrise.eveningaccentname)')
    for name in TOKENS:
        builtin('Skin.Reset(moonrise.eve.%s)' % name)


def apply(accent, label=''):
    accent = accent.lower()
    if accent == AMBER:
        reset()
        return
    for name, value in palette(accent).items():
        builtin('Skin.SetString(moonrise.eve.%s,%s)' % (name, value))
    builtin('Skin.SetString(moonrise.eve.version,%s)' % PALETTE_VERSION)
    builtin('Skin.SetString(moonrise.eveningaccent,%s)' % accent)
    if label:
        builtin('Skin.SetString(moonrise.eveningaccentname,"%s")' % label.replace('"', ''))
    else:
        builtin('Skin.Reset(moonrise.eveningaccentname)')


def clean(text):
    text = (text or '').strip().lstrip('#').strip()
    if text.lower().startswith('0x'):
        text = text[2:]
    return text if re.match(r'^[0-9a-fA-F]{6}$', text) else None


def ask():
    current = xbmc.getInfoLabel('Skin.String(moonrise.eveningaccent)') or AMBER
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
    current = (xbmc.getInfoLabel('Skin.String(moonrise.eveningaccent)') or AMBER).lower()
    tiles = palette_tiles()
    known = dict((rgb, name) for name, rgb in tiles)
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


def refresh():
    accent = clean(xbmc.getInfoLabel('Skin.String(moonrise.eveningaccent)'))
    if not accent or accent.lower() == AMBER:
        return
    if xbmc.getInfoLabel('Skin.String(moonrise.eve.version)') == PALETTE_VERSION:
        return
    apply(accent, xbmc.getInfoLabel('Skin.String(moonrise.eveningaccentname)'))


def main(args):
    arg = args[0] if args else 'pick'
    if arg == 'pick':
        pick()
    elif arg == 'input':
        ask()
    elif arg == 'reset':
        reset()
    elif arg == 'refresh':
        refresh()
    else:
        accent = clean(arg)
        if accent:
            apply(accent)


if __name__ == '__main__':
    main(sys.argv[1:])

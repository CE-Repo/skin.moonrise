"""Fixed colour (Skin settings > Colours, Interface colour: Fixed): one colour of your choice for the whole interface.

RunScript(special://skin/scripts/moonrise_accent.py,<pick|input|reset|refresh|RRGGBB>)

The script runs only when a colour is chosen (and once at start-up after PALETTE_VERSION changed): it derives the
evening, morning and night palettes from the colour with the same maths as the film colour (moonrise_artcolour.palette,
at full strength) and stores them as Skin.String(moonrise.fix.<e|m|n>.<token>) (surface, raised and accent also as
<token>.rgb for the see-through colours). Includes_Moonrise.xml picks them up while $EXP[MR_FixPalette] is true:
always while the colour is fixed, and with Film colour as the default until a cover gives a colour; nothing runs in
the background. In the evening the accent is the chosen colour itself (only lightened where it would
be unreadable on the page); in the morning it is the same colour a little lighter, at night a little darker, as
their palettes are the evening one lightened / darkened.
Amber (the skin's own colour) stores nothing: the skin then shows its own morning / day / night palette.
"""
import re
import sys

import xbmc
import xbmcgui
import xbmcvfs

SCRIPTS_DIR = xbmcvfs.translatePath('special://skin/scripts/')
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
import moonrise_artcolour as art  # noqa: E402

AMBER = 'f2a65a'
# bump when the derivation changes: Startup.xml then derives a stored colour again
PALETTE_VERSION = '3'
COLOUR = 'moonrise.fix.colour'
NAME = 'moonrise.fix.name'
VERSION = 'moonrise.fix.version'
PREFIX = 'moonrise.fix.'
# second glow of the plain backdrop (MR_GlowB): the mood's own alpha (colors/defaults.xml e_ / n_glowb)
GLOWB_ALPHA = {'e': '29', 'm': '29', 'n': '14'}
MOODS = ('e', 'm', 'n')
# morning / night accent: the chosen colour's OKLab lightness times this (as colors/defaults.xml m_ / n_accent to
# e_accent)
MOOD_ACCENT = {'m': 1.05, 'n': 0.86}
RGB_TOKENS = ('surface', 'raised', 'accent')
TOKENS = list(art.BASE['e']) + ['paneltint', 'accent', 'accenttext', 'halo', 'glowa', 'glowb', 'onaccent']

# picker tiles: (name, hue in degrees, HLS saturation); each in SHADES lightnesses
FAMILIES = [
    (31278, 0, 0.85),     # red
    (31279, 345, 0.75),   # crimson
    (31280, 10, 0.88),    # coral
    (31281, 24, 0.92),    # orange
    (31282, 44, 0.80),    # gold
    (31283, 54, 0.92),    # yellow
    (31284, 80, 0.65),    # lime
    (31285, 95, 0.25),    # sage
    (31286, 120, 0.45),   # green
    (31287, 145, 0.62),   # emerald
    (31288, 160, 0.55),   # mint
    (31289, 176, 0.60),   # teal
    (31290, 188, 0.80),   # cyan
    (31291, 200, 0.85),   # sky blue
    (31292, 215, 0.80),   # blue
    (31293, 235, 0.55),   # indigo
    (31294, 258, 0.70),   # violet
    (31295, 280, 0.60),   # purple
    (31296, 300, 0.70),   # magenta
    (31297, 330, 0.80),   # pink
    (31298, 350, 0.42),   # rose
    (31299, 25, 0.38),    # brown
    (31333, 38, 0.30),    # sand
    (31334, 30, 0.06),    # grey
]
SHADES = [(31188, 0.86), (31186, 0.75), (None, 0.64), (31189, 0.53), (31187, 0.42)]
HEX_TILE_EMPTY = '00000000'


def loc(num):
    return xbmc.getLocalizedString(num)


def builtin(cmd):
    xbmc.executebuiltin(cmd, True)


def _readable(rgb, backs, need):
    """rgb made lighter (OKLab lightness, hue and chroma kept where sRGB allows) until its contrast against every
    background in backs is at least need[i]: on the dark pages an accent only ever gets lighter."""
    if all(art.contrast(rgb, bg) >= n for bg, n in zip(backs, need)):
        return rgb
    L, C, h = art.lch(art.lab(rgb))
    best = rgb
    while L < 1.0:
        L = min(1.0, L + 0.01)
        best = art.lab_hex(art.from_lch(L, min(C, art.max_chroma(L, h)), h))
        if all(art.contrast(best, bg) >= n for bg, n in zip(backs, need)):
            break
    return best


def mood_palette(mood, accent):
    """The mood's tokens for the fixed colour accent (rrggbb)."""
    out = art.palette(mood, accent, 1.0)
    # a colour without hue (grey, near-white, near-black): the mood's own tints go neutral instead of staying amber /
    # blue (palette() leaves the mood's palette as it is for those)
    grey = 1.0 - art._smoothstep(art.GREY_FROM, art.GREY_TO, art.lch(art.lab(accent))[1])
    if grey > 0.0:
        for name, argb in art.BASE[mood].items():
            L, _C, h = art.lch(art.lab(out[name][2:]))
            out[name] = out[name][:2] + art.lab_hex(art.mix_lab(art.lab(out[name][2:]), art.from_lch(L, 0.0, h), grey))
        out['paneltint'] = out['surface']
    table = art._base_contrast(mood)
    backs = [out[b][2:] for b in art.BACK_TOKENS]
    need = [min(art.ACCENT_CONTRAST, table[('accent', b)]) - 0.01 for b in art.BACK_TOKENS]
    if mood == 'e':
        # the chosen colour itself, lightened only where it would be unreadable on the page
        rgb = _readable(accent, backs, need)
    else:
        # morning / night: the chosen colour itself, a little lighter / darker (as their palettes are the evening one
        # lightened / darkened)
        L, C, h = art.lch(art.lab(accent))
        L = min(0.99, L * MOOD_ACCENT[mood])
        rgb = _readable(art.lab_hex(art.from_lch(L, min(C, art.max_chroma(L, h)), h)), backs, need)
    out['accent'] = out['accenttext'] = 'ff' + rgb
    out['halo'] = art.ACCENT_ALPHA[mood]['halo'] + rgb
    out['glowa'] = art.ACCENT_ALPHA[mood]['glowa'] + rgb
    dark, light = out['ground'][2:], out['ink'][2:]
    out['onaccent'] = 'ff' + (dark if art.contrast(rgb, dark) >= art.contrast(rgb, light) else light)
    # the chosen colour itself (palette()'s main is the film-colour glow, lightened and made vivid to glow)
    out['glowb'] = GLOWB_ALPHA[mood] + accent
    return dict((name, out[name]) for name in TOKENS)


def reset():
    for key in (COLOUR, NAME, VERSION):
        builtin('Skin.Reset(%s)' % key)
    for mood in MOODS:
        for name in TOKENS:
            builtin('Skin.Reset(%s%s.%s)' % (PREFIX, mood, name))
        for name in RGB_TOKENS:
            builtin('Skin.Reset(%s%s.%s.rgb)' % (PREFIX, mood, name))


def apply(accent, label=''):
    accent = accent.lower()
    if accent == AMBER:
        reset()
        return
    # the colour key last: the skin uses the palette only once it is set (MR_FixPalette)
    builtin('Skin.Reset(%s)' % COLOUR)
    for mood in MOODS:
        colours = mood_palette(mood, accent)
        for name, value in colours.items():
            builtin('Skin.SetString(%s%s.%s,%s)' % (PREFIX, mood, name, value))
        for name in RGB_TOKENS:
            builtin('Skin.SetString(%s%s.%s.rgb,%s)' % (PREFIX, mood, name, colours[name][2:]))
    builtin('Skin.SetString(%s,%s)' % (VERSION, PALETTE_VERSION))
    if label:
        builtin('Skin.SetString(%s,"%s")' % (NAME, label.replace('"', '')))
    else:
        builtin('Skin.Reset(%s)' % NAME)
    builtin('Skin.SetString(%s,%s)' % (COLOUR, accent))


def clean(text):
    text = (text or '').strip().lstrip('#').strip()
    if text.lower().startswith('0x'):
        text = text[2:]
    return text.lower() if re.match(r'^[0-9a-fA-F]{6}$', text) else None


def current():
    return clean(xbmc.getInfoLabel('Skin.String(%s)' % COLOUR)) or AMBER


def palette_tiles():
    """(name, rrggbb) in picker order: Amber first, then each family pastel to dark."""
    tiles = [('%s %s' % (loc(31335), loc(31185)), AMBER)]
    seen = {AMBER}
    for family, hue, sat in FAMILIES:
        name = loc(family)
        for shade, light in SHADES:
            rgb = art._hex(hue / 360.0, light, sat)
            if rgb in seen:
                continue
            seen.add(rgb)
            tiles.append(((name + ' ' + loc(shade)).strip() if shade else name, rgb))
    return tiles


def ask():
    heading = loc(31182)
    value = current()
    while True:
        value = xbmcgui.Dialog().input(heading, value.upper())
        if not value:
            return
        accent = clean(value)
        if accent:
            apply(accent)
            return
        xbmcgui.Dialog().ok(heading, loc(31190))


def pick():
    """Kodi's colour picker with the tiles; the first tile types a HEX colour."""
    dialog = xbmcgui.Dialog()
    if not hasattr(dialog, 'colorpicker'):
        ask()
        return
    colour = current()
    tiles = palette_tiles()
    known = dict((rgb, name) for name, rgb in tiles)
    hex_tile = ('ff' + colour) if colour not in known else HEX_TILE_EMPTY
    items = [xbmcgui.ListItem(loc(31184), hex_tile, offscreen=True)]
    items += [xbmcgui.ListItem(name, 'ff' + rgb, offscreen=True) for name, rgb in tiles]
    selected = ('ff' + colour) if colour in known else hex_tile
    chosen = dialog.colorpicker(loc(31182), selected, colorlist=items)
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
    accent = clean(xbmc.getInfoLabel('Skin.String(%s)' % COLOUR))
    if not accent or xbmc.getInfoLabel('Skin.String(%s)' % VERSION) == PALETTE_VERSION:
        return
    apply(accent, xbmc.getInfoLabel('Skin.String(%s)' % NAME))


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

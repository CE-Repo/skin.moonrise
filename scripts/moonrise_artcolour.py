"""Tint the whole skin with the focused film's colour ("Borrowed colour"), taken from its poster.

Where the colour comes from
    The focused item's artwork, in the order Window(Home).Property(TMDbHelper.Colors.SourceImage) names
    (Home.xml, MyVideoNav.xml, MyMusicNav.xml: poster first, else fanart / thumb). On Home the item is the
    one of Container(TMDbHelper.WidgetContainer) (the spotlight, or the focused row), elsewhere ListItem;
    while the video / music info is open (Window(Home).Property(moonrise.art.info)) it is the info's own item.
    During video playback it is the playing video's own poster (else fanart), so the OSD matches the film
    even after autoplay, a playlist or a start from outside the library. That colour is taken once, at
    the start of the video; then the loop sleeps until playback ends (see PARK_TICK).

    The colour is computed here, once per picture: in memory and on disk
    (special://profile/addon_data/skin.moonrise/artcolour.json), so a cover seen once is never decoded
    again, and nothing is computed while the focus stays on the same cover. TMDb Helper's own colour
    service is switched off while this works (TMDbHelper.EnableColors); only without PIL is it used as before.

How the colour is found (image_colour)
    The picture is decoded at about 64x64 pixels and reduced to QUANT_COLOURS colours. Clusters that are
    nearly black or white (borders, letterbox bars, titles) and grey ones are left out; the coloured ones
    are grouped by hue and the group with the largest share x colourfulness wins, so the film's main colour
    is found instead of the muddy average of all its colours. A picture without colour (black and white)
    gives its average in linear light: grey, so the palette below keeps the mood's own colours.

How the palette is built (palette)
    In OKLCH (perceptual lightness, chroma, hue): the mood's neutral tokens (ground, surfaces, lines, ink
    tints, panels) keep their lightness and are turned to the film's hue, so text and cards stay as light
    for a yellow film as for a blue one. How much the film's hue shows follows its colourfulness: a grey or
    black and white poster leaves the mood's palette as it is instead of tinting it with a random hue. The
    accent (buttons, accent text, halo, glow) takes the film's hue at the lightness and chroma of the mood's
    own accent. Last, text and accent are checked against the backgrounds (WCAG contrast) and lightened
    where a hue would bring them below the mood's own contrast (at most the usual 4.5:1 / 3:1).

Second colour from the fanart (main2)
    Unless Skin.HasSetting(moonrise.colour.fanart.off) is set, the glow top right of the page takes the colour of
    the item's fanart, the one the page shows: while Cycle fanart is on, the picture of the cycle (this loop's own
    online one, OnlineFanart, or TMDb Helper's BlurImage.Original), so the colour changes with every picture;
    otherwise Art(fanart) / Art(tvshow.fanart). During playback it is Player.Art(fanart). Only the backdrop takes it:
    the accent, cards and text stay with the poster. It keeps the fanart's own hue, made clear and of a lightness
    that glows (GLOW_L, GLOW_VIVID); without a fanart, or with a colourless one, main2 is main.
    Its glow (glow_art_right_*.png) reaches down the right side and covers the page's own colour there with a clear
    one instead of mixing to grey; the poster's colour (main) has the same glow turned round, up the left side, and is
    made to glow the same way (a colourless poster's stays grey).

The result is stored as Window(Home).Property(moonrise.art.<token>); Includes_Moonrise.xml picks it up
while $EXP[MR_ArtPalette] is true. Only the active mood is written; when the mood changes (06:00 / 12:00 / 21:00
or a pinned mood) the palette is rewritten for the new one.

The last colour stays everywhere (settings included) until another cover brings a new one: an item
without artwork (menus, settings) keeps the last one. It is also saved in Skin.String(moonrise.art.last),
once it has stood for SAVE_AFTER seconds, so it comes back after a restart.

While Interface colour is Fixed (Skin.String(moonrise.colour.mode) = fixed, $VAR[MRPy_Fixed]) this loop stands down:
it clears its palette and reads or computes no colour (the fixed palette is stored once by moonrise_accent.py).

How strongly the film's colour shows is set in Skin.String(moonrise.colour.strength) (settings, Look):
a slider from 0 to 100 % (empty = 50). The settings button also sets
Window(Home).Property(moonrise.art.recheck), so the palette follows at once instead of at the next slow check.

One instance at a time: this loop is the main thread of Moonrise's one Python instance (moonrise_service.py,
which also runs the loops of Home, the info dialog, the library and the OSD as threads). The windows start it
(MR_PyRun) only while none runs (Window(Home).Property(moonrise.artcolour.token) empty) or the running one
belongs to another skin version or revision (moonrise.artcolour.version / .rev, e.g. after an update, which
reloads the skin but leaves running scripts as they are; $EXP[MR_PyHostDown]). A run that ends for any reason,
an error included, clears the token, so the next window starts it again. Should two start anyway, the newer
one takes over and the older loop ends.
RunScript(special://skin/scripts/moonrise_service.py)
"""
import colorsys
import json
import math
import random
import sys
import time

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper module (Kodi does not always add it to sys.path)
SCRIPTS_DIR = xbmcvfs.translatePath('special://skin/scripts/')
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from moonrise_common import (HOME, TMDBH, first_label, info_labels, logger, open_image, read_items,  # noqa: E402
                             window_labels, write_items)
from moonrise_service import RUN_LABELS, SENDER as RUN_SENDER  # noqa: E402  (the task requests)

TOKEN = 'moonrise.artcolour.token'
# the skin version the running loop belongs to (see the module doc: the skin starts a new run only when no
# run is going or the running one is of another version)
VERSION = 'moonrise.artcolour.version'
# the code revision of this loop: Home.xml / MyVideoNav.xml start a new run when the running one has another
# (moonrise.artcolour.rev), so new code runs after an update even with the same skin version. Raise it with
# every change to the instance's code (this file, moonrise_service.py) and change the number in
# $EXP[MR_PyHostDown] (Includes_Moonrise.xml) with it
REV = '13'
REV_PROP = 'moonrise.artcolour.rev'
SKIN_VERSION = 'System.AddonVersion(skin.moonrise)'
# which artwork of the focused item, as 'Art(poster)||Art(fanart)||...' (set by the windows' onload)
SOURCE_IMAGE = 'TMDbHelper.Colors.SourceImage'
DEFAULT_SOURCE = 'Art(poster)||Art(tvshow.poster)||Art(fanart)||Art(tvshow.fanart)||Art(thumb)'
# the container whose focused item counts on Home (the spotlight 9101 or the focused row)
WIDGET = 'TMDbHelper.WidgetContainer'
# set while a video or music info dialog is open (its onload / onunload): then its own item counts
# (ListItem), not the focused item of Home underneath
INFO_OPEN = 'moonrise.art.info'
# only without PIL: TMDb Helper's colour (its finished target first, else the fading Colors.Main)
TMDB_ENABLE = 'TMDbHelper.EnableColors'
TMDB_TARGET = 'TMDbHelper.ListItem.colorsimage'
# Cycle fanart (moonrise.fanart.cycle, MR_FanartCycleOn): TMDb Helper's own cycle (its blur function, see
# Includes_Moonrise.xml) only goes through the extra fanart Kodi has stored (fanart1 ...). For an item with just
# the one fanart in Kodi this loop takes over: at once a random one, then every CYCLE_SECS another of the online fanarts TMDb Helper has for
# it (its properties TMDbHelper.ListItem.fanart / fanart1-10, tvshow.fanart ... for episodes) goes to
# CYCLE_PICTURE, with the tmdb_id it belongs to in CYCLE_ID. The fanart variables show it only while the item has
# no fanart1 of its own and the id is the item's. Whether the cycle is on is read as $VAR[MRPy_FanartCycle] (SETTINGS_LABELS)
CYCLE_SECS = 10.0
KNOWN_MAX = 300   # items whose online fanart is remembered
FIRST_WAIT = 5.0   # how long a new item's online fanart is awaited for its random first picture
CYCLE_PICTURE = 'moonrise.fanart.tmdb'
CYCLE_ID = 'moonrise.fanart.tmdb.id'
CYCLE_SHOW = 'moonrise.fanart.tmdb.show'  # for seasons and episodes: their show's library id (ListItem.TvShowDBID)
TMDB_SOURCE = 'TMDbHelper.ListItem.Colors.Main'
PREFIX = 'moonrise.art.'
# poll while something changes (a focus change is seen within a tenth of a second)
TICK = 0.1
# nothing changed for IDLE_AFTER seconds: look only every IDLE_TICK seconds (back to TICK on the next change)
IDLE_AFTER = 3.0
IDLE_TICK = 0.25
# nobody has touched the remote for 15 seconds (moonrise_home.py then pauses TMDb Helper too, MRPy_HomeRest): REST_TICK.
# Read with every tick, in its one info label call (REST_LABEL: System.IdleTime(15))
REST_LABEL = '$VAR[MRPy_Idle15]'
REST_TICK = 0.5
# during playback the colour is the playing video's, taken once at its start and never changed: then the
# loop sleeps (reads nothing, computes nothing) until Kodi reports that playback stopped or another video
# started, a setting changed (NotifyAll from SkinSettings.xml), the mood switches (06:00 / 12:00 / 21:00) or Kodi
# quits. Kodi runs those reports only while the script waits in waitForAbort, so it wakes every PARK_TICK
# seconds for a plain Python check of a flag
PARK_TICK = 1.0
NOTIFY_SENDER = 'moonrise.artcolour'
WAKE_METHODS = ('Player.OnPlay', 'Player.OnAVStart', 'Player.OnStop', 'System.OnQuit')
MOOD_SWITCH = (6, 12, 21)   # hours at which the automatic mood changes (as MR_IsMorning / MR_IsNight)
# settings and the mood change rarely: checked only every SLOW_EVERY seconds
SLOW_EVERY = 5.0
# the playing video's artwork may not be there at once: read again for this long after it started
PLAYER_ART_WAIT = 10.0
LAST = 'moonrise.art.last'
LAST_FAN = 'moonrise.art.last2'   # the fanart's colour that went with it ('' = none)
SAVE_AFTER = 3.0
# The page background (ground colour and glows) is not stepped by this loop: MR_Background has two
# backdrops, a and b. The new colours go to the hidden one and moonrise.art.slot flips, so Kodi
# crossfades them on the GPU in CROSSFADE seconds (Anim_ArtCrossfade), smooth also on slow boxes
SLOT = PREFIX + 'slot'
BACKDROP = ('ground', 'glowa', 'main', 'main2')
CROSSFADE = 0.3
# the other tokens (cards, lines, text, accent) are written by this loop (eased in FADE seconds, FRAME seconds
# per step. Every step rewrites ~20 properties, each one a trip through Kodi's GUI lock, so few steps:
# FADE / FRAME = 4 rounds, in step with the backdrop's crossfade)
FADE = 0.3
FRAME = 0.075
# tokens only the backdrop uses: not stepped at all
BACKDROP_ONLY = ('glowa', 'main', 'main2')
# a focused cover must stand this long before the palette follows it: scrolling through a row recolours
# once, when it stops, instead of once per film passed. A cover not in the cache waits a little longer,
# so no picture is decoded for a film only passed over
SETTLE = 0.08
DECODE_SETTLE = 0.25
# poster first, as TMDbHelper.Colors.SourceImage (Home.xml, MyVideoNav.xml)
PLAYER_ART = ('Player.Art(poster)', 'Player.Art(tvshow.poster)', 'Player.Art(fanart)',
              'Player.Art(tvshow.fanart)', 'Player.Art(thumb)')

# --- colour cache on disk ---------------------------------------------------------------------
CACHE_FILE = 'special://profile/addon_data/skin.moonrise/artcolour.json'
# raise when image_colour() changes: colours of the old method are then computed again
CACHE_VERSION = 2
CACHE_MAX = 4000          # pictures kept (the least recently used dropped)
CACHE_SAVE_AFTER = 5.0    # written once nothing new was added for this long (and when the loop ends)

# --- image analysis ---------------------------------------------------------------------------
ANALYSE_SIZE = 64         # the picture is decoded / scaled to at most this many pixels a side
QUANT_COLOURS = 12        # colour clusters it is reduced to
DARK_L = 0.20             # OKLab lightness below this: black, borders, letterbox bars
LIGHT_L = 0.95            # above this: white, titles, paper
COLOURFUL_C = 0.025       # OKLCH chroma below this: grey, no hue worth taking
HUE_GROUP = math.radians(32)   # clusters this close in hue count as one colour
CHROMA_BIAS = 0.03        # score = share x (chroma + CHROMA_BIAS): a big calm area beats a small loud spot

# neutral tokens per mood (same values as colors/defaults.xml); the accent tokens are left alone. The night palette
# is the evening one a little darker (backgrounds -20 %, text -10 % OKLab lightness), so night and evening take the
# film's colour alike; the morning palette is the evening one a little lighter (backgrounds +15 %, text +7 %)
BASE = {
    'e': {
        'ground': 'ff2a2220', 'surface': 'ff423530', 'raised': 'ff524139',
        'ink': 'fff6e9df', 'body': 'ffe2d3c7', 'ink2': 'ffc5b6ac', 'ink3': 'ffa49183',
        'disabled': 'ff8a7469', 'line': 'ff5c4940', 'line2': 'ff715b4f',
        'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615', 'shadow': '73120a08',
        'rain': '1ef6e9df', 'chiptext': 'fff6e9df', 'panel': 'f0423530',
    },
    'm': {
        'ground': 'ff342c29', 'surface': 'ff50423d', 'raised': 'ff625149',
        'ink': 'fffffbf8', 'body': 'fff6e7db', 'ink2': 'ffd7c8bd', 'ink3': 'ffb39f91',
        'disabled': 'ffa58e82', 'line': 'ff6e5a51', 'line2': 'ff877064',
        'scrimtrack': 'cc342c29', 'dimdialog': 'cc231d1c', 'shadow': '73170f0d',
        'rain': '1efffbf8', 'chiptext': 'fffffbf8', 'panel': 'f050423d',
    },
    'n': {
        'ground': 'ff1d1614', 'surface': 'ff30241f', 'raised': 'ff3d2d25',
        'ink': 'ffd7cac1', 'body': 'ffc6b7ab', 'ink2': 'ffac9d94', 'ink3': 'ff8f7d6f',
        'disabled': 'ff685349', 'line': 'ff45332a', 'line2': 'ff554035',
        'scrimtrack': 'cc1d1614', 'dimdialog': 'cc130d0c', 'shadow': '8c0b0504',
        'rain': '14d7cac1', 'chiptext': 'ffd7cac1', 'panel': 'f030241f',
    },
}
# chroma factor per mood for the dark tokens: the evening neutrals are nearly grey and need a
# little more colour to show the film's hue; the night ones are already saturated. Light tokens (text)
# get less (SAT_LIGHT), so text stays near-white. (Set so the palette is on average as colourful as the
# earlier HLS one, which gained chroma whenever it turned the brownish neutrals to another hue.)
SAT = {'e': 2.3, 'm': 2.3, 'n': 2.3}
SAT_LIGHT = {'e': 1.4, 'm': 1.4, 'n': 1.4}
# the film's accent: chroma factor on the mood accent's vividness (set so it is on average as colourful
# as the earlier HLS accent; amber has more room in sRGB than most hues, hence above 1 in the evening)
ACCENT_SAT = {'e': 1.1, 'm': 1.1, 'n': 1.1}
# the mood's own accent: its lightness and its chroma relative to the most sRGB allows (so a red accent is
# as vivid as the amber one, not as pale) are kept, only the hue follows the film
ACCENT = {'e': 'f2a65a', 'm': 'ffb368', 'n': 'cd8435'}
# upper bound on the film accent's OKLCH chroma, whatever its hue: sRGB allows green, purple and red a far
# higher chroma than amber, so 'as vivid as amber relative to the gamut' turned neon there. Capped a little
# above the mood accent's own chroma (about 0.13), every film accent stays as calm as the amber one.
ACCENT_MAX_C = 0.135
# how colourful the film's colour must be for its hue to show (OKLCH chroma): below GREY_FROM the mood's
# palette stays as it is, above GREY_TO the hue shows fully, in between it is blended in
GREY_FROM = 0.02
GREY_TO = 0.07
# contrast kept (WCAG): text against the backgrounds, the accent against the page; never more than the
# mood's own palette has (its dimmer text tints are below 4.5:1 on purpose)
TEXT_TOKENS = ('ink', 'body', 'ink2', 'ink3', 'chiptext')
BACK_TOKENS = ('ground', 'surface', 'raised')
TEXT_CONTRAST = 4.5
ACCENT_CONTRAST = 3.0
# colour strength (Skin.String(moonrise.colour.strength), 0-100 %): factor on the chroma of the
# borrowed palette (neutrals, text tints, the page glow) and, milder, of the accent so buttons and the
# focus stay recognisable
STRENGTH = 'moonrise.colour.strength'
RECHECK = 'moonrise.art.recheck'
# values of the earlier three-step setting
LEGACY = {'subtle': 35, 'normal': 65, 'strong': 100}
ACCENT_FLOOR = 0.55
# second colour from the fanart (see the module doc): off while Skin.HasSetting(moonrise.colour.fanart.off) ($VAR[MRPy_FanOff])
# the two page glows (the cover's main bottom left, the fanart's main2 top right, _glowing): their OKLab lightness kept
# in this range: darker would not glow on the dark page, lighter turns pale (and a light colour mixed thinly over the
# page's own hue goes grey; the glows are strong instead, see glow_art_right_*.png)
GLOW_L = (0.46, 0.62)
# their chroma at least this share of the most sRGB has at its lightness and hue (0 % / 100 % colour strength):
# a clear colour, not a muddy one, where it covers the page's own
GLOW_VIVID = (0.55, 0.85)
# the focused item's fanart, as the fanart variables pick it (prefix: 'ListItem.' or 'Container(id).ListItem.')
FAN_ITEM = ('Art(fanart)', 'Art(tvshow.fanart)', 'UniqueID(tmdb)')
FAN_HOME = window_labels('TMDbHelper.ListItem.BlurImage.Original', 'TMDbHelper.ListItem.tmdb_id')
PLAYER_FAN = ('Player.Art(fanart)', 'Player.Art(tvshow.fanart)')
# slider position when nothing is set
DEFAULT_STRENGTH = 0.33
# chroma factor at 0 % on the slider (below half the colour the palette turns a flat grey)
SLIDER_FLOOR = 0.5


log = logger('moonrise_artcolour')


# the settings the loop looks at every SLOW_EVERY seconds, read in one info label call (each call takes Kodi's GUI
# lock): the palette mood ($VAR[MRPy_Mood]: n / m / e), the colour strength, the fanart's colour switched off, Cycle fanart on
# (MRPy_* in Includes_Moonrise.xml), and Interface colour: Fixed (MRPy_Fixed)
SETTINGS_LABELS = ('$VAR[MRPy_Mood]', 'Skin.String(%s)' % STRENGTH, '$VAR[MRPy_FanOff]', '$VAR[MRPy_FanartCycle]',
                   '$VAR[MRPy_Fixed]')


def settings():
    """(mood 'n' / 'm' / 'e', colour strength 0.0-1.0, fanart colour off, Cycle fanart on, colour fixed), from one info
    label call."""
    mood, level, fan_off, cycle, fixed = info_labels(*SETTINGS_LABELS)
    return mood if mood in BASE else 'e', strength(level), fan_off == '1', cycle == '1', fixed == '1'


def strength(value):
    """The slider's value (Skin.String(moonrise.colour.strength)) as 0.0-1.0 (0.33 when unset or unreadable)."""
    value = value.strip().lower()
    value = LEGACY.get(value, value)
    if value == '':
        return DEFAULT_STRENGTH
    try:
        return max(0.0, min(1.0, int(value) / 100.0))
    except (TypeError, ValueError):
        return DEFAULT_STRENGTH


# alpha of the accent-derived tokens (colors/defaults.xml)
ACCENT_ALPHA = {'e': {'halo': '59', 'glowa': '42'}, 'm': {'halo': '59', 'glowa': '42'},
                'n': {'halo': '4d', 'glowa': '1f'}}


# ==============================================================================================
# colour maths: sRGB <-> OKLab / OKLCH (Bjoern Ottosson), WCAG contrast
# ==============================================================================================
def _hls(rgb):
    return colorsys.rgb_to_hls(*[int(rgb[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def _hex(h, l, s):
    return ''.join('%02x' % int(round(max(0.0, min(1.0, c)) * 255)) for c in colorsys.hls_to_rgb(h % 1.0, l, s))


def _to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _cbrt(x):
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def _linear_rgb(rgb):
    return tuple(_to_linear(int(rgb[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def _lab_linear(r, g, b):
    l = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _linear_lab(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def lab(rgb):
    """rrggbb -> (L, a, b)"""
    return _lab_linear(*_linear_rgb(rgb))


def lab_hex(lab_value):
    """(L, a, b) -> rrggbb (channels outside sRGB clipped)."""
    return ''.join('%02x' % int(round(max(0.0, min(1.0, _to_srgb(max(0.0, min(1.0, c))))) * 255))
                   for c in _linear_lab(lab_value))


def lch(lab_value):
    L, a, b = lab_value
    return L, math.hypot(a, b), math.atan2(b, a)


def _in_gamut(lab_value, eps=1e-4):
    return all(-eps <= c <= 1.0 + eps for c in _linear_lab(lab_value))


def from_lch(L, C, h):
    """(L, C, h) -> (L, a, b); chroma reduced as far as needed to stay inside sRGB (hue and lightness kept)."""
    L = max(0.0, min(1.0, L))
    point = (L, C * math.cos(h), C * math.sin(h))
    if _in_gamut(point):
        return point
    low, high = 0.0, C
    for _ in range(14):
        mid = (low + high) / 2.0
        if _in_gamut((L, mid * math.cos(h), mid * math.sin(h))):
            low = mid
        else:
            high = mid
    return L, low * math.cos(h), low * math.sin(h)


def max_chroma(L, h):
    """The most chroma sRGB has at this lightness and hue."""
    return lch(from_lch(L, 0.4, h))[1] or 1e-6


def mix_lab(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def chroma(rgb):
    return lch(lab(rgb))[1]


def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _luminance(rgb):
    r, g, b = _linear_rgb(rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


TOKENS = list(BASE['e']) + ['paneltint', 'accent', 'accenttext', 'halo', 'glowa', 'onaccent', 'main', 'main2']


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


# how much darker (OKLab lightness) a red accent gets than the mood's own accent: a red as light as amber reads pink
RED_DARKEN = {'e': 0.12, 'm': 0.12, 'n': 0.14}


def _film_hue(rgb):
    """The film colour's OKLCH hue after warp() (computed on the HLS hue, as before), and its redness."""
    h, l, s = _hls(rgb)
    warped = warp(h)
    return lch(lab(_hex(warped, l, s)))[2], redness(warped)


def _lift(rgb, against, need):
    """rgb with its lightness moved away from the backgrounds `against` until every contrast is at
    least need[i] (or lightness runs out). Hue and chroma are kept where sRGB allows."""
    if all(contrast(rgb, bg) >= n for bg, n in zip(against, need)):
        return rgb
    L, C, h = lch(lab(rgb))
    lighter = _luminance(rgb) >= max(_luminance(bg) for bg in against)
    step = 0.01 if lighter else -0.01
    best = rgb
    for _ in range(60):
        L += step
        if not 0.0 <= L <= 1.0:
            break
        best = lab_hex(from_lch(L, C, h))
        if all(contrast(best, bg) >= n for bg, n in zip(against, need)):
            break
    return best


_BASE_CONTRAST = {}


def _base_contrast(mood):
    """The mood's own contrasts: {(text token, back token): ratio}, plus the accent against ground / surface."""
    if mood not in _BASE_CONTRAST:
        base = BASE[mood]
        table = {}
        for text in TEXT_TOKENS:
            for back in BACK_TOKENS:
                table[(text, back)] = contrast(base[text][2:], base[back][2:])
        for back in BACK_TOKENS:
            table[('accent', back)] = contrast(ACCENT[mood], base[back][2:])
        _BASE_CONTRAST[mood] = table
    return _BASE_CONTRAST[mood]


def _glowing(colour, own, k, scale=1.0):
    """A page glow (rrggbb): colour's hue made to glow on the dark page, blended over own (rrggbb) by how colourful
    colour is. Its lightness kept within GLOW_L, its chroma (times scale) at least GLOW_VIVID of the most sRGB allows
    (by the strength k). A colour without chroma: own as it is (a black and white picture gets no random hue)."""
    cL, cC, ch = lch(lab(colour))
    weight = _smoothstep(GREY_FROM, GREY_TO, cC)
    if weight <= 0.0:
        return own
    L = max(GLOW_L[0], min(GLOW_L[1], cL))
    level = max(0.0, min(1.0, (k - SLIDER_FLOOR) / (1.0 - SLIDER_FLOOR)))
    vivid = GLOW_VIVID[0] + (GLOW_VIVID[1] - GLOW_VIVID[0]) * level
    tinted = from_lch(L, max(cC * scale, vivid * max_chroma(L, ch)), ch)
    return lab_hex(mix_lab(lab(own), tinted, weight))


def second_glow(main, fan, k):
    """main2: the fanart's colour fan (rrggbb or None) for the glow top right, next to the cover's glow main
    (rrggbb, already at strength k), made to glow (_glowing); its hue is the fanart's own. No fanart or a colourless
    one: main."""
    if not fan:
        return main
    return _glowing(fan, main, k)


def palette(mood, rgb, level=1.0, fan=None):
    """The mood's tokens turned to the film's hue (OKLCH: lightness stays). level (0.0-1.0, the colour
    strength slider) scales how much of the film's colour shows; a film colour without chroma leaves the
    mood's own palette. fan: the fanart's colour (rrggbb or None) for the second glow (main2)."""
    # the slider covers the useful half: 0 % = half the film's colour, 100 % = all of it
    k = SLIDER_FLOOR + (1.0 - SLIDER_FLOOR) * max(0.0, min(1.0, level))
    k_accent = ACCENT_FLOOR + (1.0 - ACCENT_FLOOR) * k
    base = BASE[mood]
    film = lab(rgb)
    weight = _smoothstep(GREY_FROM, GREY_TO, lch(film)[1])
    hue, red = _film_hue(rgb)
    shift = hue - lch(lab(base['ground'][2:]))[2]
    out = {}
    for name, argb in base.items():
        own = lab(argb[2:])
        L, C, h = lch(own)
        factor = (SAT if _hls(argb[2:])[1] < 0.5 else SAT_LIGHT)[mood] * k
        tinted = from_lch(L, C * factor, h + shift)
        out[name] = argb[:2] + lab_hex(mix_lab(own, tinted, weight))
    # accent: the film's hue at the mood accent's lightness and (calmer) relative chroma
    own = lab(ACCENT[mood])
    aL, aC, ah = lch(own)
    tL = aL - RED_DARKEN[mood] * red
    vivid = aC / max_chroma(aL, ah)
    tinted = from_lch(tL, min(vivid * max_chroma(tL, hue) * ACCENT_SAT[mood], ACCENT_MAX_C) * k_accent, hue)
    accent = lab_hex(mix_lab(own, tinted, weight))
    # contrast: never below the mood's own palette (at most TEXT_CONTRAST / ACCENT_CONTRAST)
    table = _base_contrast(mood)
    backs = [out[b][2:] for b in BACK_TOKENS]
    for text in TEXT_TOKENS:
        need = [min(TEXT_CONTRAST, table[(text, b)]) - 0.01 for b in BACK_TOKENS]
        out[text] = out[text][:2] + _lift(out[text][2:], backs, need)
    accent = _lift(accent, backs, [min(ACCENT_CONTRAST, table[('accent', b)]) - 0.01 for b in BACK_TOKENS])
    out['paneltint'] = out['surface']
    out['accent'] = 'ff' + accent
    out['accenttext'] = 'ff' + accent
    out['halo'] = ACCENT_ALPHA[mood]['halo'] + accent
    out['glowa'] = ACCENT_ALPHA[mood]['glowa'] + accent
    # text on the accent: the page colour or the ink, whichever reads better
    dark, light = out['ground'][2:], out['ink'][2:]
    out['onaccent'] = 'ff' + (dark if contrast(accent, dark) >= contrast(accent, light) else light)
    # the film's colour for the glow bottom left (less chroma below full strength), made to glow as the fanart's
    # (_glowing): a dark or muddy cover colour still shows on the dark page, a grey one stays as it is
    if k < 1.0:
        L, C, h = lch(film)
        plain = lab_hex(from_lch(L, C * k, h))
    else:
        plain = rgb
    out['main'] = 'ff' + _glowing(rgb, plain, k, k)
    out['main2'] = 'ff' + second_glow(out['main'][2:], fan, k)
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


# ==============================================================================================
# the colour of a picture
# ==============================================================================================
def have_pil():
    try:
        from PIL import Image  # noqa: F401
        return True
    except Exception:
        return False


def main_colour(img):
    """The main colour of a PIL image as rrggbb (see the module's docstring)."""
    from PIL import Image
    if img.mode in ('RGBA', 'LA', 'PA') or (img.mode == 'P' and 'transparency' in img.info):
        # transparent parts (logos, music thumbs) count as black, i.e. are left out like borders
        img = img.convert('RGBA')
        back = Image.new('RGBA', img.size, (0, 0, 0, 255))
        back.alpha_composite(img)
        img = back
    img = img.convert('RGB')
    if max(img.size) > ANALYSE_SIZE:
        img.thumbnail((ANALYSE_SIZE, ANALYSE_SIZE), getattr(Image, 'BOX', 4))
    # method 2 = fast octree (Pillow's constant moved between versions)
    quant = img.quantize(colors=QUANT_COLOURS, method=2)
    pal = quant.getpalette()
    clusters = []  # (count, lab, rgb)
    for count, index in quant.getcolors(256) or ():
        rgb = '%02x%02x%02x' % tuple(pal[index * 3:index * 3 + 3])
        clusters.append((count, lab(rgb), rgb))
    quant.close()
    if not clusters:
        return None
    # coloured clusters, grouped by hue (largest first, so a group is named after its main cluster)
    groups = []  # [hue, score, weight, sum L, sum a, sum b]
    for count, value, _rgb in sorted(clusters, key=lambda c: -c[0]):
        L, C, h = lch(value)
        if L < DARK_L or L > LIGHT_L or C < COLOURFUL_C:
            continue
        for group in groups:
            if abs(math.atan2(math.sin(h - group[0]), math.cos(h - group[0]))) <= HUE_GROUP:
                break
        else:
            group = [h, 0.0, 0, 0.0, 0.0, 0.0]
            groups.append(group)
        group[1] += count * (C + CHROMA_BIAS)
        group[2] += count
        group[3] += count * value[0]
        group[4] += count * value[1]
        group[5] += count * value[2]
    if groups:
        best = max(groups, key=lambda g: g[1])
        return lab_hex((best[3] / best[2], best[4] / best[2], best[5] / best[2]))
    # no colour at all (black and white, a dark still): the average in linear light, i.e. a grey
    total = float(sum(c[0] for c in clusters))
    mean = [0.0, 0.0, 0.0]
    for count, _value, rgb in clusters:
        for i, c in enumerate(_linear_rgb(rgb)):
            mean[i] += c * count / total
    return lab_hex(_lab_linear(*mean))


def image_colour(path):
    """Main colour of an artwork path as rrggbb, or None (no PIL, unreadable image, ...)."""
    try:
        img = open_image(path)
        img.draft('RGB', (ANALYSE_SIZE, ANALYSE_SIZE))  # JPEG: decode at reduced size (much faster)
        try:
            return main_colour(img)
        finally:
            img.close()
    except Exception as exc:
        log('no colour from %s (%s)' % (path, exc))
        return None


class ColourCache(object):
    """{artwork path: rrggbb} in memory and on disk; the least recently used entries are dropped first."""

    def __init__(self):
        self.path = xbmcvfs.translatePath(CACHE_FILE)
        self.data = {}
        self.dirty = False
        self.touched = 0.0
        self.data = read_items(self.path, CACHE_VERSION)

    def get(self, key):
        value = self.data.pop(key, None)
        if value is not None:
            self.data[key] = value  # now the most recent (dicts keep their order)
        return value

    def colour(self, key):
        """The cached colour of a picture, computed (once) when not known yet."""
        value = self.get(key)
        if value is None:
            value = image_colour(key)
            if value:
                self.data[key] = value
                self.dirty = True
                self.touched = time.time()
                while len(self.data) > CACHE_MAX:
                    del self.data[next(iter(self.data))]
        return value

    def save(self):
        if not self.dirty:
            return
        # another run (a takeover) may have written meanwhile: keep its entries, ours are the newer ones
        disk = read_items(self.path, CACHE_VERSION)
        merged = dict((k, v) for k, v in disk.items() if k not in self.data)
        merged.update(self.data)
        while len(merged) > CACHE_MAX:
            del merged[next(iter(merged))]
        self.data = merged
        try:
            write_items(self.path, CACHE_VERSION, self.data)
            self.dirty = False
        except OSError as exc:
            log('cache not saved (%s)' % exc, xbmc.LOGWARNING)


def player_art():
    return first_label(*PLAYER_ART)


def fanart_of(values, online, cycle_on):
    """The fanart the page shows for the focused item, as its fanart variables pick it. values: what the loop read
    for FAN_ITEM (with the item's prefix) and FAN_HOME."""
    own, show, item_id, blur, helper_id = values
    base = own or show
    if cycle_on:
        picture = online.current()
        if picture:
            return picture
        # TMDb Helper's cycle through Kodi's extra fanart: only while it is this item's
        if blur and (blur == base or (helper_id and helper_id in (item_id, online.key))):
            return blur
    return base


# Window(Home)'s properties a tick of the loop needs and whether the remote rests (REST_LABEL); read with one info
# label call together with the focused item's artwork labels (Focus.labels, see main)
HOME_LABELS = window_labels(TOKEN, RECHECK, SOURCE_IMAGE, INFO_OPEN, WIDGET, TMDB_TARGET, TMDB_SOURCE) + (REST_LABEL,)
# moonrise_service's task requests (moonrise.run.*, RUN_LABELS) are read in the same call
TICK_BASE = len(HOME_LABELS) + len(RUN_LABELS)
# TMDb Helper's id and online fanart of the focused item, read with them while Cycle fanart is on
FANART_LABELS = window_labels('TMDbHelper.ListItem.tmdb_id', *('TMDbHelper.ListItem.%sfanart%s' % (kind, i or '')
                                                               for kind in ('', 'tvshow.') for i in range(11)))


class OnlineFanart(object):
    """Cycle fanart for items with a single fanart in Kodi: TMDb Helper's online fanart, shuffled, no repeats.
    Movies and shows are known by Kodi's own tmdb id at once, seasons and episodes by their show's (looked up
    once per show in the library), and the fanart TMDb Helper had for them is remembered (KNOWN_MAX items):
    back on one, a random picture of it is shown without waiting for TMDb Helper."""

    def __init__(self, home):
        self.home = home
        self.id = None
        self.since = 0.0
        self.order = []
        self.shown = None
        self.waiting = False  # a new item: its first picture is taken as soon as its fanart is known
        self.shown_key = None  # the item key the shown picture belongs to
        self.known = {}       # id: its online fanart, oldest first
        self.shows = {}       # a show's library id: its tmdb id ('' when it has none)
        self.clear()

    def clear(self):
        self.id = None
        self.drop()

    def show_id(self, dbid):
        """The tmdb id of the library show dbid, read once per show."""
        if dbid not in self.shows:
            tmdb_id = ''
            try:
                reply = json.loads(xbmc.executeJSONRPC(json.dumps({
                    'jsonrpc': '2.0', 'id': 1, 'method': 'VideoLibrary.GetTVShowDetails',
                    'params': {'tvshowid': int(dbid), 'properties': ['uniqueid']}})))
                tmdb_id = str(reply['result']['tvshowdetails'].get('uniqueid', {}).get('tmdb') or '')
            except (KeyError, TypeError, ValueError) as exc:
                log('no tmdb id for show %s (%s)' % (dbid, exc))
            if len(self.shows) > KNOWN_MAX:
                self.shows.clear()
            self.shows[dbid] = tmdb_id
        return self.shows[dbid]

    def update(self, values, item_id, dbtype, show_dbid, extras, now):
        """values: what the loop read for FANART_LABELS this tick; item_id, dbtype, show_dbid: the focused
        item's UniqueID(tmdb), DBType and TvShowDBID in Kodi; extras: whether Kodi has extra fanart for it
        (Art(fanart1) or Art(tvshow.fanart1)), which TMDb Helper's own cycle goes through."""
        helper_id = values[0]
        show = show_dbid if dbtype in ('season', 'episode') and show_dbid.isdigit() else ''
        if show:  # TMDb Helper's id of a season or an episode is its show's
            own = self.show_id(show)
        else:
            own = item_id if item_id and dbtype in ('movie', 'tvshow') else ''
        # the rest: TMDb Helper's id; music and other items have no online fanart (an id left from the last video
        # would cycle its pictures there)
        key = own or (helper_id if dbtype in ('movie', 'tvshow', 'season', 'episode') else '')
        found = []
        if helper_id and (not own or helper_id == own):  # TMDb Helper's properties are this item's
            for value in values[1:]:
                if value and value not in found:
                    found.append(value)
            if len(found) > 1:
                self.known.pop(key, None)
                self.known[key] = found
                if len(self.known) > KNOWN_MAX:
                    del self.known[next(iter(self.known))]
        ident = (key, item_id, dbtype)  # each episode of a show is an item of its own, with the show's fanart
        if ident != self.id:
            # a new item (or back on an earlier one). As Arctic Fuse 3 with TMDb Helper's cycle: the picture
            # shown stays until the new item's random one is there. Without an id, or with extra fanart in
            # Kodi (TMDb Helper's own cycle shows those), it goes at once
            self.id, self.since, self.order, self.waiting = ident, now, [], bool(key) and not extras
            if not self.waiting:
                self.drop()
        if not self.waiting and (not key or extras):
            return
        if self.waiting:
            if now - self.since >= FIRST_WAIT:  # nothing coming for it: its own fanart
                self.waiting = False
                self.drop()
        elif now - self.since < CYCLE_SECS:
            return
        if len(found) < 2:
            found = self.known.get(key) or []
            if len(found) < 2:
                return
        self.waiting = False
        self.since = now
        self.order = [p for p in self.order if p in found]
        if not self.order:
            self.order = [p for p in found if p != self.shown]
            random.shuffle(self.order)
        self.shown = self.order.pop()
        self.shown_key = key
        # the picture with the item it belongs to (the fanart variables of Home's hero check it)
        self.home.setProperty(CYCLE_PICTURE, self.shown)
        self.home.setProperty(CYCLE_ID, key)
        if show and own:
            self.home.setProperty(CYCLE_SHOW, show)
        else:
            self.home.clearProperty(CYCLE_SHOW)

    @property
    def key(self):
        """The focused item's key (its tmdb id, a season's or an episode's that of its show), '' when unknown."""
        return self.id[0] if self.id else ''

    def current(self):
        """The online picture the fanart variables show for the focused item, or '' (none, or still the last item's)."""
        return self.shown if self.shown and self.shown_key == self.key else ''

    def drop(self):
        """No online picture for the focused item: the fanart variables fall back to TMDb Helper's / its own."""
        self.shown = None
        self.shown_key = None
        self.home.clearProperty(CYCLE_PICTURE)
        self.home.clearProperty(CYCLE_ID)
        self.home.clearProperty(CYCLE_SHOW)


class Focus(object):
    """The focused item's artwork path (the first of SOURCE_IMAGE that is set). The loop reads the labels
    of the last source (Focus.labels) in its one info label call per tick and passes their values to art();
    only when the window's source or Home's container has changed are the new labels read on their own."""

    def __init__(self):
        self.key = None
        self.labels = ()

    def art(self, spec, info_open, widget, values=()):
        """spec, info_open, widget: Window(Home)'s SOURCE_IMAGE, INFO_OPEN and WIDGET; values: what the
        loop read for self.labels in the same call (all read again here when the labels change)."""
        spec = spec or DEFAULT_SOURCE
        # the info dialog: its own item, whatever Home's container underneath has focused
        if info_open:
            widget = ''
        if (spec, widget) != self.key:
            self.key = (spec, widget)
            prefix = 'Container(%s).ListItem.' % widget if widget.isdigit() else 'ListItem.'
            self.labels = tuple(prefix + part.strip() for part in spec.split('||') if part.strip())
            return first_label(*self.labels)
        for value in values:
            if value:
                return value
        return ''


def _argb(value):
    return [int(value[i:i + 2], 16) for i in (0, 2, 4, 6)]


def _mix(a, b, t):
    return ''.join('%02x' % int(round(x + (y - x) * t)) for x, y in zip(a, b))


# tokens the see-through colours put their own alpha in front of (MR_SurfaceCard, MR_SurfaceOsd, MR_RaisedOsd,
# MR_AccentRing in Includes_Moonrise.xml): written a second time as <property>.rgb, without the alpha
RGB_KEYS = frozenset('%s%s' % (PREFIX, name) for name in ('surface', 'raised', 'accent'))


def stepped(colours):
    """{property name: argb} of a palette() result, without the backdrop-only tokens."""
    return dict(('%s%s' % (PREFIX, name), value) for name, value in colours.items()
                if name not in BACKDROP_ONLY)


class Backdrop(object):
    """Paints the hidden backdrop of MR_Background and flips to it; Kodi does the crossfade."""

    def __init__(self, home):
        self.home = home
        self.slot = home.getProperty(SLOT) if home.getProperty(SLOT) in ('a', 'b') else ''
        self.flipped = 0.0

    def _paint(self, slot, colours):
        for name in BACKDROP:
            self.home.setProperty('%s%s.%s' % (PREFIX, slot, name), colours[name])

    @property
    def busy(self):
        return time.time() - self.flipped < CROSSFADE

    def go(self, colours, instant=False):
        """colours: a palette() result."""
        if not self.slot or instant:
            self.slot = self.slot or 'a'
            self._paint(self.slot, colours)
            self.home.setProperty(SLOT, self.slot)
            return
        new = 'b' if self.slot == 'a' else 'a'
        self._paint(new, colours)
        self.home.setProperty(SLOT, new)
        self.slot = new
        self.flipped = time.time()


class Fader(object):
    """Eases the stored palette from what is shown now to a new target (sine in-out, as the backdrop's
    crossfade, so cards and text change at the same pace as the page behind them)."""

    def __init__(self, home):
        self.home = home
        self.shown = {}     # property -> [a, r, g, b] currently written
        self.start = {}
        self.target = {}
        self.began = 0.0

    @property
    def busy(self):
        return bool(self.target) and time.time() - self.began < FADE

    def _write(self, key, value):
        self.home.setProperty(key, value)
        if key in RGB_KEYS:
            self.home.setProperty(key + '.rgb', value[2:])

    def go(self, palette_map, instant=False):
        if not self.shown or instant:  # nothing shown yet: no fade from the plain palette's absence
            for key, value in palette_map.items():
                argb = _argb(value)
                if self.shown.get(key) != argb:  # unchanged tokens: no write, no GUI update
                    self.shown[key] = argb
                    self._write(key, value)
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
        eased = 0.5 - 0.5 * math.cos(math.pi * t)
        for key, end in self.target.items():
            begin = self.start.get(key, end)
            value = _mix(begin, end, eased)
            argb = _argb(value)
            if self.shown.get(key) != argb:  # unchanged channels: no write, no GUI update
                self.shown[key] = argb
                self._write(key, value)
        if t >= 1.0:
            self.target = {}


def clear(home):
    for name in TOKENS:
        home.clearProperty('%s%s' % (PREFIX, name))
    for key in RGB_KEYS:
        home.clearProperty(key + '.rgb')
    for slot in ('a', 'b'):
        for name in BACKDROP:
            home.clearProperty('%s%s.%s' % (PREFIX, slot, name))
    home.clearProperty(SLOT)


def playing_file(player):
    """The playing video's path, or '' (Player calls need no GUI lock, unlike info labels)."""
    try:
        return player.getPlayingFile() if player.isPlayingVideo() else ''
    except RuntimeError:  # stopped between the two calls
        return ''


class Events(xbmc.Monitor):
    """Notes Kodi's reports that end the sleep during playback (see PARK_TICK), and hands the windows'
    task requests (NotifyAll(moonrise.run,...)) to moonrise_service.Tasks at once."""

    def __init__(self, tasks=None):
        super(Events, self).__init__()
        self.woken = False
        self.tasks = tasks

    def onNotification(self, sender, method, data):
        if sender == RUN_SENDER and self.tasks:
            self.tasks.poll()
        elif sender == NOTIFY_SENDER or method in WAKE_METHODS:
            self.woken = True


def next_mood_switch(now):
    """Seconds until the next automatic mood change (06:00, 12:00 or 21:00 local time)."""
    t = time.localtime(now)
    today = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    times = [today + h * 3600 for h in MOOD_SWITCH] + [today + 86400 + MOOD_SWITCH[0] * 3600]
    return min(x for x in times if x > now) - now + 1.0


def save_last(rgb, fan):
    """The colours shown, kept for the next start (Skin.String(moonrise.art.last / last2))."""
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LAST, rgb))
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LAST_FAN, fan) if fan else 'Skin.Reset(%s)' % LAST_FAN)


def tmdb_colours(on):
    """TMDb Helper's colour service only where this script cannot compute the colour itself (no PIL):
    otherwise it would decode every focused picture a second time."""
    if xbmc.getCondVisibility('Skin.HasSetting(%s)' % TMDB_ENABLE) != on:
        xbmc.executebuiltin('Skin.%s(%s)' % ('SetBool' if on else 'Reset', TMDB_ENABLE))


def main(tasks=None):
    """tasks: moonrise_service.Tasks, whose requests this loop looks at with every tick."""
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    home.setProperty(VERSION, xbmc.getInfoLabel(SKIN_VERSION))
    home.setProperty(REV_PROP, REV)
    try:
        run(home, token, tasks)
    finally:
        # also after an error: Home.xml / MyVideoNav.xml start the loop again only while no token is set
        if home.getProperty(TOKEN) == token:
            home.clearProperty(TOKEN)
            home.clearProperty(VERSION)
            home.clearProperty(REV_PROP)


def run(home, token, tasks=None):
    monitor = Events(tasks)
    # an older run asleep during playback: wake it, so it sees the new token and ends
    xbmc.executebuiltin('NotifyAll(%s,takeover)' % NOTIFY_SENDER)
    player = xbmc.Player()
    own = have_pil()
    tmdb_colours(not own and xbmc.getCondVisibility(TMDBH))
    if not own:
        log('PIL missing: the colour comes from TMDb Helper', xbmc.LOGWARNING)
    cache = ColourCache() if own else None
    focus = Focus()
    played_file = ''      # the playing video the colour below belongs to
    played_art = ''
    art_until = 0.0       # read its artwork again until then while it is still missing
    player_rgb = None
    played_fan, player_fan, player_fan_done = '', None, False   # the playing video's fanart and its colour
    fader = Fader(home)
    backdrop = Backdrop(home)
    saved = last = clean(xbmc.getInfoLabel('Skin.String(%s)' % LAST))
    saved_fan = last_fan = clean(xbmc.getInfoLabel('Skin.String(%s)' % LAST_FAN)) if last else None
    changed = 0.0
    # the focused cover (artwork path, or TMDb Helper's colour without PIL), since when it stands, and
    # its colour once taken (done: nothing more is read or computed for it until the focus moves on)
    seen, seen_since, seen_rgb, seen_done = None, time.time(), None, False
    # the same for the focused item's fanart (second colour): its path, since when, its colour, done
    fan_seen, fan_since, fan_rgb, fan_done = None, time.time(), None, True
    current_mood, current_level, fan_off, cycle_on, fixed = settings()
    new_mood, new_level = current_mood, current_level
    fan_on = own and not fan_off
    home.clearProperty(RECHECK)
    slow_due = time.time() + SLOW_EVERY
    online = OnlineFanart(home)
    last_widget = last_info = ''

    def show(rgb, fan, mood_key, instant=False):
        # the palette is computed once and shared by the backdrop and the stepped tokens
        colours = palette(mood_key, rgb, current_level, fan)
        backdrop.go(colours, instant)
        # cards, lines and text are eased in FADE / FRAME write rounds ; every round
        # makes Kodi re-evaluate the colour variables of the page, so only a handful of them.
        # The backdrop crossfades on the GPU at the same time
        fader.go(stepped(colours), instant=instant)

    def stand_down():
        # Interface colour: Fixed: the film palette's properties go (the skin shows the fixed colour's palette)
        clear(home)
        fader.shown, fader.target = {}, {}
        backdrop.slot = ''
        tmdb_colours(False)

    standing_down = fixed
    if fixed:
        stand_down()
    elif last:  # restore the last film's colour at once (after a restart)
        show(last, last_fan, current_mood, instant=True)
    else:  # nothing saved yet (fresh install): drop palette properties an earlier version left behind
        clear(home)
    while not monitor.abortRequested():
        now = time.time()
        # everything this tick reads, in one info label call (each call takes Kodi's GUI lock): Window(Home)'s
        # properties and the focused item's artwork labels of the last source
        # the focused item's labels: as Focus.art, Home's container or the info dialog's item
        item = 'Container(%s).ListItem.' % last_widget if last_widget.isdigit() and not last_info else 'ListItem.'
        if cycle_on:  # the focused item's own id in Kodi
            extra = FANART_LABELS + (item + 'UniqueID(tmdb)', item + 'DBType', item + 'TvShowDBID',
                                     item + 'Art(fanart1)', item + 'Art(tvshow.fanart1)')
        else:
            extra = ()
        # Fixed: the focused item's artwork is not read at all
        fan_labels = tuple(item + part for part in FAN_ITEM) + FAN_HOME if fan_on and not fixed else ()
        values = info_labels(*(HOME_LABELS + RUN_LABELS + extra + fan_labels
                               + (focus.labels if own and not fixed else ())))
        run_token, recheck, spec, info_open, widget, tmdb_target, tmdb_source, idle = values[:len(HOME_LABELS)]
        last_widget, last_info = widget, info_open
        if tasks:  # a window's request made while this instance was still starting, or a lost notification
            tasks.poll(values[len(HOME_LABELS):TICK_BASE])
        fan_values = values[TICK_BASE + len(extra):TICK_BASE + len(extra) + len(fan_labels)]
        focus_values = values[TICK_BASE + len(extra) + len(fan_labels):]
        if run_token != token:
            break
        monitor.woken = False  # reports from here on end a sleep below
        # settings and the mood: rarely
        if now >= slow_due or recheck:
            slow_due = now + SLOW_EVERY
            if recheck:
                home.clearProperty(RECHECK)
            new_mood, new_level, fan_off, cycle, fixed = settings()
            fan_on = own and not fan_off
            if cycle != cycle_on:
                cycle_on = cycle
                if not cycle_on:
                    online.clear()
        # only with the labels read this tick: the settings above may have switched the cycle on after they were read
        if cycle_on and extra:
            fanart = values[TICK_BASE:TICK_BASE + len(extra)]
            online.update(fanart[:-5], fanart[-5], fanart[-4], fanart[-3], bool(fanart[-2] or fanart[-1]), now)
        # Interface colour: Fixed: nothing is read or computed for the colour (the windows' tasks and the fanart
        # cycle go on); settings are still looked at every SLOW_EVERY seconds
        if fixed:
            if not standing_down:
                standing_down = True
                stand_down()
            current_mood, current_level = new_mood, new_level
            if monitor.waitForAbort(REST_TICK):
                break
            continue
        if standing_down:  # back to the film colour: the last film's colour at once
            standing_down = False
            tmdb_colours(not own and xbmc.getCondVisibility(TMDBH))
            current_mood, current_level = new_mood, new_level
            seen, seen_done = None, False
            fan_seen, fan_done = None, True
            if last:
                show(last, last_fan, current_mood, instant=True)
            # this tick read no artwork labels (they are read again from the next one)
            if monitor.waitForAbort(TICK):
                break
            continue
        rgb = fan = None
        fan_pending = False
        current_file = playing_file(player) if own else ''
        if current_file:
            # the playing video's colour: its artwork is read once per video, not on every tick
            if current_file != played_file:
                played_file, played_art, player_rgb = current_file, '', None
                played_fan, player_fan, player_fan_done = '', None, False
                art_until = now + PLAYER_ART_WAIT
            if not played_art and now < art_until:
                played_art = player_art()
                if played_art:
                    player_rgb = cache.colour(played_art)
                    played_fan = first_label(*PLAYER_FAN)
            rgb = player_rgb
            if rgb and fan_on and played_fan:
                if not player_fan_done:  # once per video (also when the setting is switched on during it)
                    player_fan, player_fan_done = cache.colour(played_fan), True
                fan = player_fan
        else:
            played_file, played_art, player_rgb = '', '', None
            played_fan, player_fan, player_fan_done = '', None, False
        if not rgb:
            # the focused cover: an empty one (menus, settings, TMDb Helper cleared) keeps the last colour
            value = (focus.art(spec, info_open, widget, focus_values) if own
                     else (tmdb_target or tmdb_source))
            if value != seen:
                seen, seen_since, seen_rgb, seen_done = value, now, None, not value
            if not seen_done:
                if own:
                    known = cache.get(seen)
                    if now - seen_since >= (SETTLE if known else DECODE_SETTLE):
                        seen_rgb, seen_done = known or cache.colour(seen), True
                elif now - seen_since >= SETTLE:
                    seen_rgb, seen_done = clean(seen), True
            rgb = seen_rgb
            # the fanart the page shows for it: a new picture of the cycle brings a new second colour
            # (as the cycle: when the setting was switched on this tick, its labels are read from the next one)
            path = fanart_of(fan_values, online, cycle_on) if fan_on and fan_values else fan_seen if fan_on else ''
            if path != fan_seen:
                fan_seen, fan_since, fan_rgb, fan_done = path, now, None, not path
            if not fan_done:
                known = cache.get(fan_seen)
                if now - fan_since >= (SETTLE if known else DECODE_SETTLE):
                    fan_rgb, fan_done = known or cache.colour(fan_seen), True
            fan = fan_rgb
            # a new item: its two colours together, in one crossfade
            fan_pending = not fan_done
        # a running crossfade is let finish first
        if rgb and (rgb, fan) != (last, last_fan) and not backdrop.busy and not fan_pending:
            last, last_fan = rgb, fan
            changed = now
            current_mood = new_mood
            current_level = new_level
            show(last, last_fan, current_mood)
        elif not rgb or (rgb, fan) == (last, last_fan):
            if last and new_mood != current_mood:
                current_mood = new_mood
                current_level = new_level
                show(last, last_fan, current_mood, instant=True)
            elif last and new_level != current_level and not backdrop.busy:
                current_level = new_level
                show(last, last_fan, current_mood)  # eased, as a new film's colour
        if last and (last, last_fan) != (saved, saved_fan) and now - changed > SAVE_AFTER:
            saved, saved_fan = last, last_fan
            save_last(last, last_fan)
        if cache and cache.dirty and now - cache.touched > CACHE_SAVE_AFTER:
            cache.save()
        fader.step()
        # playing, its colour shown and nothing left to do: sleep until playback ends (see PARK_TICK)
        if (current_file and player_rgb and (rgb, fan) == (last, last_fan) and not fader.busy
                and not backdrop.busy and new_mood == current_mood and new_level == current_level):
            if (last, last_fan) != (saved, saved_fan):
                saved, saved_fan = last, last_fan
                save_last(last, last_fan)
            if cache:
                cache.save()
            due = now + next_mood_switch(now)
            aborted = False
            while not monitor.woken and time.time() < due:
                if monitor.waitForAbort(PARK_TICK):
                    aborted = True
                    break
            if aborted:
                break
            slow_due = 0.0  # settings and mood are read again at once
            continue
        # how long to sleep: short while something moves, longer the calmer it is
        if fader.busy or (rgb and (rgb, fan) != (last, last_fan)) or (seen and not seen_done) or fan_pending:
            wait = FRAME
        elif current_file and not (played_art or now >= art_until):
            wait = TICK  # the playing video's artwork is still awaited
        elif now - max(seen_since, changed) < IDLE_AFTER or (last and last != saved):
            wait = TICK
        else:
            wait = REST_TICK if idle == '1' else IDLE_TICK
            if cycle_on:  # a new focus is seen quickly, so its own fanart barely shows before the random one
                wait = TICK if wait == IDLE_TICK else IDLE_TICK
        if monitor.waitForAbort(wait):
            break
    if cache:
        cache.save()
    if home.getProperty(TOKEN) == token:  # no newer run took over (Kodi quits): the palette goes too
        clear(home)
        online.clear()


if __name__ == '__main__':  # as before: started on its own, it is the one instance all the same
    import moonrise_service
    moonrise_service.main()

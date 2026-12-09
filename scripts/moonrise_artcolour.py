"""Tint the whole skin with the focused film's colour ("Borrowed colour"), taken from its poster.

TMDb Helper writes the main colour of the focused artwork (poster, else fanart) to
Window(Home).Property(TMDbHelper.ListItem.Colors.Main). This loop turns that one colour into
the neutral tokens of the mood shown now (ground, surfaces, lines, ink tints, panels) and stores
them as Window(Home).Property(moonrise.art.<token>); Includes_Moonrise.xml picks them up while
$EXP[MR_ArtPalette] is true. Only the active mood is written (half the property writes); when the
mood changes (22:00 / 06:00 or a pinned mood) the palette is rewritten for the new one. The accent (buttons, accent text, halo, glow) takes the film's hue
too, at the lightness and saturation of the mood's own accent.

During video playback the colour comes from the playing video's own poster (else fanart) instead (TMDb Helper
sits idle in fullscreen and keeps the last focused item's colour), so the OSD matches the film
even after autoplay, a playlist or a start from outside the library. That needs PIL
(script.module.pil, which TMDb Helper depends on); without it the last focused colour stays.

The last colour stays everywhere (settings included) until another film brings a new one: when
TMDb Helper clears its colour, the palette keeps the last one. It is also saved in
Skin.String(moonrise.art.last), once it has stood for SAVE_AFTER seconds, so it comes back after
a restart.

How strongly the film's colour shows is set in Skin.String(moonrise.colour.strength) (settings, Look):
a slider from 0 to 100 % (empty = 50). The settings button also sets
Window(Home).Property(moonrise.art.recheck), so the palette follows at once instead of at the next slow check.

One instance at a time: a new start takes over and the old loop ends.
RunScript(special://skin/scripts/moonrise_artcolour.py)
"""
import colorsys
import io
import math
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
# poll while something changes: TMDb Helper itself needs ~1 s per colour, a tenth of a second keeps the delay short
# (a new colour still shows on the second look, as SETTLE is shorter)
TICK = 0.1
# nothing changed for IDLE_AFTER seconds: look only every IDLE_TICK seconds (back to TICK on the next change)
IDLE_AFTER = 3.0
IDLE_TICK = 0.25
# nobody has touched the remote for REST_IDLE seconds (moonrise_home.py then pauses TMDb Helper too): REST_TICK
REST = 'System.IdleTime(15)'
REST_TICK = 0.5
# a video full screen with nothing of the skin on top: nothing shows the palette, sleep longer
BARE_TICK = 2.0
# settings and the mood change rarely: checked only every SLOW_EVERY seconds
SLOW_EVERY = 5.0
# the playing video's artwork may not be there at once: read again for this long after it started
PLAYER_ART_WAIT = 10.0
LAST = 'moonrise.art.last'
SAVE_AFTER = 3.0
# The page background (ground colour and glows) is not stepped by this loop: MR_Background has two
# backdrops, a and b. The new colours go to the hidden one and moonrise.art.slot flips, so Kodi
# crossfades them on the GPU in CROSSFADE seconds (Anim_ArtCrossfade), smooth also on slow boxes
SLOT = PREFIX + 'slot'
BACKDROP = ('ground', 'glowa', 'main')
CROSSFADE = 0.3
# the other tokens (cards, lines, text, accent) are written by this loop (eased in FADE seconds, FRAME seconds
# per step. Every step rewrites ~20 properties, each one a trip through Kodi's GUI lock, so few steps:
# FADE / FRAME = 4 rounds, in step with the backdrop's crossfade)
FADE = 0.3
FRAME = 0.075
# tokens only the backdrop uses: not stepped at all
BACKDROP_ONLY = ('glowa', 'main')
# a focused film's colour must stand this long before the palette follows it: scrolling through a
# row recolours once, when it stops, instead of once per film passed
SETTLE = 0.08
# same as $EXP[MR_IsNight] (Includes_Moonrise.xml)
NIGHT = ('String.IsEqual(Skin.String(moonrise.mood),night) | [[String.IsEmpty(Skin.String(moonrise.mood))'
         ' | [!String.IsEqual(Skin.String(moonrise.mood),evening) + !String.IsEqual(Skin.String(moonrise.mood),night)]]'
         ' + System.Time(22:00,06:00)]')
# full screen video without the OSD, the info or another dialog of the skin on top
BARE_FULLSCREEN = ('Window.IsActive(fullscreenvideo) + !Window.IsVisible(videoosd) + !Window.IsVisible(fullscreeninfo)'
                   ' + !Window.IsVisible(1171) + !Window.IsVisible(seekbar) + !System.HasActiveModalDialog')
# poster first, as TMDbHelper.Colors.SourceImage (Home.xml, MyVideoNav.xml)
PLAYER_ART = ('Player.Art(poster)', 'Player.Art(tvshow.poster)', 'Player.Art(fanart)',
              'Player.Art(tvshow.fanart)', 'Player.Art(thumb)')

# neutral tokens per mood (same values as colors/defaults.xml); the accent tokens are left alone
BASE = {
    'e': {
        'ground': 'ff2a2220', 'surface': 'ff423530', 'raised': 'ff524139',
        'ink': 'fff6e9df', 'body': 'ffe2d3c7', 'ink2': 'ffc5b6ac', 'ink3': 'ffa49183',
        'disabled': 'ff8a7469', 'line': 'ff5c4940', 'line2': 'ff715b4f',
        'scrimtrack': 'cc2a2220', 'dimdialog': 'cc1c1615', 'shadow': '73120a08',
        'rain': '1ef6e9df', 'chiptext': 'fff6e9df', 'panel': 'f0423530',
    },
    'n': {
        'ground': 'ff0e1424', 'surface': 'ff1d2843', 'raised': 'ff27355a',
        'ink': 'ffb9c3d6', 'body': 'ffa7b2c7', 'ink2': 'ff9ca6ba', 'ink3': 'ff78849e',
        'disabled': 'ff596991', 'line': 'ff2e3d6d', 'line2': 'ff3f4f81',
        'scrimtrack': 'cc0e1424', 'dimdialog': 'cc070a14', 'shadow': '8c02040a',
        'rain': '14b9c3d6', 'chiptext': 'ffb9c3d6', 'panel': 'f01d2843',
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
# colour strength (Skin.String(moonrise.colour.strength), 0-100 %): factor on the saturation of the
# borrowed palette (neutrals, text tints, the page glow) and, milder, of the accent so buttons and the
# focus stay recognisable
STRENGTH = 'moonrise.colour.strength'
RECHECK = 'moonrise.art.recheck'
# values of the earlier three-step setting
LEGACY = {'subtle': 35, 'normal': 65, 'strong': 100}
ACCENT_FLOOR = 0.55
# slider position when nothing is set
DEFAULT_STRENGTH = 0.5
# saturation factor at 0 % on the slider (below half the colour the palette turns a flat grey)
SLIDER_FLOOR = 0.5


def strength():
    """The slider's value as 0.0-1.0 (0.5 when unset or unreadable)."""
    value = xbmc.getInfoLabel('Skin.String(%s)' % STRENGTH).strip().lower()
    value = LEGACY.get(value, value)
    if value == '':
        return DEFAULT_STRENGTH
    try:
        return max(0.0, min(1.0, int(value) / 100.0))
    except (TypeError, ValueError):
        return DEFAULT_STRENGTH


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


def palette(mood, rgb, level=1.0):
    """Rotate the mood's neutrals so its ground takes the film's hue; lightness stays. level
    (0.0-1.0, the colour strength slider) scales how much of the film's colour shows."""
    # the slider covers the useful half: 0 % = half the film's colour, 100 % = all of it
    k = SLIDER_FLOOR + (1.0 - SLIDER_FLOOR) * max(0.0, min(1.0, level))
    k_accent = ACCENT_FLOOR + (1.0 - ACCENT_FLOOR) * k
    base = BASE[mood]
    hue = warp(_hls(rgb)[0])
    shift = hue - _hls(base['ground'][2:])[0]
    out = {}
    for name, argb in base.items():
        h, l, s = _hls(argb[2:])
        out[name] = argb[:2] + _hex(h + shift, l, min(1.0, s * (SAT[mood] if l < 0.5 else 1.0) * k))
    out['paneltint'] = out['surface']
    _h, al, as_ = _hls(ACCENT[mood])
    accent = _hex(hue, al - RED_DARKEN[mood] * redness(hue), as_ * ACCENT_SAT * k_accent)
    out['accent'] = 'ff' + accent
    out['accenttext'] = 'ff' + accent
    out['halo'] = ACCENT_ALPHA[mood]['halo'] + accent
    out['glowa'] = ACCENT_ALPHA[mood]['glowa'] + accent
    out['onaccent'] = 'ff' + (out['ground'][2:] if _luminance(accent) > 0.18 else out['ink'][2:])
    # the film's colour itself, for the glows behind the page (less saturated below full strength)
    if k < 1.0:
        mh, ml, ms = _hls(rgb)
        out['main'] = 'ff' + _hex(mh, ml, ms * k)
    else:
        out['main'] = 'ff' + rgb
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


def full_palette(rgb, mood_key, level=1.0):
    """{property name: argb} for the given mood, without the backdrop-only tokens."""
    return dict(('%s%s' % (PREFIX, name), value) for name, value in palette(mood_key, rgb, level).items()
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

    def go(self, rgb, mood_key, level, instant=False):
        colours = palette(mood_key, rgb, level)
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

    def go(self, palette_map, instant=False):
        if not self.shown or instant:  # nothing shown yet: no fade from the plain palette's absence
            for key, value in palette_map.items():
                argb = _argb(value)
                if self.shown.get(key) != argb:  # unchanged tokens: no write, no GUI update
                    self.shown[key] = argb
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
        eased = 0.5 - 0.5 * math.cos(math.pi * t)
        for key, end in self.target.items():
            begin = self.start.get(key, end)
            value = _mix(begin, end, eased)
            argb = _argb(value)
            if self.shown.get(key) != argb:  # unchanged channels: no write, no GUI update
                self.shown[key] = argb
                self.home.setProperty(key, value)
        if t >= 1.0:
            self.target = {}


def clear(home):
    for name in TOKENS:
        home.clearProperty('%s%s' % (PREFIX, name))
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


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    player = xbmc.Player()
    played_file = ''      # the playing video the colour below belongs to
    played_art = ''
    art_until = 0.0       # read its artwork again until then while it is still missing
    player_rgb = None
    cache = {}
    fader = Fader(home)
    backdrop = Backdrop(home)
    saved = last = clean(xbmc.getInfoLabel('Skin.String(%s)' % LAST))
    changed = 0.0
    pending, pending_since = None, 0.0  # a focused colour waiting for SETTLE
    current_mood = new_mood = mood()
    current_level = new_level = strength()
    home.clearProperty(RECHECK)
    slow_due = time.time() + SLOW_EVERY
    seen, seen_since = None, time.time()  # last value read from TMDb Helper, and since when it stands

    def show(rgb, mood_key, instant=False):
        backdrop.go(rgb, mood_key, current_level, instant)
        # cards, lines and text are eased in FADE / FRAME write rounds ; every round
        # makes Kodi re-evaluate the colour variables of the page, so only a handful of them.
        # The backdrop crossfades on the GPU at the same time
        fader.go(full_palette(rgb, mood_key, current_level), instant=instant)

    if last:  # restore the last film's colour at once (after a restart)
        show(last, current_mood, instant=True)
    else:  # nothing saved yet (fresh install): drop palette properties an earlier version left behind
        clear(home)
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            return
        now = time.time()
        # settings and the mood: rarely
        if now >= slow_due or home.getProperty(RECHECK):
            slow_due = now + SLOW_EVERY
            home.clearProperty(RECHECK)
            new_mood = mood()
            new_level = strength()
        rgb = None
        from_player = False
        current_file = playing_file(player)
        if current_file:
            # the playing video's colour: its artwork is read once per video, not on every tick
            if current_file != played_file:
                played_file, played_art, player_rgb = current_file, '', None
                art_until = now + PLAYER_ART_WAIT
            if not played_art and now < art_until:
                played_art = player_art()
                if played_art:
                    if played_art not in cache:
                        cache[played_art] = image_colour(played_art)
                    player_rgb = cache[played_art]
            rgb = player_rgb
            from_player = bool(rgb)
        else:
            played_file, played_art, player_rgb = '', '', None
        if not rgb:
            # no colour from TMDb Helper (cleared, other window, fresh start): keep the last one
            value = home.getProperty(TARGET) or home.getProperty(SOURCE)
            if value != seen:
                seen, seen_since = value, now
            rgb = clean(value) or last
        if rgb and rgb != last:
            if rgb != pending:  # a new colour: wait until it has stood SETTLE seconds
                pending, pending_since = rgb, now
            # the player's colour needs no wait; a running crossfade is let finish first
            if (from_player or now - pending_since >= SETTLE) and not backdrop.busy:
                last, pending = rgb, None
                changed = now
                current_mood = new_mood
                current_level = new_level
                show(rgb, current_mood)
        else:
            pending = None
            if last and new_mood != current_mood:
                current_mood = new_mood
                current_level = new_level
                show(last, current_mood, instant=True)
            elif last and new_level != current_level and not backdrop.busy:
                current_level = new_level
                show(last, current_mood)  # eased, as a new film's colour
        if last and last != saved and now - changed > SAVE_AFTER:
            saved = last
            xbmc.executebuiltin('Skin.SetString(%s,%s)' % (LAST, last))
        fader.step()
        # how long to sleep: short while something moves, longer the calmer it is
        if fader.busy or pending:
            wait = FRAME
        elif current_file and not (played_art or now >= art_until):
            wait = TICK  # the playing video's artwork is still awaited
        elif current_file and xbmc.getCondVisibility(BARE_FULLSCREEN):
            wait = BARE_TICK
        elif now - max(seen_since, changed) < IDLE_AFTER or (last and last != saved):
            wait = TICK
        else:
            wait = REST_TICK if xbmc.getCondVisibility(REST) else IDLE_TICK
        if monitor.waitForAbort(wait):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
        clear(home)


if __name__ == '__main__':
    main()

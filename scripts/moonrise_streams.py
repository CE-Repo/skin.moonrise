"""Subtitle and audio streams of the playing video for the OSD's pop-ups (Includes_OSD_Moonrise.xml).

Tasks of Moonrise's one Python instance (moonrise_service.py), so opening the OSD or choosing a stream
starts no Python interpreter of its own:

    watch()           task "streams"     -- VideoOSD.xml <onload> (MR_PyRun)
    pick('audio:<i>') task "streampick"  -- play audio stream i (MR_PyRunClick)
    pick('sub:<i>')   task "streampick"  -- show subtitle i

Run on its own it works as before: RunScript(special://skin/scripts/moonrise_streams.py[,audio:<i>|sub:<i>]).

watch runs while the video OSD is open: a second after it opened (the cast's moment,
moonrise.osd.cast) and whenever the streams may have changed it stores them in Window(Home) properties

  moonrise.osd.<audio|sub>.<n>.index / language / name / codec / channels / iscurrent   n = 1..MAX
  moonrise.osd.<audio|sub>.count

The pop-ups hold MAX fixed items each that show those properties and hide when index is empty.
"""
import json
import sys

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper module (Kodi does not always add it to sys.path)
SCRIPTS_DIR = xbmcvfs.translatePath('special://skin/scripts/')
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from moonrise_common import info_labels  # noqa: E402

MAX = {'audio': 20, 'sub': 30}  # fixed items per pop-up (Includes_OSD_Moonrise.xml, MROSD_StreamSlots)
KEYS = {'audio': ('audiostreams', 'currentaudiostream'), 'sub': ('subtitles', 'currentsubtitle')}
FIELDS = ('index', 'language', 'name', 'codec', 'channels', 'iscurrent')
LOCK = 'moonrise.osd.streams.running'
FILE = 'moonrise.osd.streams.file'  # the video the stored streams belong to
POLL = 0.5
# what changes when the streams or the current one change (as the plugin paths' reload did)
SIGNATURE = ('$INFO[Player.Filenameandpath]$INFO[Window(home).Property(moonrise.streams)]'
             '$INFO[VideoPlayer.AudioLanguage]$INFO[VideoPlayer.AudioCodec]$INFO[VideoPlayer.AudioChannels]'
             '$INFO[VideoPlayer.SubtitlesLanguage]$INFO[VideoPlayer.SubtitlesEnabled,on,]')
# what a tick reads, in one info label call (each call takes Kodi's GUI lock): the OSD still open
# ($VAR[MRPy_OsdOpen], Includes_Moonrise.xml), the cast's moment, the signature
TICK_LABELS = ('$VAR[MRPy_OsdOpen]', 'Window(Home).Property(moonrise.osd.cast)', SIGNATURE)


def rpc(method, params):
    query = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(query))).get('result')
    except Exception:
        return None


def player_id():
    for player in rpc('Player.GetActivePlayers', {}) or []:
        if player.get('type') == 'video':
            return player.get('playerid')
    return None


def store(home, kind, streams, current):
    old = home.getProperty('moonrise.osd.%s.count' % kind)
    old = int(old) if old.isdigit() else MAX[kind]
    streams = streams[:MAX[kind]]
    for n, stream in enumerate(streams, 1):
        values = {
            'index': str(stream.get('index', '')),
            'language': stream.get('language') or 'UND',
            'name': stream.get('name') or '',
            'codec': stream.get('codec') or '',
            'channels': str(stream.get('channels') or ''),
            'iscurrent': 'true' if current is not None and stream.get('index') == current else '',
        }
        for f in FIELDS:
            home.setProperty('moonrise.osd.%s.%d.%s' % (kind, n, f), values[f])
    for n in range(len(streams) + 1, old + 1):
        for f in FIELDS:
            home.clearProperty('moonrise.osd.%s.%d.%s' % (kind, n, f))
    home.setProperty('moonrise.osd.%s.count' % kind, str(len(streams)))


def load(home):
    pid = player_id()
    props = []
    for kind in ('audio', 'sub'):
        props += KEYS[kind]
    result = rpc('Player.GetProperties', {'playerid': pid, 'properties': props}) if pid is not None else None
    result = result or {}
    for kind in ('audio', 'sub'):
        streams_key, current_key = KEYS[kind]
        current = (result.get(current_key) or {}).get('index')
        store(home, kind, result.get(streams_key) or [], current)


def watch():
    home = xbmcgui.Window(10000)
    if home.getProperty(LOCK):
        return
    home.setProperty(LOCK, '1')
    try:
        monitor = xbmc.Monitor()
        seen = None
        # another video than last time: no streams of the old one during the first second
        playing = xbmc.getInfoLabel('Player.Filenameandpath')
        if home.getProperty(FILE) != playing:
            home.setProperty(FILE, playing)
            for kind in MAX:
                store(home, kind, [], None)
        while not monitor.abortRequested():
            osd_open, cast, signature = info_labels(*TICK_LABELS)
            if osd_open != '1':
                break
            if cast and signature != seen:
                seen = signature
                load(home)
            if monitor.waitForAbort(POLL):
                break
    finally:
        home.clearProperty(LOCK)


def choose(kind, index):
    pid = player_id()
    if pid is None:
        return
    if kind == 'audio':
        rpc('Player.SetAudioStream', {'playerid': pid, 'stream': index})
    else:
        rpc('Player.SetSubtitle', {'playerid': pid, 'subtitle': index, 'enable': True})
    load(xbmcgui.Window(10000))


def pick(value):
    """A stream chosen in a pop-up: value is audio:<i> or sub:<i>."""
    kind, _, index = value.partition(':')
    if kind in MAX and index.isdigit():
        choose(kind, int(index))


def main(args):
    if args:
        pick(args[0])
    else:
        watch()


if __name__ == '__main__':
    main(sys.argv[1:])

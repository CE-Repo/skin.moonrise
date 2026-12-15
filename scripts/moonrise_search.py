"""The search window's query, URL-encoded for the result paths (Window(Home).Property(Moonrise.Search.Encoded)).

main() is the task "search" of Moonrise's one Python instance (moonrise_service.py), asked for by
Custom_1150_Search.xml (MR_PyRun), so opening the search starts no Python interpreter of its own. Run on its
own it works as before: RunScript(special://skin/scripts/moonrise_search.py).

Runs while the search window is open: watches the edit field 9001 and stores its text, escaped as
$ESCINFO does (backslash and double quote get a backslash, the text sits inside the JSON of the
library's xsp rules) and encoded with quote_plus. A new text waits SETTLE seconds, so typing a word
starts one search, not one per letter. The window's <onunload> clears the property.
"""
import sys
from urllib.parse import quote_plus

import xbmc
import xbmcgui
import xbmcvfs

# the skin's scripts folder, for the helper module (Kodi does not always add it to sys.path)
SCRIPTS_DIR = xbmcvfs.translatePath('special://skin/scripts/')
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from moonrise_common import info_labels  # noqa: E402

FIELD = 'Control.GetLabel(9001).index(1)'
# what a tick reads, in one info label call (each call takes Kodi's GUI lock): the search window still open
# ($VAR[MRPy_SearchOpen], Window.IsActive(1150), Includes_Moonrise.xml) and the field's text
TICK_LABELS = ('$VAR[MRPy_SearchOpen]', FIELD)
PROP = 'Moonrise.Search.Encoded'
LOCK = 'moonrise.search.running'
POLL = 0.1
SETTLE = 0.4


def encode(text):
    return quote_plus(text.replace('\\', '\\\\').replace('"', '\\"')) if text else ''


def main():
    home = xbmcgui.Window(10000)
    if home.getProperty(LOCK):
        return
    home.setProperty(LOCK, '1')
    try:
        monitor = xbmc.Monitor()
        stored = None
        seen, since = None, 0.0
        while not monitor.abortRequested():
            is_open, text = info_labels(*TICK_LABELS)
            if is_open != '1':
                break
            if text != seen:
                seen, since = text, 0.0
            elif text != stored:
                since += POLL
                # an emptied field clears at once, a new text once it stopped changing
                if not text or since >= SETTLE:
                    stored = text
                    if text:
                        home.setProperty(PROP, encode(text))
                    else:
                        home.clearProperty(PROP)
            if monitor.waitForAbort(POLL):
                break
    finally:
        home.clearProperty(LOCK)


if __name__ == '__main__':
    main()

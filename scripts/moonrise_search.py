"""The search window's query, URL-encoded for the result paths (Window(Home).Property(Moonrise.Search.Encoded)).

RunScript(special://skin/scripts/moonrise_search.py)  -- Custom_1150_Search.xml <onload>

Runs while the search window is open: watches the edit field 9001 and stores its text, escaped as
$ESCINFO does (backslash and double quote get a backslash, the text sits inside the JSON of the
library's xsp rules) and encoded with quote_plus. A new text waits SETTLE seconds, so typing a word
starts one search, not one per letter. The window's <onunload> clears the property.
"""
from urllib.parse import quote_plus

import xbmc
import xbmcgui

WINDOW = 1150
FIELD = 'Control.GetLabel(9001).index(1)'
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
        while not monitor.abortRequested() and xbmc.getCondVisibility('Window.IsActive(%d)' % WINDOW):
            text = xbmc.getInfoLabel(FIELD)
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

# -*- coding: utf-8 -*-
"""Moonrise: the home hero's awards, whatever has focus.

RunScript(special://skin/scripts/moonrise_heroawards.py)   (Home.xml onload, while the hero shows ratings)
RunScript(special://skin/scripts/moonrise_heroawards.py,player,<tmdb id>)
                                                          (VideoOSD / DialogFullScreenInfo onload, a film playing)

TMDb Helper only writes award counts for the item its service follows (the focused one), and its details lists
carry ratings but no awards. So while Home is open this reads the hero's film (Container(9101)) from TMDb
Helper's own awards database (resources/databases/awards.db, read-only) whenever the pick changes, counting
like TMDb Helper does (one per category entry, nominations without the wins), and writes
Window(Home).Property(moonrise.heroaw.<academy|goldenglobe|bafta|emmy>_awards_<won|nominated>) plus
moonrise.heroaw.tmdb_id (the film they belong to). The loop ends when Home closes or a newer run took over.
Player mode writes the same properties once for the playing film (the OSD's ratings row compares tmdb_id with
VideoPlayer.UniqueID(tmdb)) and ends a running hero loop; Home's onload starts that again.
"""
import os
import sqlite3
import sys
import time
from contextlib import closing

import xbmc
import xbmcgui
import xbmcvfs

HOME = 10000
HERO = 9101
TOKEN = 'moonrise.heroawards.token'
PREFIX = 'moonrise.heroaw.'
TICK = 0.5
DATABASE = 'special://home/addons/plugin.video.themoviedb.helper/resources/databases/awards.db'
AWARDS = {
    'Academy Awards': 'academy',
    'Golden Globe Awards': 'goldenglobe',
    'BAFTA Awards': 'bafta',
    'Primetime Emmy Awards': 'emmy',
}
KEYS = ['%s_awards_%s' % (key, kind) for key in AWARDS.values() for kind in ('won', 'nominated')]
QUERY = '''SELECT category.award, nomination.is_winner, COUNT(*)
           FROM nomination JOIN category ON category.tvdb_id=nomination.category_id
           WHERE nomination.tmdb_type=? AND nomination.tvdb_id IN (
               SELECT tvdb_id FROM item WHERE tmdb_type=? AND tmdb_id=?)
           GROUP BY category.award, nomination.is_winner'''


def get_awards(path, tmdb_type, tmdb_id):
    counts = {}
    try:
        uri = 'file:%s?mode=ro' % path.replace('\\', '/')
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            rows = connection.execute(QUERY, (tmdb_type, tmdb_type, int(tmdb_id))).fetchall()
    except (sqlite3.Error, ValueError) as exc:
        xbmc.log('Moonrise hero awards: %s' % exc, xbmc.LOGWARNING)
        return counts
    for award, is_winner, count in rows:
        key = AWARDS.get(award)
        if key:
            counts['%s_awards_%s' % (key, 'won' if is_winner else 'nominated')] = count
    return counts


def write(home, tmdb_id, counts):
    for key in KEYS:
        if counts.get(key):
            home.setProperty(PREFIX + key, str(counts[key]))
        else:
            home.clearProperty(PREFIX + key)
    if tmdb_id:
        home.setProperty(PREFIX + 'tmdb_id', tmdb_id)
    else:
        home.clearProperty(PREFIX + 'tmdb_id')


def player(tmdb_id):
    home = xbmcgui.Window(HOME)
    home.setProperty(TOKEN, '%.6f' % time.time())
    if home.getProperty(PREFIX + 'tmdb_id') == tmdb_id:
        return
    path = xbmcvfs.translatePath(DATABASE)
    if not os.path.exists(path):
        return
    write(home, tmdb_id, get_awards(path, 'movie', tmdb_id))


def main():
    home = xbmcgui.Window(HOME)
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    path = xbmcvfs.translatePath(DATABASE)
    if not os.path.exists(path):
        xbmc.log('Moonrise hero awards: no awards database at %s' % path, xbmc.LOGINFO)
        return
    monitor = xbmc.Monitor()
    away = 0.0
    last = None
    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token:
            break
        if xbmc.getCondVisibility('Window.IsActive(home)'):
            away = 0.0
        else:
            away += TICK
            if away > 3:
                break
        tmdb_id = xbmc.getInfoLabel('Container(%d).ListItem.UniqueID(tmdb)' % HERO)
        dbtype = xbmc.getInfoLabel('Container(%d).ListItem.DBType' % HERO)
        current = (tmdb_id, dbtype)
        if current != last:
            last = current
            tmdb_type = {'movie': 'movie', 'tvshow': 'tv'}.get(dbtype)
            counts = get_awards(path, tmdb_type, tmdb_id) if tmdb_id and tmdb_type else {}
            write(home, tmdb_id, counts)
        if monitor.waitForAbort(TICK):
            break
    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'player':
        if sys.argv[2].isdigit():
            player(sys.argv[2])
    else:
        main()

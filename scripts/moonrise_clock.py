"""Moonrise clock: the bedtime arithmetic the skin cannot do in XML.

RunScript(special://skin/scripts/moonrise_clock.py)   started by Startup.xml and Home.xml (one instance)

Kodi has no arithmetic in conditions, so "how long until bedtime" and "how far past bedtime does the
film end" used to be spelled out as one condition per bedtime, hour and minute (~800 KB of XML parsed at
every skin load). This loop works it out once a minute (every 2 s during a video) and writes the numbers to Window(Home); the
skin only builds the words around them (strings stay in the language files).

Window(Home).Property(...)
  moonrise.bed.lefth      whole hours until bedtime, 1-8 (empty below 1 h / above 8 h)
  moonrise.bed.leftm      minutes on top of that (empty at 0)
  moonrise.bed.fitsmax    longest runtime that still ends before bedtime, HH:MM:SS in 15-minute steps
                          (smart playlist filter of "Fits tonight")
  moonrise.leftmins       minutes until bedtime in 15-minute steps, 0 outside 8 h ("does this item still fit")
  moonrise.bed.state      playing video: right (ends right at bedtime) / past / before / empty
  moonrise.bed.pasth      playing video: whole hours it ends past bedtime (empty at 0)
  moonrise.bed.pastm      playing video: minutes on top of that (empty at 0)
  moonrise.bedpast        playing video: minutes it ends past bedtime, 1-240
  moonrise.bedpct         playing video: position of bedtime on the seek bar in percent (1-100)
                          (exact now; the XML version worked in 5- and 3-minute steps up to 5 h)

Times run on a 12-hour dial (finish - bedtime, mod 12 h) like the conditions they replace, so a 12-hour
Player.FinishTime(hh) gives the same answer as a 24-hour one.
"""
import time

BEDTIMES = ('21:00', '21:30', '22:00', '22:30', '23:00', '23:30', '00:00', '00:30', '01:00', '01:30', '02:00')
DEFAULT_BEDTIME = '00:00'
HOME = 10000
TOKEN = 'moonrise.clock.token'
BEAT = 'moonrise.clock.beat'
# the numbers change once a minute: without a video the loop wakes at the next full minute, at the
# latest after IDLE_TICK seconds (a new bedtime from the settings shows that soon); during a video
# every PLAYING_TICK seconds (pausing moves the finish time)
IDLE_TICK = 5.0
PLAYING_TICK = 2.0
PROPS = ('moonrise.bed.lefth', 'moonrise.bed.leftm', 'moonrise.bed.fitsmax', 'moonrise.leftmins',
         'moonrise.bed.state', 'moonrise.bed.pasth', 'moonrise.bed.pastm', 'moonrise.bedpast', 'moonrise.bedpct')

DAY = 24 * 60
DIAL = 12 * 60
EVENING = (17 * 60, 5 * 60)       # the OSD speaks about bedtime from 17:00 to 05:00


def bedtime_minutes(value):
    """Skin.String(moonrise.bedtime) -> minute of the day, None for an unknown value."""
    value = (value or '').strip() or DEFAULT_BEDTIME
    if value not in BEDTIMES:
        return None
    hours, minutes = value.split(':')
    return int(hours) * 60 + int(minutes)


def _num(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def home_values(bed, now):
    """Countdown on Home and in the library. bed / now: minute of the day."""
    out = dict.fromkeys(PROPS[:4], '')
    out['moonrise.leftmins'] = '0'
    if bed is None:
        return out
    left = (bed - now) % DAY
    if 1 <= left // 60 <= 8:
        out['moonrise.bed.lefth'] = str(left // 60)
    mins = (bed - now) % 60
    if mins:
        out['moonrise.bed.leftm'] = str(mins)
    # "Fits tonight": 45 min up to 8 h, in quarters
    if 45 <= left <= 494:
        quarter = left // 15 * 15
        out['moonrise.bed.fitsmax'] = '%02d:%02d:00' % (quarter // 60, quarter % 60)
    out['moonrise.leftmins'] = str(left // 15 * 15) if left <= 494 else '0'
    return out


def player_values(bed, now, finish_hh, finish_mm, duration):
    """The playing video against bedtime. finish_hh / finish_mm: Player.FinishTime(hh) / (mm)."""
    out = dict.fromkeys(PROPS[4:], '')
    hours, minutes = _num(finish_hh), _num(finish_mm)
    if bed is None or hours is None or minutes is None:
        return out
    if not (now >= EVENING[0] or now < EVENING[1]):
        return out
    delta = ((hours % 12) * 60 + minutes - bed % DIAL) % DIAL
    if delta == 0:
        out['moonrise.bed.state'] = 'right'
    elif delta < 240:
        out['moonrise.bed.state'] = 'past'
    elif delta >= 480:
        out['moonrise.bed.state'] = 'before'
    if 0 < delta < 240:
        out['moonrise.bed.pasth'] = str(delta // 60) if delta >= 60 else ''
        out['moonrise.bed.pastm'] = str(delta % 60) if delta % 60 else ''
    if 0 < delta <= 240:
        out['moonrise.bedpast'] = str(delta)
        out['moonrise.bedpct'] = bed_percent(delta, _num(duration))
    return out


def bed_percent(past, duration):
    """Where bedtime sits on the seek bar (percent, 1-100) of a video of `duration` minutes that ends
    `past` minutes after bedtime; empty when bedtime lies before the start or the video is very short."""
    if duration is None or duration < 15 or past > duration:
        return ''
    return str(max(1, int(round(100.0 * (duration - past) / duration))))


# ==============================================================================================
# loop
# ==============================================================================================
def main():
    import xbmc
    import xbmcgui

    home = xbmcgui.Window(HOME)
    # one instance: another one beat less than three seconds ago
    try:
        if time.time() - float(home.getProperty(BEAT) or 0) < 3 * IDLE_TICK:
            return
    except ValueError:
        pass
    token = '%.6f' % time.time()
    home.setProperty(TOKEN, token)
    monitor = xbmc.Monitor()
    player = xbmc.Player()
    shown = {}

    while not monitor.abortRequested():
        if home.getProperty(TOKEN) != token or xbmc.getSkinDir() != 'skin.moonrise':
            break
        home.setProperty(BEAT, '%.3f' % time.time())
        clock = time.localtime()
        now = clock.tm_hour * 60 + clock.tm_min
        bed = bedtime_minutes(xbmc.getInfoLabel('Skin.String(moonrise.bedtime)'))
        values = home_values(bed, now)
        playing = player.isPlayingVideo()  # no GUI lock, unlike Player.HasVideo
        if playing:
            values.update(player_values(bed, now, xbmc.getInfoLabel('Player.FinishTime(hh)'),
                                        xbmc.getInfoLabel('Player.FinishTime(mm)'),
                                        xbmc.getInfoLabel('Player.Duration(mins)')))
        else:
            values.update(dict.fromkeys(PROPS[4:], ''))
        for key, value in values.items():
            if shown.get(key) != value:
                shown[key] = value
                if value:
                    home.setProperty(key, value)
                else:
                    home.clearProperty(key)
        if playing:
            wait = PLAYING_TICK
        else:
            wait = min(IDLE_TICK, 60.2 - time.time() % 60)  # just after the next full minute
        if monitor.waitForAbort(wait):
            break

    if home.getProperty(TOKEN) == token:
        home.clearProperty(TOKEN)
        home.clearProperty(BEAT)


if __name__ == '__main__':
    main()

"""Christmas snow (Skin settings > Display: Snow at Christmas time): the days it snows.

RunScript(special://skin/scripts/moonrise_snow.py,pick)

A short menu: first day, last day, or back to the default (1 December to 6 January). Kodi's date entry picks the day;
its year is ignored, the range comes back every year. The days are stored as MMDD in Skin.String(moonrise.snow.start)
and Skin.String(moonrise.snow.end) (both days included, a range may run over New Year, see MR_SnowSeason in
Includes_Moonrise.xml), and the range as text for the settings row in Skin.String(moonrise.snow.range).
Nothing stored: the default range.
"""
import re
import sys
import time

import xbmc
import xbmcgui

START = 'moonrise.snow.start'
END = 'moonrise.snow.end'
RANGE = 'moonrise.snow.range'
DEFAULT_START = '1201'
DEFAULT_END = '0106'
# skin strings (language/*/strings.po)
S_FORMAT = 31191    # "{day} {month}": one day as shown, e.g. 1 Dec / 1. Dez.
S_FIRST = 31197     # "First day of snow"
S_LAST = 31198      # "Last day of snow"
S_DEFAULT = 31199   # "Default"
S_RANGE = 31196     # "Snow from {start} to {end}" (the menu's heading)
# Kodi's short month names: 51 = Jan ... 62 = Dec
MONTH_SHORT = 51
DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def loc(num):
    return xbmc.getLocalizedString(num)


def skin_string(name):
    return xbmc.getInfoLabel('Skin.String(%s)' % name)


def valid(mmdd):
    """'MMDD' of a real day (29 February counts), else ''."""
    if not re.fullmatch(r'\d{4}', mmdd or ''):
        return ''
    month, day = int(mmdd[:2]), int(mmdd[2:])
    return mmdd if 1 <= month <= 12 and 1 <= day <= DAYS[month - 1] else ''


def label(mmdd):
    """One day as text in the interface language, e.g. '1 Dec' / '1. Dez.'."""
    month, day = int(mmdd[:2]), int(mmdd[2:])
    return loc(S_FORMAT).replace('{day}', str(day)).replace('{month}', loc(MONTH_SHORT + month - 1))


def current():
    """(start, end) as stored, or the default range when not both are set."""
    start, end = valid(skin_string(START)), valid(skin_string(END))
    if start and end:
        return start, end
    return DEFAULT_START, DEFAULT_END


def store(start, end):
    if (start, end) == (DEFAULT_START, DEFAULT_END):
        for key in (START, END, RANGE):
            xbmc.executebuiltin('Skin.Reset(%s)' % key)
        return
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (START, start))
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (END, end))
    xbmc.executebuiltin('Skin.SetString(%s,%s – %s)' % (RANGE, label(start), label(end)))


def ask_day(heading, mmdd):
    """Kodi's date entry, preset to the given day (this year); the chosen day as MMDD, or '' when cancelled."""
    preset = '%s/%s/%04d' % (mmdd[2:], mmdd[:2], time.localtime().tm_year)
    answer = xbmcgui.Dialog().numeric(1, heading, preset)
    numbers = re.findall(r'\d+', answer or '')
    if len(numbers) < 2:
        return ''
    return valid('%02d%02d' % (int(numbers[1]), int(numbers[0])))


def pick():
    start, end = current()
    heading = loc(S_RANGE).replace('{start}', label(start)).replace('{end}', label(end))
    items = ['%s: %s' % (loc(S_FIRST), label(start)), '%s: %s' % (loc(S_LAST), label(end)),
             '%s (%s – %s)' % (loc(S_DEFAULT), label(DEFAULT_START), label(DEFAULT_END))]
    choice = xbmcgui.Dialog().select(heading, items)
    if choice == 0:
        day = ask_day(loc(S_FIRST), start)
        if day:
            store(day, end)
    elif choice == 1:
        day = ask_day(loc(S_LAST), end)
        if day:
            store(start, day)
    elif choice == 2:
        store(DEFAULT_START, DEFAULT_END)


def main(args):
    if not args or args[0] == 'pick':
        pick()


if __name__ == '__main__':
    main(sys.argv[1:])

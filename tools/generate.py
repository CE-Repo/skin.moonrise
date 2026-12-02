"""Regenerate the repetitive blocks of the skin XML.

    python3 tools/generate.py          rewrite the generated blocks in place
    python3 tools/generate.py --check  exit 1 if a generated block is out of date

Each block sits between '<!-- generated: <name> -->' and '<!-- end generated -->'
in its file. Edit the tables below, never the generated XML.
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, '1080i')

# ------------------------------------------------------------------ rating slots
# Order = the default order of the ratings row (scripts/moonrise_slots.py RATING_DEFAULT).
# off: hidden unless moonrise.rating.show.<key> is set (else shown unless moonrise.rating.hide.<key>).
# prop / pct: TMDb Helper rating property and whether it is shown with a % sign.
DIR = '$VAR[VidInfo_RatingDir]'
RATINGS = [
    dict(key='imdb', name='IMDb', has='$EXP[VidInfo_Has_imdb] | $EXP[VidInfo_Has_top250]', wide=True,
         icon=DIR + 'imdb.png', prop='imdb_rating', suffix='$VAR[VidInfo_Top250]'),
    dict(key='tmdb', name='TMDb / Kodi', has='$EXP[VidInfo_Has_tmdb] | $EXP[VidInfo_Has_kodi]',
         icon=DIR + 'tmdb.png', kodi=True, prop='tmdb_rating'),
    dict(key='metacritic', name='Metacritic', off=True, icon=DIR + 'metacritic.png', prop='metacritic_rating', pct=True),
    dict(key='rottentomatoes', name='Rotten Tomatoes', icon=DIR + '$VAR[VidInfo_Mark_rottentomatoes]',
         prop='rottentomatoes_rating', pct=True),
    dict(key='popcorn', name='Popcornmeter', icon=DIR + '$VAR[VidInfo_Mark_popcorn]', prop='rottentomatoes_usermeter', pct=True),
    dict(key='trakt', name='Trakt', icon=DIR + 'trakt.png', prop='trakt_rating'),
    dict(key='letterboxd', name='Letterboxd', off=True, icon=DIR + 'letterboxd.png', prop='letterboxd_rating'),
    dict(key='metacriticuser', name='$LOCALIZE[31885]', off=True, ink=True, icon='moonrise/ratings/metacriticuser_m.png',
         prop='metacriticuser_rating'),
    dict(key='rogerebert', name='Roger Ebert', off=True, ink=True, icon='moonrise/ratings/rogerebert_m.png',
         prop='rogerebert_rating'),
    dict(key='myanimelist', name='MyAnimeList', wide=True, icon=DIR + 'mal.png', prop='myanimelist_rating'),
    dict(key='oscar', name='Oscar', award=True, icon=DIR + 'oscars.png'),
    dict(key='globe', name='Golden Globe', off=True, award=True, ink=True, icon='moonrise/ratings/award_globe_m.png'),
    dict(key='bafta', name='BAFTA', off=True, award=True, ink=True, icon='moonrise/ratings/award_bafta_m.png'),
    dict(key='emmy', name='Emmy', off=True, award=True, ink=True, icon='moonrise/ratings/award_emmy_m.png'),
]


def rating_slots():
    out = []
    for n in range(1, len(RATINGS) + 1):
        def iz(r):
            return '$EXP[VidInfo_RIs%d_%s]' % (n, r['key'])

        for i, r in enumerate(RATINGS):
            default = ' | String.IsEmpty(Skin.String(moonrise.rating.%d))' % n if i == n - 1 else ''
            out.append('\t<expression name="VidInfo_RIs%d_%s">String.IsEqual(Skin.String(moonrise.rating.%d),%s)%s</expression>'
                       % (n, r['key'], n, r['key'], default))
        show = ' | '.join('[%s + [%s]]' % (iz(r), r.get('has', '$EXP[VidInfo_Has_%s]' % r['key'])) for r in RATINGS)
        out.append('\t<expression name="VidInfo_RShow%d">%s</expression>' % (n, show))
        wide = ' | '.join(iz(r) for r in RATINGS if r.get('wide'))
        out.append('\t<expression name="VidInfo_RWide%d">%s</expression>' % (n, wide))
        dim = ' | '.join('[%s + !$EXP[VidInfo_Won_%s]]' % (iz(r), r['key']) for r in RATINGS if r.get('award'))
        out.append('\t<expression name="VidInfo_RDim%d">%s</expression>' % (n, dim))

        out.append('\t<variable name="VidInfo_RIcon%d">' % n)
        for r in RATINGS:
            if r.get('kodi'):
                out.append('\t\t<value condition="%s + $EXP[VidInfo_Has_kodi]">%skodi.png</value>' % (iz(r), DIR))
            out.append('\t\t<value condition="%s">%s</value>' % (iz(r), r['icon']))
        out.append('\t</variable>')

        out.append('\t<variable name="VidInfo_RValue%d">' % n)
        for r in RATINGS:
            if r.get('kodi'):
                out.append('\t\t<value condition="%s + $EXP[VidInfo_Has_kodi]">$VAR[VidInfo_KodiRating]</value>' % iz(r))
            if r.get('award'):
                out.append('\t\t<value condition="%s">$VAR[VidInfo_Aw_%s]</value>' % (iz(r), r['key']))
                continue
            fmt = ',,%' if r.get('pct') else ''
            suffix = r.get('suffix', '')
            out.append('\t\t<value condition="%s + $EXP[VidInfo_RHeroList] + !String.IsEmpty(Container(9102).ListItem.Property(%s))">'
                       '$INFO[Container(9102).ListItem.Property(%s)%s]%s</value>' % (iz(r), r['prop'], r['prop'], fmt, suffix))
            out.append('\t\t<value condition="%s">$INFO[Window(Home).Property(TMDbHelper.ListItem.%s)%s]%s</value>'
                       % (iz(r), r['prop'], fmt, suffix))
        out.append('\t</variable>')

        out.append('\t<variable name="VidInfo_RTint%d">' % n)
        for r in RATINGS:
            if r.get('ink'):
                out.append('\t\t<value condition="%s">$VAR[MR_Ink]</value>' % iz(r))
        out.append('\t\t<value>$VAR[VidInfo_RatingTint]</value>')
        out.append('\t</variable>')

        out.append('\t<variable name="Dlg_RName%d">' % n)
        for r in RATINGS:
            out.append('\t\t<value condition="%s">%s</value>' % (iz(r), r['name']))
        out.append('\t</variable>')

        out.append('\t<variable name="Dlg_RState%d">' % n)
        for r in RATINGS:
            if r.get('off'):
                cond = '!Skin.HasSetting(moonrise.rating.show.%s)' % r['key']
            else:
                cond = 'Skin.HasSetting(moonrise.rating.hide.%s)' % r['key']
            out.append('\t\t<value condition="%s + %s">$LOCALIZE[31005]</value>' % (iz(r), cond))
        out.append('\t\t<value>$LOCALIZE[31004]</value>')
        out.append('\t</variable>')
    return out


# ------------------------------------------------------------------ Home grid
# Second page of Home: slot 1 = card B, slots 2-7 = custom rows 1-6. Visible slots fill a grid of two
# cards per line; Container(990<n>).NumItems = number of visible slots before slot n (its position).
SLOTS = 7
CELL_W, CELL_H = 858, 384


def slot_ids(n):
    """(normal id, wide id) of slot n"""
    return (9130, 9131) if n == 1 else (9879 + n, 9889 + n)


def counter(n, p):
    return 'Integer.IsEqual(Container(%d).NumItems,%d)' % (9900 + n, p)


def focus(m, pre=''):
    normal, wide = slot_ids(m)
    return ['\t\t<value condition="%s$EXP[Home_GOn%d] + $EXP[Home_GWide%d]">SetFocus(%d)</value>' % (pre, m, m, wide),
            '\t\t<value condition="%s$EXP[Home_GOn%d]">SetFocus(%d)</value>' % (pre, m, normal)]


def variable(name, values):
    return ['\t<variable name="%s">' % name] + values + ['\t</variable>']


def home_grid():
    out = []
    focus_ids = ' | '.join('Control.HasFocus(%d)' % slot_ids(n)[1] for n in range(2, SLOTS + 1))
    out.append('\t<expression name="Home_RowsFocus">Control.HasFocus(9130) | $EXP[CustomRowsFocus] | '
               'Control.HasFocus(9131) | %s</expression>' % focus_ids)
    out.append('\t<expression name="Home_GOn1">$EXP[Home_HasB]</expression>')
    for n in range(2, SLOTS + 1):
        out.append('\t<expression name="Home_GOn%d">$EXP[CustomRow%dOn]</expression>' % (n, n - 1))
    for n in range(1, SLOTS + 1):
        if n == 1:
            cases = ['[Integer.IsEqual(Container(9910).NumItems,1)]']
        else:
            cases = ['[%s + Integer.IsEqual(Container(9910).NumItems,%d)]' % (counter(n, p), p + 1) for p in range(0, n, 2)]
        out.append('\t<expression name="Home_GWide%d">$EXP[Home_GOn%d] + [%s]</expression>' % (n, n, ' | '.join(cases)))

    out.append('\t<include name="Home_GridCounters">')
    for list_id, slots in [(9900 + n, range(1, n)) for n in range(2, SLOTS + 1)] + [(9910, range(1, SLOTS + 1))]:
        out += ['\t\t<control type="list" id="%d">' % list_id, '\t\t\t<left>0</left>', '\t\t\t<top>0</top>',
                '\t\t\t<width>1</width>', '\t\t\t<height>1</height>', '\t\t\t<itemlayout width="1" height="1"/>',
                '\t\t\t<focusedlayout width="1" height="1"/>', '\t\t\t<content>']
        for k in slots:
            out += ['\t\t\t\t<item>', '\t\t\t\t\t<label>%d</label>' % k, '\t\t\t\t\t<onclick>noop</onclick>',
                    '\t\t\t\t\t<visible>$EXP[Home_GOn%d]</visible>' % k, '\t\t\t\t</item>']
        out += ['\t\t\t</content>', '\t\t</control>']
    out.append('\t</include>')

    for n in range(1, SLOTS + 1):
        out += ['\t<include name="Home_GridCell%d">' % n, '\t\t<left>page_margin</left>', '\t\t<top>home_rows_y</top>']
        for p in range(1, n):
            out.append('\t\t<animation effect="slide" start="0,0" end="%d,%d" time="0" condition="%s">Conditional</animation>'
                       % (CELL_W * (p % 2), CELL_H * (p // 2), counter(n, p)))
        out.append('\t</include>')

    all_slots = [line for m in range(1, SLOTS + 1) for line in focus(m)]
    out += variable('Home_DownFromA', ['\t\t<value condition="$EXP[Home_HasC]">SetFocus(9140)</value>'] + all_slots
                    + ['\t\t<value>noop</value>'])
    out += variable('Home_DownFromC', all_slots + ['\t\t<value>noop</value>'])

    first_page = ['\t\t<value condition="$EXP[Home_HasC]">SetFocus(9140)</value>',
                  '\t\t<value condition="$EXP[Home_HasA]">SetFocus(9120)</value>', '\t\t<value>SetFocus(9110)</value>']
    for n in range(1, SLOTS + 1):
        before = range(n - 1, 0, -1)
        after = range(n + 1, SLOTS + 1)
        out += variable('Home_GUp%d' % n, [line for m in before for line in focus(m)] + first_page)
        out += variable('Home_GDown%d' % n, [line for m in after for line in focus(m)] + ['\t\t<value>noop</value>'])
        left = [line for p in range(1, n, 2) for m in before for line in focus(m, counter(n, p) + ' + ')]
        out += variable('Home_GLeft%d' % n, left + ['\t\t<value>noop</value>'])
        if n == 1:
            right = [line for m in after for line in focus(m)]
        else:
            right = [line for p in range(0, n, 2) for m in after for line in focus(m, counter(n, p) + ' + ')]
        out += variable('Home_GRight%d' % n, right + ['\t\t<value>noop</value>'])
        nxt = ' | '.join('$EXP[Home_GOn%d]' % m for m in after) or 'false'
        out.append('\t<expression name="Home_GHasNext%d">%s</expression>' % (n, nxt))

    out.append('\t<include name="Home_CustomRows">')
    for n in range(2, SLOTS + 1):
        row = n - 1
        normal, wide = slot_ids(n)
        out += ['\t\t<control type="group">', '\t\t\t<include>Home_GridCell%d</include>' % n,
                '\t\t\t<include content="Home_CustomRow">', '\t\t\t\t<param name="n" value="%d"/>' % row,
                '\t\t\t\t<param name="id" value="%d"/>' % normal, '\t\t\t\t<param name="g" value="%d"/>' % n,
                '\t\t\t\t<param name="deco" value="$EXP[CustomRow%dOn] + !$EXP[Home_GWide%d]"/>' % (row, n),
                '\t\t\t\t<param name="listfade" value="$EXP[Home_GWide%d]"/>' % n, '\t\t\t</include>',
                '\t\t\t<include content="Home_CustomRow">', '\t\t\t\t<param name="n" value="%d"/>' % row,
                '\t\t\t\t<param name="id" value="%d"/>' % wide, '\t\t\t\t<param name="g" value="%d"/>' % n,
                '\t\t\t\t<param name="deco" value="$EXP[Home_GWide%d]"/>' % n,
                '\t\t\t\t<param name="w" value="page_width"/>', '\t\t\t\t<param name="listw" value="1652"/>',
                '\t\t\t\t<param name="chevx" value="1628"/>', '\t\t\t\t<param name="countx" value="1334"/>',
                '\t\t\t\t<param name="listvis" value="$EXP[Home_GWide%d]"/>' % n, '\t\t\t</include>', '\t\t</control>']
    out.append('\t</include>')

    # the page scrolls with the focus: line 2 by 144 px, every further line by one more line height
    anim = '\t\t<animation effect="slide" start="0,0" end="0,%d" time="%s" condition="%s">Conditional</animation>'
    out.append('\t<include name="Home_CustomRowsPageAnim">')
    out.append(anim % (-1080, '280" tween="cubic" easing="out', '$EXP[Home_RowsFocus] + !$EXP[ReduceMotion]'))
    out.append(anim % (-1080, '0', '$EXP[Home_RowsFocus] + $EXP[ReduceMotion]'))
    for n in range(2, SLOTS + 1):
        normal, wide = slot_ids(n)
        for p in range(4, n):
            shift = -144 - CELL_H * (p // 2 - 2)
            cond = '[Control.HasFocus(%d) | Control.HasFocus(%d)] + %s' % (normal, wide, counter(n, p))
            out.append(anim % (shift, '240" tween="cubic" easing="out', cond + ' + !$EXP[ReduceMotion]'))
            out.append(anim % (shift, '0', cond + ' + $EXP[ReduceMotion]'))
    out.append('\t</include>')
    return out


# ------------------------------------------------------------------ custom rows
# Custom row n (1-6) lives in Home list 988<n> and Skin.String(CustomRow.<n>.*).
ROWS = 6
NONE = 'special://skin/shortcuts/customrows-none.xsp'
SKIN = 'Skin.String(CustomRow.%d.%s)'


def custom_rows():
    rows = range(1, ROWS + 1)
    out = ['\t<expression name="CustomRow%dOn">Integer.IsGreater(Container(%d).NumItems,0)</expression>' % (n, 9880 + n)
           for n in rows]
    out.append('\t<expression name="CustomRowsFocus">%s</expression>'
               % ' | '.join('Control.HasFocus(%d)' % (9880 + n) for n in rows))
    # a plugin row whose add-on has not been checked yet this session (Home.xml onload runs moonrise_slots.py probe)
    for n in rows:
        out.append('\t<expression name="CustomRow%d_ProbeStale">String.StartsWith(%s,plugin://) + !String.IsEmpty(%s) + '
                   '!String.IsEqual(Window(Home).Property(moonrise.customrow.%d.probed),$INFO[%s])</expression>'
                   % (n, SKIN % (n, 'Path'), SKIN % (n, 'Addon'), n, SKIN % (n, 'Addon')))
    out.append('\t<expression name="CustomRows_ProbeStale">%s</expression>'
               % ' | '.join('$EXP[CustomRow%d_ProbeStale]' % n for n in rows))
    for n in rows:
        path = SKIN % (n, 'Path')
        music = ' | '.join(['String.StartsWith(%s,%s)' % (path, prefix) for prefix in
                            ('musicdb://', 'library://music/', 'plugin://plugin.audio.', 'special://musicplaylists/')]
                           + ['String.Contains(%s,/playlists/music/)' % path])
        programs = 'String.StartsWith(%s,plugin://plugin.program.) | String.StartsWith(%s,plugin://script.)' % (path, path)
        out.append('\t<expression name="CustomRow%d_IsMusic">%s</expression>' % (n, music))
        out.append('\t<expression name="CustomRow%d_IsProgram">%s</expression>' % (n, programs))
    for n in rows:
        out += variable('CustomRow_Target%d' % n, [
            '\t\t<value condition="!String.IsEmpty(%s)">$INFO[%s]</value>' % (SKIN % (n, 'Target'), SKIN % (n, 'Target')),
            '\t\t<value condition="$EXP[CustomRow%d_IsMusic]">music</value>' % n,
            '\t\t<value condition="$EXP[CustomRow%d_IsProgram]">programs</value>' % n,
            '\t\t<value>videos</value>'])
    for n in rows:
        out += variable('CustomRow_Title%d' % n, [
            '\t\t<value condition="!String.IsEmpty(%s)">$INFO[%s]</value>' % (SKIN % (n, 'Label'), SKIN % (n, 'Label')),
            '\t\t<value>$LOCALIZE[31951]</value>'])
    for n in rows:
        c = 'Container(%d)' % (9880 + n)
        out += variable('CustomRow_Count%d' % n, [
            '\t\t<value condition="%s.IsUpdating + !Integer.IsGreater(%s.NumItems,0)">$LOCALIZE[31952]</value>' % (c, c),
            '\t\t<value condition="Integer.IsEqual(%s.NumItems,1)">$LOCALIZE[31953]</value>' % c,
            '\t\t<value>$INFO[%s.NumItems] $LOCALIZE[31954]</value>' % c])
    for n in rows:
        path, label = SKIN % (n, 'Path'), SKIN % (n, 'Label')
        out += variable('CustomRow_Value%d' % n, [
            '\t\t<value condition="!String.IsEmpty(%s) + !String.IsEmpty(%s)">$INFO[%s,,  ·  ]$LOCALIZE[31786]</value>'
            % (path, SKIN % (n, 'Hidden'), label),
            '\t\t<value condition="!String.IsEmpty(%s) + !String.IsEmpty(%s)">$INFO[%s]</value>' % (path, label, label),
            '\t\t<value condition="!String.IsEmpty(%s)">$INFO[%s]</value>' % (path, path),
            '\t\t<value>$LOCALIZE[31944]</value>'])
    return out


def custom_row_paths():
    out = []
    for n in range(1, ROWS + 1):
        path, addon = SKIN % (n, 'Path'), SKIN % (n, 'Addon')
        out += variable('CustomRow_Path%d' % n, [
            '\t\t<value condition="!String.IsEmpty(%s)">%s</value>' % (SKIN % (n, 'Hidden'), NONE),
            '\t\t<value condition="String.IsEmpty(%s)">%s</value>' % (path, NONE),
            '\t\t<value condition="!String.StartsWith(%s,plugin://) | String.IsEmpty(%s)">$INFO[%s]</value>' % (path, addon, path),
            '\t\t<value condition="String.IsEqual(Window(Home).Property(moonrise.customrow.%d.addon),$INFO[%s])">$INFO[%s]</value>'
            % (n, addon, path),
            '\t\t<value>%s</value>' % NONE])
    return out


# ------------------------------------------------------------------ context menu
# Kodi fills the context menu buttons 1001-1020; the Library panel entry shows next to Add to / Remove from favourites.
def context_menu():
    labels = ' | '.join('String.IsEqual(Control.GetLabel(%d),$LOCALIZE[%d])' % (button, string)
                        for button in range(1001, 1021) for string in (14076, 14077))
    return ['\t<expression name="Ctx_HasFavouriteButton">%s</expression>' % labels]


def favourite_list():
    """labels of Kodi's favourites (hidden list 9889) joined with |, for the picker (up to 30)"""
    label = '$INFO[Container(9889).ListItemAbsolute(%d).Label]'
    return variable('CustomRows_FavList', [
        '\t\t<value condition="Integer.IsGreater(Container(9889).NumItems,%d)">%s</value>'
        % (k, '|'.join(label % i for i in range(k + 1))) for k in range(29, -1, -1)])


BLOCKS = {
    ('Includes_Dialogs.xml', 'context menu'): context_menu,
    ('Includes_VideoInfo.xml', 'rating slots'): rating_slots,
    ('Includes_Home.xml', 'home grid'): home_grid,
    ('Includes_CustomRows.xml', 'custom rows'): custom_rows,
    ('Includes_CustomRows.xml', 'favourite list'): favourite_list,
    ('Includes_CustomRows.xml', 'custom row paths'): custom_row_paths,
}


def main(check):
    stale = []
    for (filename, name), build in BLOCKS.items():
        path = os.path.join(ROOT, filename)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        pattern = re.compile(r'(\t<!-- generated: %s -->\n)(.*?)(\t<!-- end generated -->\n)' % re.escape(name), re.S)
        match = pattern.search(text)
        if not match:
            sys.exit('%s: block "%s" not found' % (filename, name))
        body = '\n'.join(build()) + '\n'
        if match.group(2) == body:
            continue
        stale.append('%s: %s' % (filename, name))
        if not check:
            text = text[:match.start(2)] + body + text[match.end(2):]
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
    for item in stale:
        print(('out of date: ' if check else 'updated: ') + item)
    return 1 if check and stale else 0


if __name__ == '__main__':
    sys.exit(main('--check' in sys.argv[1:]))

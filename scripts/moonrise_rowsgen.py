"""Build the custom-row slots and the own main-menu pills (1080i/Includes_CustomRowsGenerated.xml).

The file is built once, here in the repository, and shipped as it is: Home always holds MAX_ROWS row
slots and MAX_PILLS menu pills. What a row or a menu item shows (path, title, art, hidden, order) lives
in Skin.Strings (CustomRow.<n>.*, CustomMenu.<n>.*), and an unused slot or pill is simply not visible,
so adding, removing, reordering or renaming never needs a skin reload.

Run it after changing it (outside Kodi):
  python3 scripts/moonrise_rowsgen.py 1080i/Includes_CustomRowsGenerated.xml
"""
import sys

MAX_ROWS = 10
MAX_PILLS = 10
FILE = 'Includes_CustomRowsGenerated.xml'
PILL_BASE = 60001     # control id of the pill of own menu item 1 (moonrise_slots.py uses it too)

# focus ids: cell 1 is Next Up (9130, wide 9131); cell g >= 2 is custom row g - 1
# (narrow 9741.., wide 9761..); 9902.. count the cells shown before cell g, 9930 counts them all
LINE = 384    # one grid line: card 348 + gap 36
COLUMN = 858  # the right column


def nid(g):
    return 9130 if g == 1 else 9739 + g


def wid(g):
    return 9131 if g == 1 else 9759 + g


def focus_values(cells, prefix=''):
    out = []
    for k in cells:
        out.append('\t\t<value condition="%s$EXP[Home_GOn%d] + $EXP[Home_GWide%d]">SetFocus(%d)</value>' % (prefix, k, k, wid(k)))
        out.append('\t\t<value condition="%s$EXP[Home_GOn%d]">SetFocus(%d)</value>' % (prefix, k, nid(k)))
    return out


def variable(name, values):
    return ['\t<variable name="%s">' % name] + values + ['\t</variable>']


def expression(name, body):
    return ['\t<expression name="%s">%s</expression>' % (name, body)]


def counter_list(list_id, cells):
    out = ['\t\t<control type="list" id="%d">' % list_id,
           '\t\t\t<left>0</left>', '\t\t\t<top>0</top>', '\t\t\t<width>1</width>', '\t\t\t<height>1</height>',
           '\t\t\t<itemlayout width="1" height="1"/>', '\t\t\t<focusedlayout width="1" height="1"/>',
           '\t\t\t<content>']
    for k in cells:
        out += ['\t\t\t\t<item>', '\t\t\t\t\t<label>%d</label>' % k, '\t\t\t\t\t<onclick>noop</onclick>',
                '\t\t\t\t\t<visible>$EXP[Home_GOn%d]</visible>' % k, '\t\t\t\t</item>']
    return out + ['\t\t\t</content>', '\t\t</control>']


def grid(rows):
    cells = rows + 1
    # first line: C (recently added) on the left, A on the right
    up_top = ['\t\t<value condition="$EXP[Home_HasA]">SetFocus(9120)</value>',
              '\t\t<value condition="$EXP[Home_HasC]">SetFocus(9140)</value>',
              '\t\t<value>SetFocus(9110)</value>']
    noop = ['\t\t<value>noop</value>']
    out = ['\t<!-- second-page grid: cell 1 = Next Up, cells 2-%d = custom rows 1-%d, two per line -->' % (cells, rows)]
    focus = ['Control.HasFocus(9130)', 'Control.HasFocus(9131)']
    for g in range(2, cells + 1):
        focus += ['Control.HasFocus(%d)' % nid(g), 'Control.HasFocus(%d)' % wid(g)]
    out += expression('Home_RowsFocus', ' | '.join(focus))
    out += expression('Home_GOn1', '$EXP[Home_HasB] | Container(9130).IsUpdating')
    for g in range(2, cells + 1):
        out += expression('Home_GOn%d' % g, '$EXP[CustomRow%dOn]' % (g - 1))
    out += expression('Home_GWide1', '$EXP[Home_GOn1] + Integer.IsEqual(Container(9930).NumItems,1)')
    for g in range(2, cells + 1):
        alts = ['[Integer.IsEqual(Container(%d).NumItems,%d) + Integer.IsEqual(Container(9930).NumItems,%d)]'
                % (9900 + g, j, j + 1) for j in range(0, g, 2)]
        out += expression('Home_GWide%d' % g, '$EXP[Home_GOn%d] + [%s]' % (g, ' | '.join(alts)))
    for g in range(2, cells + 1):
        right = ' | '.join('Integer.IsEqual(Container(%d).NumItems,%d)' % (9900 + g, j) for j in range(1, g, 2))
        left = ' | '.join('Integer.IsEqual(Container(%d).NumItems,%d)' % (9900 + g, j) for j in range(0, g, 2))
        out += expression('Home_GRightCol%d' % g, right or 'false')
        out += expression('Home_GLeftCol%d' % g, left)
    out.append('\t<include name="Home_GridCounters">')
    for g in range(2, cells + 1):
        out += counter_list(9900 + g, range(1, g))
    out += counter_list(9930, range(1, cells + 1))
    out.append('\t</include>')
    for g in range(1, cells + 1):
        out += ['\t<include name="Home_GridCell%d">' % g, '\t\t<left>page_margin</left>', '\t\t<top>home_rows_y</top>']
        for j in range(1, g):
            out.append('\t\t<animation effect="slide" start="0,0" end="%d,%d" time="0" condition="Integer.IsEqual(Container(%d).NumItems,%d)">Conditional</animation>'
                       % (COLUMN * (j % 2), LINE * (j // 2), 9900 + g, j))
        out.append('\t</include>')
    out += variable('Home_DownFromHero', ['\t\t<value condition="$EXP[Home_HasC]">SetFocus(9140)</value>',
                                          '\t\t<value condition="$EXP[Home_HasA]">SetFocus(9120)</value>']
                    + focus_values(range(1, cells + 1)) + noop)
    out += variable('Home_DownFromC', ['\t\t<value condition="$EXP[Home_HasA]">SetFocus(9120)</value>'] + focus_values(range(1, cells + 1)) + noop)
    out += variable('Home_DownFromA', focus_values(range(1, cells + 1)) + noop)
    for g in range(1, cells + 1):
        out += variable('Home_GUp%d' % g, focus_values(range(g - 1, 0, -1)) + up_top)
        out += variable('Home_GDown%d' % g, focus_values(range(g + 1, cells + 1)) + noop)
        if g == 1:
            out += variable('Home_GLeft1', noop)
            out += variable('Home_GRight1', focus_values(range(2, cells + 1)) + noop)
        else:
            out += variable('Home_GLeft%d' % g, focus_values(range(g - 1, 0, -1), '$EXP[Home_GRightCol%d] + ' % g) + noop)
            out += variable('Home_GRight%d' % g, focus_values(range(g + 1, cells + 1), '$EXP[Home_GLeftCol%d] + ' % g) + noop)
        later = ' | '.join('$EXP[Home_GOn%d]' % k for k in range(g + 1, cells + 1))
        out += expression('Home_GHasNext%d' % g, later or 'false')
    # a focused row that finished empty is gone: on to the next row, else up (scripts/moonrise_home.py)
    out.append('\t<variable name="Home_RowsRescue">')
    for g in range(1, cells + 1):
        lost = '[Control.HasFocus(%d) | Control.HasFocus(%d)] + !$EXP[Home_GOn%d]' % (nid(g), wid(g), g)
        out.append('\t\t<value condition="%s + $EXP[Home_GHasNext%d]">$VAR[Home_GDown%d]</value>' % (lost, g, g))
        out.append('\t\t<value condition="%s">$VAR[Home_GUp%d]</value>' % (lost, g))
    out.append('\t</variable>')
    # true while such a row has the focus (moonrise_home.py reads it through $VAR[MRPy_HomeRowsLost])
    out += expression('Home_RowsLost', ' | '.join(
        '[[Control.HasFocus(%d) | Control.HasFocus(%d)] + !$EXP[Home_GOn%d]]' % (nid(g), wid(g), g)
        for g in range(1, cells + 1)))
    # the rows themselves: a narrow and a wide copy per cell
    out.append('\t<include name="Home_CustomRows">')
    for g in range(2, cells + 1):
        n = g - 1
        out += ['\t\t<control type="group">', '\t\t\t<include>Home_GridCell%d</include>' % g,
                '\t\t\t<include content="Home_CustomRow">',
                '\t\t\t\t<param name="n" value="%d"/>' % n, '\t\t\t\t<param name="id" value="%d"/>' % nid(g),
                '\t\t\t\t<param name="g" value="%d"/>' % g,
                '\t\t\t\t<param name="deco" value="$EXP[CustomRow%dOn] + !$EXP[Home_GWide%d]"/>' % (n, g),
                '\t\t\t\t<param name="listfade" value="$EXP[Home_GWide%d]"/>' % g,
                '\t\t\t</include>',
                '\t\t\t<include content="Home_CustomRow">',
                '\t\t\t\t<param name="n" value="%d"/>' % n, '\t\t\t\t<param name="id" value="%d"/>' % wid(g),
                '\t\t\t\t<param name="g" value="%d"/>' % g,
                '\t\t\t\t<param name="deco" value="$EXP[Home_GWide%d]"/>' % g,
                '\t\t\t\t<param name="w" value="page_width"/>', '\t\t\t\t<param name="listw" value="1652"/>',
                '\t\t\t\t<param name="chevx" value="1628"/>', '\t\t\t\t<param name="countx" value="1334"/>',
                '\t\t\t\t<param name="listvis" value="$EXP[Home_GWide%d]"/>' % g,
                '\t\t\t</include>', '\t\t</control>']
    out.append('\t</include>')
    out.append('\t<!-- focus on line k (0-based) of the grid: from line 2 on the page moves up one line per step.\n'
               '\t     One slide per line boundary, each on while focus is at or below it: moving down adds a slide,\n'
               '\t     moving up reverses one, so the page never jumps back and forth between two offsets. -->')
    lines = (cells - 1) // 2
    for k in range(1, lines + 1):
        out += expression('Home_GLineFrom%d' % k, ' | '.join(
            '[[Control.HasFocus(%d) | Control.HasFocus(%d)] + Integer.IsGreaterOrEqual(Container(%d).NumItems,%d)]'
            % (nid(g), wid(g), 9900 + g, 2 * k) for g in range(2 * k + 1, cells + 1)))
    out.append('\t<!-- Home as one page: each step down into the custom rows scrolls one line (384 = card 348 + gap 36), so the focused line\n'
               '\t     always sits where the cards row of the first screen sits (696) and only the next line is revealed -->')
    out.append('\t<include name="Home_CustomRowsPageAnim">')
    for cond in ['$EXP[Home_RowsFocus]'] + ['$EXP[Home_GLineFrom%d]' % k for k in range(1, lines + 1)]:
        time_ = 420 if cond == '$EXP[Home_RowsFocus]' else 340
        out.append('\t\t<animation effect="slide" start="0,0" end="0,-384" time="%d" tween="sine" easing="out" condition="%s">Conditional</animation>' % (time_, cond))
    out.append('\t</include>')
    return out


ROW = '''	<expression name="Home_LandCustom{n}">String.IsEqual(Skin.String(CustomRow.{n}.Art),landscape)</expression>
	<!-- a row is there while it has items or is still loading: it can take the focus at once and shows
	     "Loading"; one that stays empty goes (moonrise_home.py moves the focus on, Home_RowsRescue) -->
	<expression name="CustomRow{n}On">Integer.IsGreater(Container({id}).NumItems,0) | Container({id}).IsUpdating</expression>
	<expression name="CustomRow{n}Used">!String.IsEmpty(Skin.String(CustomRow.{n}.Path))</expression>
	<expression name="CustomRow{n}_ProbeStale">String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://) + !String.IsEmpty(Skin.String(CustomRow.{n}.Addon)) + !String.IsEqual(Window(Home).Property(moonrise.customrow.{n}.probed),Skin.String(CustomRow.{n}.Addon))</expression>
	<expression name="CustomRow{n}_IsMusic">String.StartsWith(Skin.String(CustomRow.{n}.Path),musicdb://) | String.StartsWith(Skin.String(CustomRow.{n}.Path),library://music/) | String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://plugin.audio.) | String.StartsWith(Skin.String(CustomRow.{n}.Path),special://musicplaylists/) | String.Contains(Skin.String(CustomRow.{n}.Path),/playlists/music/)</expression>
	<expression name="CustomRow{n}_IsProgram">String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://plugin.program.) | String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://script.)</expression>
	<variable name="CustomRow_Target{n}">
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Target))">$INFO[Skin.String(CustomRow.{n}.Target)]</value>
		<value condition="$EXP[CustomRow{n}_IsMusic]">music</value>
		<value condition="$EXP[CustomRow{n}_IsProgram]">programs</value>
		<value>videos</value>
	</variable>
	<variable name="CustomRow_Title{n}">
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Label))">$INFO[Skin.String(CustomRow.{n}.Label)]</value>
		<value>$LOCALIZE[31951]</value>
	</variable>
	<variable name="CustomRow_Count{n}">
		<value condition="Container({id}).IsUpdating + !Integer.IsGreater(Container({id}).NumItems,0)">$LOCALIZE[31952]</value>
		<value condition="Integer.IsEqual(Container({id}).NumItems,1)">$LOCALIZE[31953]</value>
		<value>$INFO[Container({id}).NumItems] $LOCALIZE[31954]</value>
	</variable>
	<variable name="CustomRow_Value{n}">
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Path)) + !String.IsEmpty(Skin.String(CustomRow.{n}.Hidden))">$INFO[Skin.String(CustomRow.{n}.Label),,  ·  ]$LOCALIZE[31786]</value>
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Path)) + !String.IsEmpty(Skin.String(CustomRow.{n}.Label))">$INFO[Skin.String(CustomRow.{n}.Label)]</value>
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Path))">$INFO[Skin.String(CustomRow.{n}.Path)]</value>
		<value>$LOCALIZE[31944]</value>
	</variable>
	<!-- second page: no path (no query) before Home's spotlight is there, for a hidden row or an empty slot.
	     Add-on rows reload once TMDb Helper reports a library update / finished playback; TMDb Helper rows
	     without red / italic labels for titles not out yet -->
	<variable name="CustomRow_Path{n}">
		<value condition="String.IsEmpty(Window(Home).Property(moonrise.home.rows))"></value>
		<value condition="!String.IsEmpty(Skin.String(CustomRow.{n}.Hidden))"></value>
		<value condition="String.IsEmpty(Skin.String(CustomRow.{n}.Path))"></value>
		<value condition="[String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://) + [String.IsEmpty(Skin.String(CustomRow.{n}.Addon)) | String.IsEqual(Window(Home).Property(moonrise.customrow.{n}.addon),Skin.String(CustomRow.{n}.Addon))]] + String.Contains(Skin.String(CustomRow.{n}.Path),?) + String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://plugin.video.themoviedb.helper/)">$INFO[Skin.String(CustomRow.{n}.Path)]&amp;labelformatting=false$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload),&amp;reload=,]</value>
		<value condition="[String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://) + [String.IsEmpty(Skin.String(CustomRow.{n}.Addon)) | String.IsEqual(Window(Home).Property(moonrise.customrow.{n}.addon),Skin.String(CustomRow.{n}.Addon))]] + String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://plugin.video.themoviedb.helper/)">$INFO[Skin.String(CustomRow.{n}.Path)]?labelformatting=false$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload),&amp;reload=,]</value>
		<value condition="[String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://) + [String.IsEmpty(Skin.String(CustomRow.{n}.Addon)) | String.IsEqual(Window(Home).Property(moonrise.customrow.{n}.addon),Skin.String(CustomRow.{n}.Addon))]] + String.Contains(Skin.String(CustomRow.{n}.Path),?)">$INFO[Skin.String(CustomRow.{n}.Path)]$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload),&amp;reload=,]</value>
		<value condition="[String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://) + [String.IsEmpty(Skin.String(CustomRow.{n}.Addon)) | String.IsEqual(Window(Home).Property(moonrise.customrow.{n}.addon),Skin.String(CustomRow.{n}.Addon))]]">$INFO[Skin.String(CustomRow.{n}.Path)]$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload),?reload=,]</value>
		<value condition="!String.StartsWith(Skin.String(CustomRow.{n}.Path),plugin://)">$INFO[Skin.String(CustomRow.{n}.Path)]</value>
		<value></value>
	</variable>
	<variable name="Dlg_RowArtCustom{n}">
		<value condition="$EXP[Home_LandCustom{n}]">$LOCALIZE[31782]</value>
		<value>$LOCALIZE[31781]</value>
	</variable>'''

SETTINGS_ITEM = '''		<item>
			<label>$LOCALIZE[31000] {n}</label>
			<label2>$VAR[CustomRow_Value{n}]</label2>
			<include content="CustomRows_SettingsClick">
				<param name="row" value="{n}"/>
			</include>
			<visible>$EXP[CustomRow{n}Used]</visible>
		</item>'''

ART_ITEM = '''		<item>
			<label>$VAR[CustomRow_Title{n}]</label>
			<label2>$VAR[Dlg_RowArtCustom{n}]</label2>
			<onclick condition="$EXP[Home_LandCustom{n}]">Skin.SetString(CustomRow.{n}.Art,poster)</onclick>
			<onclick condition="!$EXP[Home_LandCustom{n}]">Skin.SetString(CustomRow.{n}.Art,landscape)</onclick>
			<visible>!String.IsEmpty(Skin.String(CustomRow.{n}.Path))</visible>
		</item>'''


def rows_part():
    """per-row variables and settings items: always all MAX_ROWS rows"""
    rows = MAX_ROWS
    out = []
    for n in range(1, rows + 1):
        out += ROW.format(n=n, id=9740 + n).split('\n')
    # "+ Add row" puts the new row into the first free slot
    out.append('\t<variable name="CustomRows_Next">')
    for n in range(1, rows):
        out.append('\t\t<value condition="!$EXP[CustomRow%dUsed]">%d</value>' % (n, n))
    out.append('\t\t<value>%d</value>' % rows)
    out.append('\t</variable>')
    out += expression('CustomRows_Full', '$EXP[CustomRow%dUsed]' % rows)
    out += expression('CustomRows_ProbeStale', ' | '.join('$EXP[CustomRow%d_ProbeStale]' % n for n in range(1, rows + 1)))
    out.append('\t<include name="CustomRows_SettingsItems">')
    for n in range(1, rows + 1):
        out += SETTINGS_ITEM.format(n=n).split('\n')
    out.append('\t</include>')
    out.append('\t<include name="CustomRows_ArtItems">')
    for n in range(1, rows + 1):
        out += ART_ITEM.format(n=n).split('\n')
    out.append('\t</include>')
    return out


PILL = '''			<control type="button" id="{id}">
				<include>MR_NavPillLook</include>
				<texturefocus border="26,0,26,0" colordiffuse="$VAR[CustomMenu_PillInk{n}]">moonrise/pill_52_soft.png</texturefocus>
				<label>$INFO[Skin.String(CustomMenu.{n}.Label)]</label>
				<textcolor>$VAR[MR_Ink2]</textcolor>
				<onclick>SetProperty(moonrise.custommenu,{id},home)</onclick>
				<onclick condition="!String.IsEmpty(Skin.String(CustomMenu.{n}.Target))">ActivateWindow($INFO[Skin.String(CustomMenu.{n}.Target)],"$INFO[Skin.String(CustomMenu.{n}.Path)]",return)</onclick>
				<onclick condition="String.IsEmpty(Skin.String(CustomMenu.{n}.Target))">$INFO[Skin.String(CustomMenu.{n}.Path)]</onclick>
				<ondown>$PARAM[ondown]</ondown>
				<visible>$EXP[CustomMenu{n}Used]</visible>
			</control>'''

CMENU_ITEM = '''		<item>
			<label>$INFO[Skin.String(CustomMenu.{n}.Label)]</label>
			<onclick>RunScript(special://skin/scripts/moonrise_slots.py,cmenu:edit:{n})</onclick>
			<visible>$EXP[CustomMenu{n}Used]</visible>
		</item>'''


def pills_part():
    """the own main-menu items: pill n (1-based) is control PILL_BASE + n - 1, shown while item n is set
    (items stay packed from 1, as the rows do)"""
    pills = MAX_PILLS
    out = []
    for n in range(1, pills + 1):
        out += expression('CustomMenu%dUsed' % n, '!String.IsEmpty(Skin.String(CustomMenu.%d.Path))' % n)
        # the last item in use: the one whose next slot is empty
        last = '$EXP[CustomMenu%dUsed]' % n + (' + !$EXP[CustomMenu%dUsed]' % (n + 1) if n < pills else '')
        out += expression('CustomMenu%dLast' % n, last)
    out += expression('CustomMenu_Has', '$EXP[CustomMenu1Used]')
    out += expression('CustomMenu_Full', '$EXP[CustomMenu%dUsed]' % pills)
    out.append('\t<!-- own main-menu items: pill n is control %d + n - 1, inside the bar\'s grouplist -->' % (PILL_BASE - 1))
    out += ['\t<include name="MR_CustomMenuPills">', '\t\t<definition>']
    for n in range(1, pills + 1):
        out += PILL.format(id=PILL_BASE + n - 1, n=n).split('\n')
    out += ['\t\t</definition>', '\t</include>']
    # left from the clock: the last item's pill
    out.append('\t<variable name="CustomMenu_LastPill">')
    for n in range(1, pills + 1):
        out.append('\t\t<value condition="$EXP[CustomMenu%dLast]">SetFocus(%d)</value>' % (n, PILL_BASE + n - 1))
    out.append('\t</variable>')
    # the last item's pill meets the clock: its focus pill is rounded on the left only. A button texture takes
    # no $VAR, so its own focus pill turns transparent and MR_NavPills draws the left-capped one
    # (the pills stay direct children of the grouplist: it only links its direct children for left/right)
    for n in range(1, pills + 1):
        out.append('\t<variable name="CustomMenu_PillInk%d">' % n)
        out.append('\t\t<value condition="$EXP[CustomMenu%dLast]">00FFFFFF</value>' % n)
        out.append('\t\t<value>$VAR[MR_Ink]</value>')
        out.append('\t</variable>')
    last = ' | '.join('[$EXP[CustomMenu%dLast] + Control.HasFocus(%d)]' % (n, PILL_BASE + n - 1) for n in range(1, pills + 1))
    out.append('\t<expression name="CustomMenu_LastFocused">%s</expression>' % last)
    # skin settings: the items in their order
    out.append('\t<include name="CustomMenu_SettingsItems">')
    for n in range(1, pills + 1):
        out += CMENU_ITEM.format(n=n).split('\n')
    out.append('\t</include>')
    return out


def build():
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<!-- Generated by scripts/moonrise_rowsgen.py: do not edit, change the script. -->',
           '<includes>']
    out += rows_part()
    out += grid(MAX_ROWS)
    out += pills_part()
    out.append('</includes>')
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    with open(sys.argv[1] if len(sys.argv) > 1 else FILE, 'w', encoding='utf-8') as out_file:
        out_file.write(build())

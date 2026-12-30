# Moonrise

**A Kodi skin that knows what time it is.**

![Moonrise](fanart.png)

Moonrise is soft, rounded and calm. Its colours follow the day – the colour of the focused film (amber until one is known) by day, the same a little darker at night – and Home suggests what fits right now: films that end before midnight, the next episode, or something long when it's raining outside.

## Features

### Time & mood
- **Automatic mood:** a slightly lighter morning from 6:00 to 12:00, warm day colours from 12:00 to 21:00, a slightly darker night in the same colour from 21:00 to 6:00. You can also pin one mood for the whole day.
- **Midnight:** Home counts down to midnight, suggests films that end before it ("Fits tonight"), and the playback controls tell you when a film runs past it.
- **"Sleep after this":** put the system to sleep once the current title ends.

### Home
- **Spotlight** with auto-advance (interval configurable, 0 = off).
- **Your own spotlight and cards:** under *Skin settings → Widgets*, the spotlight and the two cards below it can each show something else instead of Moonrise's own choice: a folder of an add-on (a widget such as TMDb Helper's *Trending* or JellyCon's *Continue Watching*), a smart playlist, a library node or a favourite. Cards can be renamed and show posters or landscape images with the title or details below (OK on the card); *Back to Moonrise's choice* restores the default. Shows and folders in the spotlight open instead of playing.
- **Weather widget & rain:** when it rains or snows, Home suggests something long and a few still streaks lie over the background.
- **Context-aware widgets:** continue watching, new episodes, newest films and albums, top rated & unwatched, and more.
- **Up to 10 custom widgets:** add-on folders (e.g. JellyCon's *Continue Watching*), smart playlists, library nodes or favourites. Each widget can show posters or landscape images (OK on the widget; Moonrise's own row of shows in progress has its own entry there). Add widgets with *+ Add widget*; removing one moves the widgets below up. Home scrolls when there are more widgets than fit on the screen. Home always holds all 10 widget slots (generated once by `scripts/moonrise_rowsgen.py`), so adding, removing or reordering widgets never reloads the skin.
- **Freely ordered main menu:** move, show or hide items, plus up to 10 custom menu items (add-ons, favourites, library folders), kept in the skin's own settings. From the fifth item on, they scroll inside the menu bar.
- **Borrowed colour:** the focused film's poster colour (read by TMDb Helper; fanart when there is no poster) tints the whole skin in both moods: backgrounds, cards, dialogs, lines, text tones, the accent and the glows behind the page. During playback the OSD follows the playing video's own poster. The last colour stays everywhere, settings included, and comes back after a restart; until the first film has given one, the original amber palette shows.
- **Fixed colour:** instead of the film's colour, one colour of your choice for the whole skin (Skin settings > Colours, Interface colour: Fixed): ready colours in Kodi's colour picker or your own HEX code. The evening and night palettes are derived once when you choose it (`scripts/moonrise_accent.py`) and stored as skin strings; the film-colour loop then reads and computes nothing. With Film colour the chosen colour is the default (Default colour), shown until a cover gives its colour.

### Info page
- Below the cast, from TMDb Helper: **directing & crew**, **the same film series**, **recommendations**, **similar titles**, **trailers & videos**, **images** and **reviews**. Each widget can be hidden under *Skin settings → Info page*.
- Films and shows in these widgets open their own info page, also when they are not in your library; Back returns to where you came from. Videos play with the YouTube add-on.
- **Ratings as shields** (as in TinyPPI, monochrome in the theme's accent): age rating, IMDb, TMDb, Metacritic, Rotten Tomatoes, Popcornmeter and more under the title, awards (Oscar, Golden Globe, BAFTA, Emmy) in the When-to-watch card – via TMDb Helper (*Use online ratings* + an OMDb key for most sources). The Video OSD and the fullscreen info show the same ratings under the plot (skin setting *In the player* under the ratings); the media flags sit as text at the start of the line under the title.
- **People:** OK on someone in the cast or crew – on the info page or in the Video OSD – opens their page: photo, age, birthday and place, biography, and rows with their films, TV shows and work behind the camera.
- **Show status** in the line above the title: "New episode tomorrow", "New episode on …", or whether a show continues, ended or was cancelled (TMDb Helper). The Home spotlight shows it in its corner chip.
- **More** on the info page, via TMDb Helper: *Play with…* (choose a player, also for titles outside the library), *Seasons* of a show outside the library, *Trakt & lists*, *Change artwork* and *Refresh details*.
- **Search** also finds films, TV shows and people on TMDb, below the library results.
- **Keyboard suggestions** while you type, with the optional AutoCompletion add-on (*Skin settings → Search*; never for passwords).

### Artwork (TMDb Helper image functions)
- **Titles as text or clearlogo** (*Skin settings → Display*, text by default): Home spotlight, info page and the video library views show the logo, trimmed to its visible edges by TMDb Helper – which also finds one online when the library has none.
- **Title in the player** – its own switch for the Video OSD and the info during playback: text (default) or the playing title's clearlogo.
- **Progress rings:** posters and cards show a small ring at the top right once started, filling with the resume point or the share of episodes watched (with the number of unwatched episodes inside), and a full disc with a check once watched.
- **Watched in greyscale:** watched titles in the Home spotlight lose their colour (off by default).
- **Cycle fanart** (*Skin settings → Online data*, off by default; needs TMDb Helper): works as Arctic Fuse 3's *Extra fanart* – TMDb Helper's extra fanart cycle (source `Art(tvshow.fanart{x})|Art(fanart{x})|Property(fanart)||PicturePath`). The large fanart of the Home spotlight, the focused card, the video and music info pages and the library spotlights shows a random one of the item's fanart as soon as the focus comes to it and another every 10 seconds (TMDb Helper's own timer), shuffled; the last picture stays until the new one is there. TMDb Helper's cycle only uses extra fanart Kodi has stored (`fanart1` … `fanart9`, the slots are set in TMDb Helper's settings), so for scraped videos with a single fanart the skin cycles the same way through the online fanart TMDb Helper finds on TMDb (up to ten; TMDb Helper's *online artwork* must be on); seasons and episodes from the library use their show's. Online fanart already seen is remembered, so coming back to an item shows a random picture of it at once. As in Arctic Fuse 3, this holds everywhere, music included, and on the info page of an episode the (show's) fanart takes the place of the still. The small blur tweak it sets (`TMDbHelper.Blur.Size` / `Radius`) takes effect after a Kodi restart.

### Also
- **Add-on listings filled in by TMDb Helper:** what an add-on leaves out in the library views – plot, tagline, directing or *created by*, studio, genre, cast, a show's status, seasons and episode counts with the progress bar (e.g. PyPlexer's Plex Watchlist and Discover rows) – comes from TMDb Helper for the focused title, matched by its TMDb id or else its title. What the item has itself always comes first.
- Custom fonts (Fraunces + Figtree), or Arial for wider script coverage.
- Soft motion: every animation eases in and out gently (sine). Windows, dialogs and panels fade instead of sliding and zooming, tuned for the 24 Hz the display usually runs at during playback (where slides judder), and the film fades in slowly from black after the refresh-rate switch. In the library, the details of the focused title dim softly while the list moves.
- Reworked dialogs, OSD, PVR/Live TV, music, search, subtitles and settings.
- Languages: English, German and Simplified Chinese.

## Requirements

| Dependency | Version | |
|---|---|---|
| Kodi | 22 "Piers" or later | required |
| [script.module.pil](https://github.com/xbmc/repo-scripts) | ≥ 1.1.7 | required – Borrowed colour, button bar on dark art |
| [plugin.video.themoviedb.helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper) | ≥ 6.22.7 | optional – everything marked TMDb Helper below |
| [plugin.program.autocompletion](https://github.com/phil65/plugin.program.autocompletion) | ≥ 2.0.0 | optional – keyboard suggestions |
| [service.upnext](https://github.com/im85288/service.upnext) | ≥ 1.4.0 | optional – next-episode popup in Moonrise's look |

Without TMDb Helper (or with it switched off under *Skin settings → Online data → TMDb Helper*) Moonrise uses only Kodi's own library: the info page shows Kodi's cast and rating, logos stay untrimmed, and the online rows, online search, show status, online ratings and awards, reviews and the TMDb Helper actions under *More* are left out.

With **Up Next** installed, its popups come in Moonrise's look: a card at the bottom right over the credits with the next episode's still, show, episode, when it ends (with a word after midnight), the seconds left and *Play now* / *Close*; the same card asks *Still there?* after a few episodes in a row, and its *Skip intro* button is a Moonrise pill. Up Next itself decides everything else (when the card appears, autoplay, binge mode, its own bedtime) in its settings. Moonrise replaces its default (*Fancy*) style; the *Simple* and *Classic* styles stay the add-on's own.

The weather features need a weather add-on, set up in Kodi under **Settings → Services → Weather**. Without one, Moonrise simply leaves the weather out.

## Installation

1. Download the repository as a ZIP (**Code → Download ZIP**) or clone it:
   ```bash
   git clone https://github.com/CE-Repo/skin.moonrise.git
   ```
2. Rename the folder to `skin.moonrise` (if needed) and zip it again so the archive contains exactly one folder, `skin.moonrise/`.
3. In Kodi: **Settings → Add-ons → Install from zip file** and choose the ZIP. Missing dependencies are installed from the official Kodi repository.
4. Choose "Moonrise" under **Settings → Interface → Skin**.

> Note: installing from ZIP files requires **Unknown sources** to be enabled under **Settings → System → Add-ons**.

## Settings

Open the skin settings via the gear in the main menu → **Moonrise settings**:

- **General**
  - **Colours & mood** – mood (auto, morning, day, night), interface colour (film colour or a fixed colour), colour strength, opacity of the cards and of the focus frame
  - **Display** – titles as text or clearlogo, watched markers, watched in greyscale, rain, weather widget
  - **Spotlight** – auto-advance, following the cards, poster, buttons, trailer button, outline
  - **Playback** – OSD auto-hide, OSD opacity, title in the player, sync bar
  - **Search** – search keyboard, keyboard suggestions
  - **Online data** – TMDb Helper on / off, cycle fanart
- **Home** – main menu, custom menu items, widgets (spotlight, cards and your own widgets with their format)
- **Info & ratings** – info page, ratings, info line for Home & info (also the other library views), for the library (beside grid & list) and for the OSD (order and on / off of the small details)
- **System** – reset all skin settings

## Project structure

```
1080i/       Skin XML (windows, includes, variables)
colors/      Colour definitions
fonts/       Fonts (Fraunces/Figtree, OFL)
language/    Translations (de_de, en_gb, zh_cn)
media/       Graphics, packed into Textures.xbt
playlists/   Smart playlists for Home
scripts/     Python helpers (one instance: moonrise_service.py with borrowed colour, Home, info dialog, library, OSD and search loops; menu order, shortcut browser)
```

## Performance notes

- **TMDb cache:** ratings and trailers from TMDb Helper for the Home spotlight and cards, the video library and the Video OSD are cached in memory and in `special://profile/addon_data/skin.moonrise/tmdbcache.json` (ratings 3 days, trailers 30 days, "nothing found" 12 hours). A new title is not looked up a second time: its ratings are taken over from TMDb Helper's service (which looks up the focused item anyway) as soon as it has finished that title, so no extra plugin start (a whole Python start on slow boxes) is needed; only the spotlight falls back to a plugin call of its own if the service has not answered within 8 seconds. Until the new ratings are there the previous title's stay instead of dropping to the Kodi rating. Delete the file to empty the cache.
- **Info dialog in two steps:** the cast row and the trailer button load at once; collection, recommendations, similar titles and videos start their TMDb Helper calls 2 seconds later (at once when you move down to the rows), so opening the dialog does not start every row's add-on call at the same time.
- **Lazy person pages:** the rows *films*, *TV shows* and *behind the camera* on a person's page load their first 20 titles at once and the next 20 only when you scroll near the end (or press Right at the last title), instead of up to 15 pages per row on opening.
- **Lean TMDb Helper service:** Moonrise switches off (as Arctic Fuse does) the cast/crew/genre lists it never shows, pauses the service in its own dialogs and settings, and skips online ratings while they are hidden.
- **Home loads in two steps:** the spotlight and the first rows load first; Next Up and your own widgets follow about a second after the spotlight is there (at once when you move down to the rows). Unused row slots and an empty custom menu load nothing at all.
- **Light Video OSD:** opening the OSD starts no add-on at once. The cast and the subtitle/audio lists load a second later, the crew rows only when you reach the cast, and the ratings of the playing video are fetched once per video, not on every opening.
- **Few, calm loops:** spotlight rotation, award counts, the cache and the dark-art check of the spotlight run in one Home script (`scripts/moonrise_home.py`); the info dialog and the video library share one script (`scripts/moonrise_studio.py`, which also applies the view remembered per add-on). Every loop looks about three times a second while something changes and once a second when nothing has for a few seconds; the bedtime clock once a minute (every 2 s during a video). Each look reads what it needs with as few calls as possible (several info labels in one `$INFO[…]` call, `scripts/moonrise_common.py`), since every read waits for Kodi's GUI lock. Conditions the loops look at on every tick are skin variables (`MRPy_*` in `Includes_Moonrise.xml`), read in the same call instead of one `getCondVisibility` each; so are the settings the Borrowed-colour loop looks at every few seconds.
- **One Python instance:** `scripts/moonrise_service.py` runs for the whole Kodi session: the Borrowed-colour loop in its main thread, and the loops of Home, the video info dialog, the video library, the Video OSD (ratings, subtitle and audio lists) and the search as threads of it. A window asks for its loop with the include `MR_PyRun` (a request property and a `NotifyAll` that wakes the instance at once; `MR_PyRunClick` on a click, e.g. a subtitle or audio stream chosen in the OSD) instead of `RunScript`, so opening Home, an info page, the library, the Video OSD or the search no longer builds a new Python interpreter (during playback, too). The instance itself is started only when none is running (or the running one belongs to an older skin version after an update). An error in one loop is logged and leaves the others running; the scripts can still be run on their own as before.
- **Resting when idle:** once nobody has touched the remote for 15 seconds and nothing is loading, Home and the video library rest: their loop checks a single condition twice a second, the Borrowed-colour loop looks twice instead of four times a second, and TMDb Helper's service skips its focus lookups on that window (`TMDbHelper.ServicePause`; the logo, colour and ratings stay). The first key press ends it within half a second; on Home it also ends a moment before the spotlight rotates, so TMDb Helper sees the new item.
- **Focused-only controls only in the focused layout:** a control that can only show on the focused item of a list (its `<visible>` held `$PARAM[focused] + …`) sits inside `<include content="MR_Nest" condition="$PARAM[focused]">` (`Includes_Common.xml`): the condition is decided once as the window loads, so the item layout of every other item does not hold it at all, instead of Kodi looking at its visibility and colours in every frame for every item shown.
- **Opacity in the colour:** the see-through cards, the Video OSD's cards and the focus ring take their opacity (Settings: Colours & mood and Playback) as the alpha of their colour (`MR_SurfaceCard`, `MR_SurfaceOsd`, `MR_RaisedOsd`, `MR_AccentRing` in `Includes_Moonrise.xml`), not as one conditional fade animation per slider step, which Kodi checked on every card in every frame (about 7,800 across the windows, now none). The sliders store that alpha as a second skin string (`<setting>.hex`). The mood palettes' surface, raised and accent colours are repeated there as RGB: change them in `colors/defaults.xml` and in those variables together. The Borrowed-colour palette comes from the colour script as `moonrise.art.<colour>.rgb`.
- **Packed textures:** all images ship in `media/Textures.xbt` (one compressed file instead of ~400 PNGs). To change an image, pack the edited image folder again with the TexturePacker of Kodi 22 or newer (`kodi-TexturePacker -dupecheck -input <images> -output media/Textures.xbt`). It writes XBT version 3, which stores white and grey images with one or two channels instead of four, pixel for pixel the same: the file is about half the size and the textures take about a quarter of the graphics memory. A TexturePacker from an older Kodi writes version 2 again, with every image at four channels. For a white mask or icon, keep its fully transparent pixels white as well: then it packs into one channel, and no dark fringe from those pixels creeps into its edges when Kodi scales it. Textures named `*_2x.png` are drawn at twice the resolution and shown at half size (include `MR_Half`), so their rounded corners stay sharp at a 4K GUI. Controls inside a list, panel or grouplist keep the 1x textures: Kodi cuts a texture off at the container's edge before the zoom, so a twice-as-big image there would lose its right or bottom half (`MR_Card` takes `inlist="true"` for this). So do controls Kodi sizes itself (buttons with auto width, the defaults in `Defaults.xml`, sliders, radio buttons).

## License

Moonrise is licensed under **GPL-2.0-or-later** – see [LICENSE.txt](LICENSE.txt).
The Fraunces and Figtree fonts are licensed under the SIL Open Font License (see `fonts/OFL-*.txt`).

The progress-ring textures (`media/moonrise/ring/`) are still loose PNGs next to `Textures.xbt`; Kodi reads them from the media folder until they are packed in with the next repack.

The rating marks as `moonrise/ratings/` in `media/Textures.xbt` come from [TinyPPI](https://github.com/CE-Repo/script.tinyppi) (`resources/web/ratings`, converted to one-colour PNGs that the skin tints in its accent).
IMDb, TMDB, Trakt, Letterboxd, Metacritic, Rotten Tomatoes (and its Popcornmeter) and MyAnimeList wear **those services' own logos**; no licence to them is held or granted, and their copyright and trademarks stay with their owners. The age ratings (FSK, MPA), Metacritic's users, Roger Ebert, the IMDb Top 250 and the awards (Academy Awards, Golden Globes, BAFTAs, Primetime Emmys) are simplified marks drawn for TinyPPI. All of them are used only to name the source of a rating or an age rating (nominative use); no affiliation with or endorsement by their owners is claimed.

# Moonrise

**A Kodi skin that knows what time it is.**

![Moonrise](fanart.png)

Moonrise is soft, rounded and calm. Its colours follow the day – warm evening colours by day with an accent of your choice, a dim deep blue at night – and Home suggests what fits right now: films that end before your bedtime, the next episode, or something long when it's raining outside.

## Features

### Time & mood
- **Automatic mood:** warm day colours from 6:00 to 22:00, a dim deep-blue night from 22:00 to 6:00. You can also pin one mood for the whole day.
- **Your own accent colour:** pick one in the colour picker (or type it as `RRGGBB`) and it tints the whole Day mood – backgrounds, cards, dialogs, lines, focus and glows. *Amber* is the default; Night keeps its blue.
- **Bedtime:** Home counts down to your bedtime, suggests films that end before it ("Fits tonight"), and the playback controls tell you when a film runs past it.
- **"Sleep after this":** put the system to sleep once the current title ends.

### Home
- **Spotlight** with auto-advance (interval configurable, 0 = off).
- **Weather row & rain:** when it rains or snows, Home suggests something long and a few still streaks lie over the background.
- **Context-aware rows:** continue watching, new episodes, newest films and albums, top rated & unwatched, and more.
- **Up to 18 custom rows:** add-on folders (e.g. JellyCon's *Continue Watching*), smart playlists, library nodes or favourites. Each row can show posters or landscape images. Add rows with *+ Add row*; removing one moves the rows below up. Home scrolls when there are more rows than fit on the screen.
- **Freely ordered main menu:** move, show or hide items, plus as many custom menu items as you like (add-ons, favourites, library folders), kept by Skin Variables. From the fifth item on, they scroll inside the menu bar.
- **Backdrop** (*Skin settings → Look*): *Colour*, *Blur* or *Off*.
  - *Blur* shows the focused title's fanart, blurred by TMDb Helper, under a veil in the mood's colour.
- **Borrowed colour:** the focused film's poster colour (read by TMDb Helper; fanart when there is no poster) tints the whole skin in both moods: backgrounds, cards, dialogs, lines, text tones, the accent and the glows behind the page. During playback the OSD follows the playing video's own poster. The last colour stays everywhere, settings included, and comes back after a restart.

### Info page
- Below the cast, from TMDb Helper: **directing & crew**, **the same film series**, **recommendations**, **similar titles**, **trailers & videos**, **images** and **reviews**. Each row can be hidden under *Skin settings → Info page*.
- Films and shows in these rows open their own info page, also when they are not in your library; Back returns to where you came from. Videos play with the YouTube add-on.
- **Ratings as shields** (as in TinyPPI, monochrome in the theme's accent): age rating, IMDb, TMDb, Metacritic, Rotten Tomatoes, Popcornmeter and more under the title, awards (Oscar, Golden Globe, BAFTA, Emmy) in the When-to-watch card – via TMDb Helper (*Use online ratings* + an OMDb key for most sources). The Video OSD and the fullscreen info show the same ratings under the plot (skin setting *In the player* under the ratings); the media flags sit as text at the start of the line under the title.
- **People:** OK on someone in the cast or crew – on the info page or in the Video OSD – opens their page: photo, age, birthday and place, biography, and rows with their films, TV shows and work behind the camera.
- **Show status** in the line above the title: "New episode tomorrow", "New episode on …", or whether a show continues, ended or was cancelled (TMDb Helper). The Home spotlight shows it in its corner chip.
- **More** on the info page, via TMDb Helper: *Play with…* (choose a player, also for titles outside the library), *Seasons* of a show outside the library, *Trakt & lists*, *Change artwork* and *Refresh details*.
- **Search** also finds films, TV shows and people on TMDb, below the library results.
- **Keyboard suggestions** while you type, with the optional AutoCompletion add-on (*Skin settings → Playback*; never for passwords).

### Artwork (TMDb Helper image functions)
- **Titles as text or clearlogo** (*Skin settings → Artwork*, text by default): Home spotlight, info page and the video library views show the logo, trimmed to its visible edges by TMDb Helper – which also finds one online when the library has none.
- **Title in the player** – its own switch for the Video OSD and the info during playback: text (default) or the playing title's clearlogo.
- **Watched in greyscale:** watched titles in the Home spotlight lose their colour (off by default).

### Also
- Custom fonts (Fraunces + Figtree), or Arial for wider script coverage.
- "Reduce motion": replaces zooms and slides with short fades.
- "Performance mode" (*Skin settings → Look*): for slow boxes such as CoreELEC devices – a plain backdrop (no Borrowed colour or Blur, and with them no image work in TMDb Helper), no rain, and reduced motion. Your own Backdrop and Reduce motion settings come back when you turn it off.
- Reworked dialogs, OSD, PVR/Live TV, music, search, subtitles and settings.
- Languages: English and German.

## Requirements

| Dependency | Version | |
|---|---|---|
| Kodi | 22 "Piers" or later | required |
| [script.skinvariables](https://github.com/jurialmunkey/script.skinvariables) | ≥ 2.3.15 | required |
| [plugin.video.themoviedb.helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper) | ≥ 6.22.7 | required |
| [script.embuary.helper](https://github.com/sualfred/script.embuary.helper) | ≥ 2.0.0 | optional |
| [plugin.program.autocompletion](https://github.com/phil65/plugin.program.autocompletion) | ≥ 2.0.0 | optional – keyboard suggestions |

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

- **Time & mood** – mood, accent colour, bedtime, weather row
- **Rows** – main menu, custom rows and custom menu items
- **Playback** – trailer button, watched indicators, OSD auto-hide
- **Artwork** – titles as text or clearlogo (library and player separately), watched in greyscale
- **Motion & reset** – reduce motion, reset all skin settings

## Project structure

```
1080i/       Skin XML (windows, includes, variables)
colors/      Colour definitions
fonts/       Fonts (Fraunces/Figtree, OFL)
language/    Translations (de_de, en_gb)
media/       Graphics, packed into Textures.xbt
playlists/   Smart playlists for Home
scripts/     Python helpers (accent colour, borrowed colour, Home service, menu order)
shortcuts/   Configuration for script.skinvariables
```

## Performance notes

- **TMDb cache:** ratings and trailers from TMDb Helper for the Home spotlight and the Video OSD are cached in memory and in `special://profile/addon_data/skin.moonrise/tmdbcache.json` (ratings 3 days, trailers 30 days, "nothing found" 12 hours). A title already seen starts no TMDb Helper call until its entry expires; a new one is fetched only once the spotlight has stood still for a moment. Delete the file to empty the cache.
- **Lazy person pages:** the rows *films*, *TV shows* and *behind the camera* on a person's page load their first 20 titles at once and the next 20 only when you scroll near the end (or press Right at the last title), instead of up to 15 pages per row on opening.
- **Lean TMDb Helper service:** Moonrise switches off (as Arctic Fuse does) the cast/crew/genre lists it never shows, pauses the service in its own dialogs and settings, and skips online ratings while they are hidden.
- **Home loads in two steps:** the spotlight and the first rows load first; Next Up and your own rows follow about a second after the spotlight is there (at once when you move down to the rows). Unused row slots and an empty custom menu load nothing at all.
- **Light Video OSD:** opening the OSD starts no add-on at once. The cast and the subtitle/audio lists load a second later, the crew rows only when you reach the cast, and the ratings of the playing video are fetched once per video, not on every opening.
- **Few, calm loops:** spotlight rotation, award counts, the cache and the dark-art check of the spotlight run in one Home script (`scripts/moonrise_home.py`); the info dialog and the video library share one script (`scripts/moonrise_studio.py`, which also applies the view remembered per add-on). Every loop looks about three times a second while something changes and once a second when nothing has for a few seconds; the bedtime clock once a minute (every 2 s during a video).
- **Packed textures:** all images ship in `media/Textures.xbt` (one compressed file instead of ~400 PNGs). To change an image, pack the edited image folder again with Kodi's TexturePacker (`kodi-TexturePacker -dupecheck -input <images> -output media/Textures.xbt`).

## License

Moonrise is licensed under **GPL-2.0-or-later** – see [LICENSE.txt](LICENSE.txt).
The Fraunces and Figtree fonts are licensed under the SIL Open Font License (see `fonts/OFL-*.txt`).

The rating marks as `moonrise/ratings/` in `media/Textures.xbt` come from [TinyPPI](https://github.com/CE-Repo/script.tinyppi) (`resources/web/ratings`, converted to one-colour PNGs that the skin tints in its accent).
IMDb, TMDB, Trakt, Letterboxd, Metacritic, Rotten Tomatoes (and its Popcornmeter) and MyAnimeList wear **those services' own logos**; no licence to them is held or granted, and their copyright and trademarks stay with their owners. The age ratings (FSK, MPA), Metacritic's users, Roger Ebert, the IMDb Top 250 and the awards (Academy Awards, Golden Globes, BAFTAs, Primetime Emmys) are simplified marks drawn for TinyPPI. All of them are used only to name the source of a rating or an age rating (nominative use); no affiliation with or endorsement by their owners is claimed.

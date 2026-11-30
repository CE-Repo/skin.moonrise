# Moonrise

**Eine Kodi-Skin, die weiß, wie spät es ist.**

![Moonrise](fanart.png)

Moonrise ist sanft, abgerundet und ruhig. Die Farben folgen dem Tag – warme Abendfarben am Tag mit frei wählbarer Akzentfarbe, ein gedämpftes Tiefblau in der Nacht – und die Startseite schlägt vor, was gerade passt: Filme, die vor deiner Schlafenszeit enden, die nächste Episode oder etwas Langes, wenn es draußen regnet.

## Funktionen

### Zeit & Stimmung
- **Automatische Stimmung:** Von 6 bis 22 Uhr warme Tagesfarben, von 22 bis 6 Uhr eine dunkle, tiefblaue Nacht. Alternativ lässt sich eine Stimmung fest einstellen.
- **Eigene Akzentfarbe:** Über den Farbwähler (oder als Hex-Wert `RRGGBB`) wird die gesamte Tagesstimmung eingefärbt – Hintergründe, Karten, Dialoge, Linien, Fokus und Glow. Standard ist *Amber*; die Nacht behält ihr Blau.
- **Schlafenszeit:** Die Startseite zählt bis zur eingestellten Schlafenszeit herunter, schlägt Filme vor, die vorher zu Ende sind („Fits tonight“), und die Wiedergabesteuerung zeigt an, wenn ein Film darüber hinausläuft.
- **„Sleep after this“:** Das System nach dem aktuellen Titel schlafen schicken.

### Startseite
- **Spotlight** mit automatischem Weiterblättern (Intervall einstellbar, 0 = aus).
- **Wetterzeile & Regen:** Bei Regen oder Schnee schlägt die Startseite etwas Langes vor, und ein paar langsame Regenstreifen ziehen über den Bildschirm.
- **Kontextbezogene Reihen:** Weiterschauen, neue Episoden, neueste Filme und Alben, bestbewertet & ungesehen u. v. m.
- **Bis zu sechs eigene Reihen:** Add-on-Ordner (z. B. *Continue Watching* von JellyCon), Smart-Playlists, Bibliotheksknoten oder Favoriten. Jede Reihe wahlweise mit Postern oder Landscape-Bildern.
- **Hauptmenü frei sortierbar:** Einträge verschieben, ein- und ausblenden, plus bis zu acht eigene Menüeinträge (Add-ons, Favoriten, Bibliotheksordner).
- **Borrowed colour:** Mit TMDb Helper glüht die Farbe des fokussierten Posters sanft hinter der Seite.

### Sonstiges
- Eigene Schriften (Fraunces + Figtree), alternativ Arial für eine breitere Zeichenabdeckung.
- „Reduce motion“: ersetzt Zooms, Slides und Regen durch kurze Überblendungen.
- Vollständig überarbeitete Dialoge, OSD, PVR/Live-TV, Musik, Suche, Untertitel und Einstellungen.
- Sprachen: Deutsch und Englisch.

## Voraussetzungen

| Abhängigkeit | Version | |
|---|---|---|
| Kodi | 21 „Omega“ oder neuer (`xbmc.gui` 5.17.0) | erforderlich |
| [script.skinvariables](https://github.com/jurialmunkey/script.skinvariables) | ≥ 2.1.21 | erforderlich |
| [plugin.video.themoviedb.helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper) | ≥ 4.0.0 | optional |
| [script.embuary.helper](https://github.com/sualfred/script.embuary.helper) | ≥ 2.0.0 | optional |

Für die Wetterfunktionen wird ein Wetter-Add-on benötigt, eingerichtet in Kodi unter **Einstellungen → Dienste → Wetter**. Ohne Wetter-Add-on lässt Moonrise das Wetter einfach weg.

## Installation

1. Repository als ZIP herunterladen (**Code → Download ZIP**) oder klonen:
   ```bash
   git clone https://github.com/CE-Repo/skin.moonrise.git
   ```
2. Den Ordner in `skin.moonrise` umbenennen (falls nötig) und wieder als ZIP packen, sodass das ZIP genau einen Ordner `skin.moonrise/` enthält.
3. In Kodi: **Einstellungen → Add-ons → Aus ZIP-Datei installieren** und die ZIP-Datei auswählen. Fehlende Abhängigkeiten werden aus dem offiziellen Kodi-Repository nachinstalliert.
4. Unter **Einstellungen → Oberfläche → Skin** „Moonrise“ auswählen.

> Hinweis: Für die Installation aus ZIP-Dateien muss in Kodi unter **Einstellungen → System → Add-ons** die Option **Unbekannte Quellen** aktiviert sein.

## Einstellungen

Die Skin-Einstellungen erreichst du über das Zahnrad im Hauptmenü → **Moonrise settings**:

- **Time & mood** – Stimmung, Akzentfarbe, Schlafenszeit, Wetterzeile
- **Rows** – Hauptmenü, eigene Reihen und Menüeinträge
- **Playback** – Trailer-Button, Gesehen-Markierungen, Ausblendzeit der Wiedergabesteuerung
- **Motion & reset** – Bewegungen reduzieren, alle Skin-Einstellungen zurücksetzen

## Projektstruktur

```
1080i/       Skin-XML (Fenster, Includes, Variablen)
colors/      Farbdefinitionen
fonts/       Schriften (Fraunces/Figtree, OFL)
language/    Übersetzungen (de_de, en_gb)
media/       Grafiken
playlists/   Smart-Playlists für die Startseite
scripts/     Python-Helfer (Akzentfarbe, Spotlight, Menü-Reihenfolge)
shortcuts/   Konfiguration für script.skinvariables
```

## Lizenz

Moonrise steht unter der **GPL-2.0-or-later** – siehe [LICENSE.txt](LICENSE.txt).
Die Schriften Fraunces und Figtree stehen unter der SIL Open Font License (siehe `fonts/OFL-*.txt`).

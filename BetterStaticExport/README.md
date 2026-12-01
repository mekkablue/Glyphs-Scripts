# Better Static Export

Plug-in for Glyphs 3 and 4. Post-processes statically exported fonts (OTF, TTF, WOFF, WOFF2) and fixes name IDs 1 and 2 (RIBBI) based on name IDs 16 and 17. The counterpart to [Better VF Export](https://github.com/mekkablue/BetterVFExport) for static instances.

## What it does

After each static export, the plug-in opens the exported font files and rebuilds the legacy RIBBI names from the typographic names:

* Name ID 16 (Typographic Family Name) and 17 (Typographic Subfamily Name) are the source of truth.
* Name ID 2 (Subfamily Name) becomes one of `Regular`, `Italic`, `Bold` or `Bold Italic`.
* Name ID 1 (Family Name) becomes the typographic family name plus every style word that does not fit into RIBBI.

| ID 16 | ID 17 | → ID 1 | → ID 2 |
|---|---|---|---|
| Family | Regular | Family | Regular |
| Family | Italic | Family | Italic |
| Family | Regular Italic | Family | Italic |
| Family | Bold Italic | Family | Bold Italic |
| Family | Medium Italic | Family Medium | Italic |
| Family | Semibold | Family Semibold | Regular |
| Family | Extra Bold | Family Extra Bold | Regular |
| Family | Condensed Bold | Family Condensed | Bold |
| Family | Light Oblique | Family Light | Italic |

Details:

* Every platform and language that has both name IDs 16 and 17 is handled on its own (Windows and Macintosh, localized names too).
* If a platform has no name IDs 16 and 17, name IDs 1 and 2 are derived from the full name (ID 4) the same way: everything that is not RIBBI (`Bold`, `Italic`, `Oblique`, `Regular`) stays in ID 1, the rest goes into ID 2. A full name like `Family Medium Oblique` gives `Family Medium` and `Italic`. Caveat: this looks at all words of the full name, so a family name that itself contains `Bold` or `Italic` is misread.
* `Bold` only counts as Bold if it is not part of another weight name, i.e., `Semi Bold`, `Demi Bold`, `Extra Bold`, `Ultra Bold` and `Super Bold` stay in name ID 1.
* `Oblique` is converted to `Italic` in name IDs 1 and 2, because RIBBI has no Oblique: it never stays in ID 1, and ID 2 says `Italic`.
* Name IDs 16 and 17 are never touched.
* A font is only saved if something actually changed, so exporting again is harmless.

The plug-in also compares the `OS/2` `fsSelection` bits (italic, bold, regular) and the `head` `macStyle` bits (italic, bold) with the resulting name ID 2 and warns in the Macro Window if they disagree. It does not change them. A warning usually means the style linking of the instance in *Font Info > Exports* is not set up the way the style name suggests.

Variable font exports are ignored. Use Better VF Export for those.

## Installation

1. Open *Window > Plugin Manager* and install the *Better Static Export* plug-in. It requires the installation of the *Python* and *FontTools* modules. (Or copy `BetterStaticExport.glyphsPlugin` into `~/Library/Application Support/Glyphs 3/Plugins/` or the `Glyphs 4` equivalent.)
2. Restart Glyphs.

After the restart you should see a note at the bottom of your *File* menu that confirms that Better Static Export is active.

## Usage

Export as usual with *File > Export > OTF/TTF.* There is nothing to configure. The report appears in the Macro Window, which the plug-in opens only if a file could not be processed.

## Requirements

The plugin works in Glyphs 4, and in Glyphs 3.3 or later.

## License

Copyright 2025 Rainer Erich Scheichelbauer (@mekkablue).

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

See the License file included in this repository for further details.

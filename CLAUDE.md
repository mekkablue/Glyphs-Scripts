# mekkablue Glyphs Scripts

Python scripts for the [Glyphs font editor](http://glyphsapp.com/). Scripts run inside Glyphs.app via its Python runtime (Python 3, PyObjC).

## Project Structure

- Each subfolder contains standalone `.py` scripts grouped by topic (~370 scripts total across 25+ categories).
- `__init__.py` — shared `mekkaObject` base class and utility functions (clipboard, wildcard matching, etc.).
- `geometry.py` — math/geometry helpers (transforms, italicization, intersections, etc.).
- `pyproject.toml` — black/flake8 config (line length: 120).
- `.style.yapf` — yapf formatting config (tabs, column limit 180).
- `.flake8` — flake8 ignore rules (W191, E501, E722, W503, E741, F841, E265, E225).

### Script Categories

| Folder | Topic |
|---|---|
| `Anchors/` | Anchor management & positioning (29 scripts) |
| `App/` | Application-level utilities, navigation (10 scripts) |
| `Build Glyphs/` | Font build utilities (18 scripts) |
| `Color Fonts/` | COLR/CBDT color font handling (4 scripts) |
| `Compare Frontmost Fonts/` | Multi-font comparison (4 scripts) |
| `Components/` | Component generation, alignment, flattening (13 scripts) |
| `Features/` | OpenType feature code generation (15 scripts) |
| `Font Info/` | Font metadata handling (8 scripts) |
| `Glyph Names, Notes and Unicode/` | Naming & Unicode assignment (12 scripts) |
| `Guides/` | Guide management (2 scripts) |
| `Hinting/` | TrueType hinting utilities (6 scripts) |
| `Images/` | Image/bitmap handling (7 scripts) |
| `Interpolation/` | Variable font, brace layers, axis manipulation (19 scripts) |
| `Kerning/` | Kerning analysis & manipulation (21 scripts) |
| `Paths/` | Path/contour operations (21 scripts) |
| `Pixelfonts/` | Bitmap font utilities (4 scripts) |
| `Post Production/` | Build finishing tasks (11 scripts) |
| `Smallcaps/` | Smallcaps generation (6 scripts) |
| `Spacing/` | Metric & spacing tools (10 scripts) |
| `Test/` | Testing & QA helpers (7 scripts) |

Some subfolders contain helper modules (not scripts), e.g., `Interpolation/axisMethods.py` for axis value lookups.

## README.md

Every script has one entry in the section of its folder, in alphabetical order: `* **Script Name:** Description.`

- **Keep it short:** one or two sentences, ideally under 200 characters. Say what the script does and when to use it,
  not how.
- **Leave out** lists of glyph names, options, checkboxes, sliders and implementation details. Tooltips and the
  script’s `__doc__` carry those.
- **Mention only what sets the script apart:** its scope, requirements (Glyphs 4, FontTools), the scripts it replaces,
  a video link.
- When you add or change a script, update its entry, and do not let it grow.

## Script File Header

Every new script begins like this:

```python
# MenuTitle: My Script Name
__doc__ = """
Short description of what the script does.
"""
```

- `# MenuTitle:` **must be the very first line** of every script.
- `__doc__` follows directly.
- **Do not** add `# -*- coding: utf-8 -*-` or `from __future__ import division, print_function, unicode_literals`.
  In Python 3 they do nothing (UTF-8 source and these behaviors are the default).
- **Scripts that clearly require Glyphs 3 or later** (including everything for Glyphs 4, like the HOI scripts): these
  lines are forbidden. Remove them if you find them. A script is clearly Glyphs 3+ if it cannot run on Python 2
  anyway: it uses f-strings, annotations or zero-argument `super()`; it imports from `mekkablue` (whose `__init__.py`
  uses f-strings and annotations); or it states that it requires Glyphs 3 or later.
- **Other scripts**: leave existing lines alone unless the script is clearly Glyphs 3+. Keep them only where they make
  sense for Glyphs 2 (Python 2), and do not add them to a script that has none. A `Glyphs.versionNumber < 3` branch
  means Glyphs 2 is still supported.

## Code Conventions

- **Tabs**, not spaces, for indentation (PyObjC convention — underscores have special meaning in PyObjC).
- **camelCase** for all variables and function names (not `under_score`).
- Descriptive names: `points` not `p`; `layers` not `layerList` or `listOfLayers`.
- Max line length: 120 (flake8/black), 180 (yapf).

## Import Order

```python
# Standard library
from itertools import product
from copy import copy

# Vanilla UI toolkit
import vanilla

# mekkablue shared module
from mekkablue import mekkaObject

# GlyphsApp core
from GlyphsApp import Glyphs, GSFont, GSLayer

# PyObjC frameworks
from AppKit import NSFont, NSAffineTransform
from Foundation import NSPoint
```

## Script Structures

### Simple scripts (no GUI)

```python
# MenuTitle: My Simple Script
__doc__ = """Description."""

from GlyphsApp import Glyphs

font = Glyphs.font
if font:
	# do work directly at module level
	pass
```

A script body runs at module level, not inside a function, so `return` is a `SyntaxError`
(`'return' outside function`) and the script does not run at all — not even on the code paths
before it. Bail out with an `if` block, as above, and keep `return` for functions and methods.

### GUI scripts — subclass `mekkaObject`

```python
# MenuTitle: My GUI Script
__doc__ = """Description."""

import vanilla
from AppKit import NSLayoutConstraintOrientationVertical, NSLayoutPriorityWindowSizeStayPut
from mekkablue import mekkaObject, makeWindowResizable


class MyScript(mekkaObject):
	prefDict = {
		"someOption": True,
		"someValue": 0,
	}

	def __init__(self):
		windowWidth = 330
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		# no minSize/maxSize: vanilla's frame sizes fight Auto Layout. A window with stretchable
		# fields is made resizable with makeWindowResizable() instead, see “Resizing” below
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),
			"My Script",
			autosaveName=self.domain("mainwindow"),  # persists window position
		)

		# UI elements:
		inset = 15

		self.w.myCheckbox = vanilla.CheckBox("auto", "Do the thing", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.myCheckbox.setToolTip("Tooltip explaining what this does.")

		self.w.runButton = vanilla.Button("auto", "Run", callback=self.run)
		self.w.setDefaultButton(self.w.runButton)

		# checkboxes and square buttons stretch vertically by default; with everything
		# hugging, the window ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[myCheckbox]-(>=inset)-|",
				"H:|-(>=inset)-[runButton(>=70)]-inset-|",
				"V:|-gap-[myCheckbox]-inset-[runButton]-inset-|",
			],
			metrics={"inset": inset, "gap": 8},
		)

		# horizontally resizable, because the window has a stretchable field (see “Resizing”)
		makeWindowResizable(self.w)

		self.LoadPreferences()
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		# enable/disable dependent elements based on current pref values
		self.w.myCheckbox.enable(onOff=True)

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)

	def run(self, sender):
		# main action
		font = Glyphs.font
		if not font:
			return
		print("Report for My Script\n")
		# ... do work ...
		Glyphs.showNotification("My Script", "Done! Details in Macro Window.")


MyScript()
```

## `mekkaObject` API Reference

| Method | Description |
|---|---|
| `self.domain(prefName)` | Returns `"com.mekkablue.ClassName.prefName"` — the full Glyphs.defaults key |
| `self.pref(name)` | Reads preference; falls back to `prefDict` default |
| `self.prefBool(name)` | Reads preference as `bool` via NSUserDefaults |
| `self.prefInt(name)` | Reads preference as `int` via NSUserDefaults |
| `self.prefFloat(name)` | Reads preference as `float` via NSUserDefaults |
| `self.setPref(name, value)` | Writes value to `Glyphs.defaults` |
| `self.uiElement(name)` | Returns UI element for a given pref name (supports dot notation for nested elements) |
| `self.LoadPreferences()` | Populates all UI elements from prefs; calls `updateUI()` if defined |
| `self.SavePreferences(sender)` | Saves all UI element values to prefs; calls `updateUI()` if defined |
| `self.setStatus(text)` | Sets the status line (`self.w.status`, or `self.w.statusText`) and redraws it at once, so it shows while the script is busy. Call it for every glyph or master, see “Status line conventions” |
| `self.resizeWindowToMinimum()` | Clamps the window to `contentMinSize`/`contentMaxSize`, per axis. `LoadPreferences()` wraps `open()` so it runs once the autosaved frame is restored. A no-op for windows without content size limits. Use `makeWindowResizable()` (see “Resizing”); for windows created with vanilla's `minSize`/`maxSize` it currently shrinks the window by the title bar height, because vanilla stores those as frame sizes while this compares content sizes |

Both `LoadPreferences()` and `SavePreferences()` automatically call `self.updateUI()` if that method exists — use `updateUI()` to cascade enable/disable state across dependent UI elements.

## Vanilla UI Elements

Common components and how to use them:

Pass `"auto"` instead of a `posSize` tuple and place them with rules (see below):

```python
self.w.label    = vanilla.TextBox("auto", "Label:", sizeStyle="small", selectable=True)
self.w.field    = vanilla.EditText("auto", "default", callback=self.SavePreferences, sizeStyle="small")
self.w.field.setToolTip("Tooltip for the field.")

self.w.check    = vanilla.CheckBox("auto", "Option", value=True, callback=self.SavePreferences, sizeStyle="small")
self.w.check.setToolTip("Tooltip for the checkbox.")

self.w.popup    = vanilla.PopUpButton("auto", ["A", "B"], callback=self.SavePreferences, sizeStyle="small")
self.w.combo    = vanilla.ComboBox("auto", ["A", "B"], callback=self.SavePreferences, sizeStyle="small")
self.w.combo.setToolTip("Tooltip.")
self.w.combo.getNSComboBox().setNumberOfVisibleItems_(20)
self.w.combo.getNSComboBox().setFont_(NSFont.userFixedPitchFontOfSize_(11))

self.w.editor   = vanilla.TextEditor("auto", "", callback=self.SavePreferences)  # give it a height in the rules
self.w.editor.setToolTip("Multi-line field.")

self.w.divider  = vanilla.HorizontalLine("auto")  # needs an explicit height, e.g. [divider(1)]
self.w.bar      = vanilla.ProgressBar("auto")
self.w.status   = vanilla.TextBox("auto", "", sizeStyle="small")
```

### Integer fields — always stepping fields

**Every new integer field is a stepping field**, so arrow keys (and Shift/Option modifiers) step the value as in
Glyphs’ own numeric fields. Use `SteppingEditText` from `mekkablue` (it wraps Glyphs’ `GSSteppingTextField`) and limit
the input with a formatter passed as `formatter=`. Do not copy the class or the formatter code into the script:

```python
from mekkablue import mekkaObject, SteppingEditText, integerFormatter

# in __init__:
self.w.threshold = SteppingEditText("auto", "30", callback=self.SavePreferences, sizeStyle="small", formatter=integerFormatter(0, 100))
```

`integerFormatter(minimum=None, maximum=None)` accepts whole numbers only; `decimalFormatter(minimum=None, maximum=None,
fractionDigits=None)` also accepts decimals; both are shortcuts for `numberFormatter()`. The formatter enforces the
range, including while stepping. **Do not** write your own callback that checks the value and resets it (e.g., “below 0
→ set 0”); use the formatter’s range instead, and let `SavePreferences` be the callback. With a formatter, `get()` and
the stored pref are numbers, not strings: read them with `self.prefInt()` or `self.prefFloat()`.

### Tooltips

**Every UI element gets a concise tooltip** — checkboxes, fields, popups, combo boxes, buttons, lists, text editors,
and the status line if it predicts or reports something. One short sentence (or two) on what the control does and,
where it is not obvious, what value it expects. Do not repeat the label word for word. A label and its field share one
tooltip (see below), and purely decorative elements (dividers, progress bars, the description text) need none.

**Keep tooltips short: aim for about 130 characters, and stay under 200.** The model is the tooltip of the Overshoot
field in Build Math Operators (133 characters): “Overshoot of the dots in ÷: each dot is as wide as the stroke plus
twice this value, so the circles do not look smaller than the bar.” Say what the control does and what its range or
unit means, nothing more. Long tooltips (up to a short paragraph) are only for a control that is technically complex
and central to the script, like the distribution in Insert Instances. When in doubt, cut.

Use vanilla's `.setToolTip()` directly on the element — this is the preferred modern approach:

```python
self.w.myCheckbox.setToolTip("Explanation of what this does.")
self.w.myField.setToolTip("Explanation of what this does.")
```

**Exception — `vanilla.List`**: vanilla's `setToolTip()` sets the tooltip on the enclosing `NSScrollView`, not the inner `NSTableView`. For `List` widgets, use the direct PyObjC call:

```python
self.w.myList.getNSTableView().setToolTip_("Tooltip on the table view.")
```

### Window layout — use Auto Layout

**Every new UI script is built with `vanilla` and Auto Layout.** Create every control with `"auto"` instead of a
`posSize` tuple and place them with `addAutoPosSizeRules()`. No hand-computed frames, no running `linePos`, no
`minSize`/`maxSize`, no other UI toolkit. Reworking an existing window follows the same rules.

Do **not** compute `posSize` frames by hand. Vanilla's frame-based layout inflates a control's
`posSize` by its `frameAdjustments` — for a push button `(-6, -8, 12, 12)`, hardcoded for the
classic Aqua bezel. On macOS 26 and later, buttons no longer draw that way, so hardcoded rows
overlap each other and sit too close to the window edge.

Create every control with `"auto"` and place them with Visual Format Language rules. Auto Layout
positions *alignment rects* and takes each control's intrinsic content size, so the layout fits
whatever the running macOS draws, and the insets and gaps are the distances actually seen:

```python
self.w.addAutoPosSizeRules(
	[
		"H:|-inset-[descriptionText]-inset-|",
		"H:|-inset-[label]-gap-[field]-inset-|",
		"H:|-inset-[optionA]-gap-[optionB]-(>=inset)-|",
		"H:|-(>=inset)-[uncheckAllButton(>=70)]-gap-[checkAllButton(>=70)]-gap-[runButton(>=70)]-inset-|",
		"V:|-gap-[descriptionText]-row-[field]-row-[optionA]-inset-[runButton]-inset-|",
		"V:[uncheckAllButton]-inset-|",
		"V:[checkAllButton]-inset-|",
		{"view1": self.w.label, "attribute1": "centerY", "view2": self.w.field, "attribute2": "centerY"},
	],
	metrics={"inset": 15, "gap": 8, "row": 6},
)
```

- View names in the rules are the `self.w.<name>` attribute names. Rules may also be dicts
  (`view1`/`attribute1`/`relation`/`view2`/`attribute2`), which is the only way to express
  `centerY` alignment or an equal width between two controls.
- `(>=70)` keeps short button titles from shrinking below the usual push-button width.
- Guard a right-aligned row with a leading `|-(>=inset)-`, otherwise the chain can run off the
  left edge when the window is narrow.
- Put a label on the same baseline as its field with a `centerY` rule, not a `+2` offset.
- `HorizontalLine` has no intrinsic height — give it one in the rule: `[divider(1)]`.
- Write one vertical chain per column; equal row heights keep the rows aligned.

**Columns.** Give the cells of a grid one shared width, measured against a single reference
control, so the columns line up without a hardcoded column offset:

```python
columnRules = [
	{"view1": cell, "attribute1": "width", "view2": gridCheckBoxes[0], "attribute2": "width"}
	for cell in gridCheckBoxes[1:]
]
```

**Labels in front of fields.** When several rows start with a label (`Script`, `Speed`, `Left Category`, …),
**right-align the label text and give all labels the same width.** The labels then end at one x-position, the fields
start at one x-position, and neither depends on how long a label text is. Measure every label against the one with
the longest text:

```python
labelNames = ("textScript", "textSpeed", "text_popupLeftCat", "text_excludeSuffixes")
widestLabel = "text_excludeSuffixes"  # the label with the longest text

for labelName in labelNames:
	nsLabel = getattr(self.w, labelName).getNSTextField()
	nsLabel.setAlignment_(NSTextAlignmentRight)
	nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
	nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

widthRules = [
	{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
	for labelName in labelNames if labelName != widestLabel
]
# then: "H:|-inset-[label]-gap-[field]-inset-|" per row, a centerY rule per label,
# and `+ widthRules` appended to the rules list
```

Rules for rows with a label, learned from converting `Kerning/KernCrasher.py`:

- **One view per row in the vertical chain.** Put the control with the intrinsic height (popup, combo box, edit
  field) into the `V:` rule, and tie every other view of that row to it with a `centerY` dict rule. Listing all
  controls of a row in the `V:` chain would stack them.
- **A row can hold several controls.** Chain them horizontally, e.g.
  `[textScript]-gap-[popupScript(>=110)]-gap-[updateScriptsButton]-gap-[textDistance]-gap-[minDistance(50)]-inset-|`.
  Give a flexible control a minimum width and a small numeric field a fixed one. End a short row with
  `-(>=inset)-|`; end a row whose field should stretch with `-inset-|`.
- **Controls in different rows that should look alike get an equal-width rule** (`popupSpeed` = `popupScript`).
- **Name the spacing.** Use metrics (`row`, `headlineGap`, `barGap`) for the gaps between sections instead of
  scattering numbers through the chain. A stack of checkboxes sits tighter than rows of fields: a `checkRow` metric of 5 between checkboxes, against 6 for `row`.
- **Checkboxes in a stack are equidistant.** Chain the checkboxes themselves in the `V:` rule with one shared gap,
  and never the popup, stepping field or refresh button that follows one of them. Tie such a follower to its
  checkbox with a `centerY` rule. Where only some checkboxes have a follower (mixed content), find common ground and
  still keep the distance equal: choose the shared gap so the tallest follower still clears its neighbors, e.g. a
  `stackRow` metric of 8 for the whole stack instead of `checkRow` 5, and use it between *all* checkboxes of that
  stack, with or without follower. Chaining the followers instead gives rows of unequal pitch.
- **Checkboxes with a follower hug their text, the follower stretches.** Give those checkboxes an equal-width rule,
  set their horizontal hugging to `NSLayoutPriorityDefaultHigh` (`getNSButton()`), and the popups or fields behind
  them `NSLayoutPriorityDefaultLow` (`getNSPopUpButton()`, `getNSTextField()`). The followers then start right after
  the longest checkbox title and run to the right edge, instead of leaving a gap behind the checkbox.
- **Window width:** all labels take the width of the widest one, so make `windowWidth` large enough for that label
  plus a usable field (KernCrasher grew from 410 to 470).
- **`ProgressBar` needs a height in the rule:** `[bar(16)]`.
- **Bottom buttons:** the main chain ends with `[runButton]-inset-|`. A second button in that row gets its own
  `"V:[nextButton]-inset-|"` and joins the row horizontally: `|-(>=inset)-[nextButton(>=70)]-gap-[runButton(>=70)]-inset-|`.
- **Drop the old resize code:** remove `windowHeightResize`, `minSize` and `maxSize`, and re-add resizing as
  described under “Resizing”. Say “stores last window position and width” next to `autosaveName` if the
  window is resizable, “stores last window position” if it is not.
- **Give the label and its field the same tooltip** (one `tooltipText` variable, set on both).
- **Example input as a placeholder:** `field.getNSTextField().setPlaceholderString_("200:300, 400:370")`.
- **Secondary info text** takes a semantic color, `NSColor.tertiaryLabelColor()`, never hard-coded RGBA, so it
  survives dark mode.

**Hugging and compression.** A label next to a flexible control should hug its text, so the
field or popup takes the leftover width. Where two labels share a width, also make them resist
compression, otherwise the pair settles below the wider intrinsic width and wraps:

```python
nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
```

Keep labels on one line. A block that has to wrap needs a fixed height in the rules plus a
lowered horizontal compression resistance, so it takes the width it is given instead of
demanding one long line.

### Letting Auto Layout size the window

Pass **no** `minSize`/`maxSize` to vanilla. (To make the window wider or narrower, see “Resizing”
below; it is done on the `NSWindow`, not through vanilla.) Vanilla adds `NSResizableWindowMask` only when one of them is
given, and only then calls `setMinSize_`/`setMaxSize_` — which take *frame* sizes, while
`getPosSize()` and `resizeWindowToMinimum()` work in *content* sizes, so the title bar gets
counted twice and the window opens shorter than declared. Without them the window stays
fixed-size, `resizeWindowToMinimum()` becomes a no-op, and AppKit restores only the position
from the autosaved frame, not the size. Windows made resizable with `makeWindowResizable()` (see “Resizing”) are different: they
carry `contentMinSize`/`contentMaxSize` in content sizes, so `resizeWindowToMinimum()` clamps them correctly.

For the window to take its height from the content, two things must hold:

1. **No flexible gap in the vertical chain.** A `-(>=row)-` absorbs any surplus, so the layout
   has a minimum but no maximum and the window never shrinks.
2. **Every control hugs vertically** at `NSLayoutPriorityWindowSizeStayPut` (500) — the level at
   which a constraint starts outranking “keep the window size”. `TextBox`, `Button`, `EditText`,
   `PopUpButton` and `HorizontalLine` already default to 750, but `CheckBox` and `SquareButton`
   default to 250 and stretch:

```python
for view in self.w.getNSWindow().contentView().subviews():
	view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)
```

`windowHeight` is then only a starting value — AppKit grows the window when the content needs
more and shrinks it when it needs less. Use `1`, not `0`: vanilla treats a zero height specially
and the window comes out full-screen tall. Widths are still taken from `windowWidth`; hugging
horizontally at the same level would shrink each window to its widest row and collapse the
labels that are meant to stretch across the full width.

### Resizing

**Horizontal resizing is a priority.** Every window with a control that can usefully stretch — an `EditText`,
`ComboBox`, `PopUpButton`, `TextEditor` or `List`, or a long status line — is resizable horizontally, so long
glyph names, suffix lists, feature code and the like stay readable. A window with only checkboxes and buttons may stay
fixed-size.

**Vertical resizing:** if the window has a text area or list that can stretch — a `TextEditor` or a `List`, as in
Style Renamer (preview) or Find in Features (result) — it is resizable vertically too (`vertical=True`), and the
stretching control takes the extra height. Give that control a lower vertical hugging priority than the rest, so
the other controls keep their height. If there is no such control, the height stays what the content needs, because
extra height would only add empty space.

Never pass `minSize`/`maxSize` to vanilla. Call `makeWindowResizable()` from `mekkablue` after the rules are added and
before `LoadPreferences()` and `open()`. It sets the limits on the `NSWindow` in content sizes:

```python
from mekkablue import mekkaObject, makeWindowResizable

makeWindowResizable(self.w)  # width only: the height stays what the content needs
makeWindowResizable(self.w, vertical=True)  # width and height: the window has a stretchable TextEditor or List
makeWindowResizable(self.w, vertical=True, minSize=(250, 150))  # smaller than the starting size
makeWindowResizable(self.w, fitWidth=True)  # minimum width: the narrowest at which every row fits; grows if narrower
makeWindowResizable(self.w, vertical=True, horizontal=False)  # height only
```

The smallest size is the size the window is created with (`minSize` overrides it), so choose `windowWidth` — and, for
`vertical=True`, `windowHeight` — large enough for the widest row and the smallest useful editor. The largest size is
`maxSize`, 2000 × 2000 by default. Do not limit a window to a few pixels more than its starting size. The rules must
let the right controls take the extra width:

- **Stretching controls run to the right edge:** end their row with `-inset-|`, not `-(>=inset)-|`, and do not give
  them a fixed width. A fixed-width numeric field, a checkbox or a button stays `(50)`, `(>=70)` and so on and ends
  its row with `-(>=inset)-|`.
- **Hugging decides who stretches.** The control that should stretch gets a *lower* horizontal hugging priority
  (`NSLayoutPriorityDefaultLow`) than its neighbors; labels, buttons and fixed-width fields get `DefaultHigh`. Without
  this, AppKit may stretch the wrong one. A push button next to a status line is the usual victim: it stretches across
  the row and leaves the status line no room. Set the status line to `DefaultLow` hugging and compression
  resistance, and the button to `DefaultHigh` hugging and `Required` compression resistance, so the status line takes
  the leftover width and the button stays as wide as its title needs.
- **A button in a row with other elements never stretches.** Whatever else is in the row (status line, field, popup,
  slider), give each of its buttons horizontal hugging `NSLayoutPriorityDefaultHigh` and compression resistance
  `NSLayoutPriorityRequired` (`getNSButton()`), so that the other element takes the leftover width. Without this, a
  push button (default hugging 250) loses against a label (251) and fills the row. Only a button that is alone in its
  row, a pair of equal-width buttons that deliberately fill the row, or buttons that deliberately share one size (like
  the column of action buttons in `Color Fonts/CPAL Manager.py`) may stretch.
- **Equal-width columns scale along:** cells tied with `width` rules grow together, which is what you want.
- **Wrapping text** needs the fixed height and lowered compression resistance described above, otherwise its
  intrinsic one-line width becomes the minimum width.

**Window jumps up or down on the first resize.** A window with a fixed height (`makeWindowResizable()` without
`vertical=True`) stores the content height as `contentMinSize`/`contentMaxSize` when it is called, which is before the
window is open and laid out. The frame is autosaved too, so after the layout changed (or if the measured height was
slightly off) the restored height differs from those limits. On the first horizontal resize AppKit snaps the window to
the limits, and since the frame origin is at the bottom left, the top edge moves. Fix (seen in
`Build Glyphs/Build Arrows.py`): right after `self.w.open()`, call a method that sets the window to the height the
content needs, keeping its top edge, and resets the height limits to that value, keeping the widths:

```python
def fitHeightKeepingTop(self):
	nsWindow = self.w.getNSWindow()
	fittingHeight = nsWindow.contentView().fittingSize().height
	frame = nsWindow.frame()
	delta = fittingHeight - nsWindow.contentRectForFrameRect_(frame).size.height
	if abs(delta) > 0.5:
		frame.origin.y -= delta  # the top edge stays where it is
		frame.size.height += delta
		nsWindow.setFrame_display_(frame, True)
	minSize, maxSize = nsWindow.contentMinSize(), nsWindow.contentMaxSize()
	nsWindow.setContentMinSize_((minSize.width, fittingHeight))
	nsWindow.setContentMaxSize_((maxSize.width, fittingHeight))
```

Only the second half (resetting the limits) was verified to be what cured the jump; keep both. This belongs in
`makeWindowResizable()` or `mekkaObject` once it is confirmed in a second script.

### Frame-based layout

No script places controls with `posSize` tuples and a running `linePos` any more. If you meet one (an old script, or
one contributed from elsewhere), convert the window to Auto Layout as described above; do not extend it.

## Shared Utility Functions (`__init__.py`)

| Function | Description |
|---|---|
| `getClipboard(verbose=False)` | Returns plain-text clipboard contents, or `None` |
| `setClipboard(text, verbose=False)` | Sets clipboard to text; returns `True` on success |
| `match(first, second)` | Wildcard matching supporting `*` and `?` |
| `camelCaseSplit(string)` | Splits a camelCase string into a list of words |
| `reportTimeInNaturalLanguage(seconds)` | Formats a duration as a readable string (e.g., `"2:34 minutes"`) |
| `newLineControlLayer()` | Returns a newline `GSControlLayer` for `tab.layers`; use instead of `GSControlLayer.newline()`, which raises a `TypeError` in some Glyphs versions |
| `newGlyphWithName(glyphName)` | Returns a new `GSGlyph` with that name; use instead of `GSGlyph(glyphName)`, which raises a `TypeError` in some Glyphs versions |
| `guidesOf(layerOrMaster)` | Returns the guides of a `GSLayer` or `GSFontMaster`; use instead of `.guideLines`, which is gone in Glyphs 4, or `.guides`, which does not exist in Glyphs 2 |
| `clearGuides(layerOrMaster)` | Deletes all guides of a `GSLayer` or `GSFontMaster`, Glyphs 2/3/4 compatible |
| `setGuides(layerOrMaster, guides)` | Sets the guides of a `GSLayer` or `GSFontMaster` to a list, e.g. to remove single guides or put them back; Glyphs 2/3/4 compatible |
| `layerGroupsOf(glyph)` | Returns the interpolation-compatible layer ID groups of a `GSGlyph` as tuples; use instead of `layerGroups_masters_error_()`, which groups by instances — not the default in Glyphs 3/4 — and instead of `glyph.layerGroups()`, which does not exist in Glyphs 3.1 |
| `newAnchorWithName(anchorName, position=None)` | Returns a new `GSAnchor`; use instead of `GSAnchor(name, position)` (raises a `TypeError` in Glyphs 4) or `GSAnchor.alloc().initWithName_position_()` (missing in Glyphs 3) |
| `scopeChoices(withMasters=False, warn=())` | Entries of a scope popup: selected glyphs / all glyphs in frontmost font / all glyphs in all open fonts, or, with `withMasters=True`, current or all masters of selected glyphs, current or all masters of all glyphs in frontmost font, all masters of all glyphs in all open fonts. `warn` is a tuple of entry indexes that get a ⚠️ |
| `scopeFlags(scopeIndex, withMasters=False)` | Translates the index of such a popup into `(allFonts, allGlyphs, allMasters)` booleans |
| `fontsInScope(allFonts)`, `glyphsInScope(font, allGlyphs)` | The fonts and the glyphs (selected ones only once each) of the scope |
| `fontFileName(font, fullPath=False)` | File name (or full path) of a `GSFont` for reports; `f"{font.familyName} (unsaved)"` if the font has no file. Use instead of hand-written `filepath` checks |
| `makeWindowResizable(window, vertical=False, minSize=None, maxSize=(2000, 2000), horizontal=True, fitWidth=False)` | Makes a vanilla window resizable with limits in content sizes, width only or, with `vertical=True`, height too (`horizontal=False` for vertical only); use instead of vanilla's `minSize`/`maxSize`, see “Resizing” |
| `numberFormatter(minimum, maximum, integersOnly, fractionDigits)`, `integerFormatter(minimum, maximum)`, `decimalFormatter(minimum, maximum, fractionDigits)` | `NSNumberFormatter` for numeric fields |
| `SteppingEditText` | `vanilla.EditText` with arrow-key stepping, see “Integer fields” |
| `updatedCode(oldCode, beginSig, endSig, newCode)` | Replaces text in `oldCode`, but only between the two signatures |
| `createOTFeature(featureName, featureCode, targetFont, codeSig, createSeparateEntry, prefix, appendCode, ignoreAutomatic, compileFeatures=True)` | Creates or updates an OT feature, keeping the code between `# BEGIN`/`# END` signature comments, then runs `font.compileFeatures()`; returns a status message. When adding several features in a row, pass `compileFeatures=False` and compile once after the last one |
| `createOTClass(className, classGlyphNames, targetFont, automate)` | Creates or updates an OT class; returns a status message |
| `enableRadioGroup(radioGroup, onOff=True)` | Enables or disables a `VerticalRadioGroup` or `HorizontalRadioGroup`; use instead of `radioGroup.enable()`, which raises an `AttributeError` in the vanilla bundled with Glyphs (robotools/vanilla#208) |
| `getLegibleFont(size=None)` | Returns a system legible font (Glyphs 2/3 compatible) |
| `previewPanel()` | Returns the Preview Panel plugin instance, or `None`; use instead of scanning `Glyphs.delegate().valueForKey_("pluginInstances")`, which raises an `NSUnknownKeyException` in Glyphs 4 |
| `macroPanelController()` | Returns the controller of the Macro Panel (Window > Macro Panel), or `None`; use instead of `Glyphs.delegate().macroPanelController()`, which raises an `AttributeError` in Glyphs 4 |
| `macroConsoleSplitView()` | Returns the split view separating the code entry field from the log, or `None` |
| `macroDividerPosition()` | Returns the Macro Panel divider position as a fraction of the panel height, or `None`; `None` also for a zero-height panel, so the caller never divides by zero |
| `setMacroDivider(position=0.1)` | Moves the Macro Panel divider, e.g. `0.1` to leave the top 10% to the code entry field; returns `True` if it moved, `False` if the panel is not accessible |
| `StatusQuo()` | For a Cancel button: `glyphNamed(font, name)` gets or creates a glyph, `layer(font, glyph, layer)` records a layer before its first change (both only once), `restore()` recreates the recorded state (outlines, anchors, hints, width, background, metrics keys) and deletes glyphs the script created. See `Build Glyphs/Dot Maker.py` |
| `UpdateButton(posSize, callback, title="")` | Creates a refresh button with an NSRefreshTemplate icon; `posSize` may be `"auto"` |

### Version-dependent APIs

When an API differs between Glyphs versions, branch on `Glyphs.versionNumber` and call the real
API on each side:

```python
def macroPanelController():
	delegate = Glyphs.delegate()
	if delegate is None:
		return None
	if Glyphs.versionNumber >= 4:
		return delegate.scriptingWindowController()
	else:
		return delegate.macroPanelController()
```

Do **not** guess at renamed selectors, whether by trying a list of plausible names, by
`objc.lookUpClass()` on a class you have not confirmed exists, or by wrapping the call in
`try`/`except` to swallow the `AttributeError`. A guessed name that fails silently turns a
crash into a feature that quietly does nothing, which is harder to notice and harder to fix
than the crash was. When the correct API for a version is not known, ask rather than probe.

Keep each version-specific call in one wrapper in `__init__.py` and have the scripts use the
wrapper, so the version check lives in a single place instead of in every caller.

Wrap only what actually differs between versions. An API that works the same everywhere belongs
in the script as a plain call — `instance.nameParticles[axisID]` and `particle.name`, not a
helper that tries `get()`, then `objectForKey_()`, then subscripting. A wrapper that exists
because its author was unsure of the API, rather than because the versions disagree, is the same
guessing in a different place: it hides the real call and outlives the uncertainty.

#### Preferring the current API for renamed constants, classes, and keys

Glyphs 4 renamed a number of module-level names exported from `GlyphsApp` — not just constants
like `LTR` → `GSLTR`, but classes (`GSFontInfoValue` → `GSInfoValue`, `GSFontInfoValueSingle` →
`GSInfoValueSingle`) and property-name keys (`GSPropertyNameVariationsPostScriptNamePrefixKey` →
`GSPropertyNameVariablePostScriptNamePrefixKey`). For any of these, branch on
`Glyphs.versionNumber` and import under the current Glyphs 4 name in both cases, aliasing the
older name to it only where the older name is what actually exists:

```python
if Glyphs.versionNumber < 4.0:
	# Glyphs 3 only had the old name, renamed in Glyphs 4:
	from GlyphsApp import GSFontInfoValue as GSInfoValue
else:
	from GlyphsApp import GSInfoValue
```

Never import the pre-4.0 name unconditionally — a script that always does `from GlyphsApp import
LTR` breaks on Glyphs 4, which dropped it. Use the Glyphs 4 name (`GSInfoValue`, `GSLTR`, …)
throughout the rest of the script, on both branches; the older name exists only as the source of
the alias for pre-4.0 versions, never as a name the rest of the code refers to. This keeps the
script working when a future Glyphs version drops the old name (as Glyphs 4 did with `LTR`)
without needing a fix, since the code you write and read everywhere already uses the name that
survives.

#### Macro Panel

| | Glyphs 2/3 | Glyphs 4 |
|---|---|---|
| Panel controller | `Glyphs.delegate().macroPanelController()` | `Glyphs.delegate().scriptingWindowController()` |
| Its split view | `controller.consoleSplitView()` | `controller.consoleSplitViewController().splitView()` |
| Its window | `controller.window()` | `controller.window()` |

Scripts should not call these directly — use `macroPanelController()`, `macroConsoleSplitView()`,
`macroDividerPosition()` and `setMacroDivider()` from the table above.

### Omissions in the API / Python wrapper

When you find an issue that is an apparent omission or bug in the Glyphs API or its Python wrapper
(a missing property, a selector that only exists in some versions, a method that raises where it should not, …):

- **Report it upstream.** Add or suggest an issue (or a PR) for the Python wrapper in
  <https://github.com/schriftgestalt/GlyphsSDK>. Check for an existing issue first to avoid duplicates.
- **Treat the fix in this codebase as a workaround**, and mark it as such in a comment in the code, e.g.
  `# WORKAROUND (Glyphs 4.0.1, 1234): GSFoo.bar is missing in the wrapper, see https://github.com/schriftgestalt/GlyphsSDK/issues/123`.
- **Name the Glyphs version in the workaround comment.** That is the current version at the time of writing;
  get the latest one from <https://florianpircher.com/glyphs/versions/>.
- **Revisit existing workarounds.** When you touch code with a workaround comment, or notice one, check whether the
  current Glyphs version has fixed the issue. Update the workaround to the proper API, or remove it, and act accordingly
  (e.g. drop a version branch that no supported version needs any more).
- **Centralize where it makes sense.** If enough scripts or enough Glyphs versions are affected, add a version clause
  (`Glyphs.versionNumber`, see above) and put the solution in one wrapper in `__init__.py`, so the workaround, its
  comment and its eventual removal live in a single place. Follow the rules above: wrap only what actually differs
  between versions, and never guess at selector names.

### `caseDict` (Glyphs 3 only)

`__init__.py` exports `caseDict`, a mapping from string names to Glyphs case constants. Available only when `Glyphs.versionNumber >= 3`:

```python
from mekkablue import caseDict
# Keys: "Lower", "lowercase", "Upper", "Uppercase", "SC", "Smallcaps", "Minor", "NoCase"
# Values: GSLowercase, GSUppercase, GSSmallcaps, GSMinor, GSNoCase
```

## Geometry Helpers (`geometry.py`)

| Function | Description |
|---|---|
| `transform(shiftX, shiftY, rotate, skew, scale)` | Returns an `NSAffineTransform` for layer transforms |
| `italicize(point, italicAngle, pivotalY)` | Returns the italicized position of an `NSPoint` |
| `angle(firstPoint, secondPoint)` | Angle in degrees between two points (`0°` = right) |
| `bezierWithPoints(A, B, C, D, t)` | Point on a Bézier curve at parameter `t` |
| `intersectionLineLinePoints(A, B, C, D, includeMidBcp)` | Line–line intersection; returns `NSPoint` or `None` |
| `offsetLayer(layer, offset, makeStroke, position, autoStroke)` | Applies offset filter (Glyphs 2/3 compatible) |
| `centerOfRect(rect)` | Center `NSPoint` of an `NSRect` |
| `normalizedCoordinate(x, y, layer, angle=0)` | Returns `(nx, ny)` in `0.0–1.0, 0.0–1.0` relative to the layer bbox; `angle` tilts the reference frame for italic/slanted glyphs |
| `normalizedMove(glyph, pathIndex, nodeIndex, layerID1, layerID2)` | Returns `(dnx, dny)` — normalized-space move of a node between two layers, italic-angle-corrected; `None` if layers missing/empty or index out of range |
| `divideAndTolerateZero(dividend, divisor)` | Safe division; returns `None` (not `0`) when divisor is zero |
| `bothPointsAreOnSameSideOfOrigin(pointA, pointB, pointOrigin)` | Returns `True` if both points are on the same side of origin |
| `pointIsBetweenOtherPoints(thisPoint, otherPointA, otherPointB)` | Returns `True` if point lies between the other two points |

> **Note:** Always import geometry helpers via `from mekkablue.geometry import ...`. Never use the bare `from geometry import ...` path.

Applying a transform to a layer:
```python
from mekkablue.geometry import transform
t = transform(shiftX=10, rotate=5, scale=1.1)
layer.applyTransform(t.transformStruct())
```

## Reporting / Logging

```python
Glyphs.clearLog()                         # optional: clear Macro Window
print("Report for My Script\n")           # always start with a title
print(f"\t✅ {glyphName}: done")          # use emojis + indentation
print(f"\t⚠️ {glyphName}: skipped")
print(f"\t❌ {glyphName}: error")
Glyphs.showNotification("My Script", "Brief summary. Details in Macro Window.")
```

- Use `print()` for the Macro Window log.
- Use emojis (`⚠️ ✅ ❌ ☑️ 💾 ↔️ 🔠`) and indentation for scannability.
- **Do not** open the Macro Window automatically unless reporting is the script's entire purpose.
- Notify the user via `Glyphs.showNotification()` for completion messages.
- **Every script that changes the font has feedback on how it ended.** The user must be able to tell that the script is
  done, and, after a crash, what it was working on:
  - **A window with an action button has a status line** (`self.w.status`, a `TextBox` that is always `sizeStyle="small"`, even when the rest of the window uses regular size, and that starts with
    `🤖 Ready. 💬 See tooltips for help.`), in the bottom row to the left of the run button, see “Resizing”. The run method sets it to
    `🛠️`, then to `🔠 glyphName` (or the master or instance name, or a master and glyph) for every item it works on,
    redrawn at once with `self.setStatus(text)`, and finally to `✅` plus a statistic (or
    `⚠️`/`❌`). Put the processing in a `try`/`except` or `try`/`finally`, so that a crash leaves the last item in the
    status line and the traceback in the Macro Window. A script that only opens a tab or a window with its result, or
    that only reads, still gets a status line for the crash case, but may skip the `✅`.
  - **Where the status line goes.** Never below the buttons. The buttons of the bottom row are right-aligned, so the
    left of that row is free: that is where the status line goes, and how many buttons are on the right does not
    matter (reference: `Paths/Position Clicker.py`). Tie it to the run button
    with a `centerY` rule and keep it out of the vertical chain. The one thing that may sit on the *left* of the
    status line is a help button (`[helpButton]-gap-[status]-gap-[runButton]`). **Keep risky buttons away from the
    run button.** Any button that changes many settings or much content and is hard to undo — Reset, Defaults, Load,
    Guess, Extract, Rebuild and the like — goes at the far *left* of the button row, never directly beside Run.
    Then the left of the row is taken, so the status line gets its own line directly above the button row (references:
    `Interpolation/Batch Grader.py`, `Interpolation/Insert Instances.py`, `Interpolation/Bracify.py` with its Guess
    button). Harmless buttons (Next Master, Open Tab, Close) may sit beside Run. Give the status line its own line
    directly above the button row also when something else occupies the left of the row (an action popup, a field) or
    when the leftover width is too narrow — and widen `windowWidth` first: a window 20pt wider beats a window one row
    taller. Measure against the messages the script prints routinely, e.g. its ✅ completion line; a rare long ⚠️
    message may truncate, which it would on its own line too. A window whose buttons sit inline in the form rows (a button behind each field)
    keeps the status line as the last line of the form.
  - **A script without a window** ends with `Glyphs.showNotification()` (or opens a tab with the result) after it has
    changed the font, and prints the item it is working on to the Macro Window, so that a crash can be located.
  - **A window that only toggles one setting or runs instantly** (e.g. a one-click switch) does not need a status line.
- **Status line conventions.** The status line in a script window starts with an emoji that tells the state:
  - `🤖 Ready. 💬 See tooltips for help.` — the script is waiting for the user. Every control has a tooltip, so the
    status line says where to find help.
  - `⚠️` prefixes a warning.
  - `❌` prefixes an error.
  - `✅` plus a statistic means the script is finished, e.g. `✅ Replaced 3 components.`
  - `🔮` prefixes a prediction of what the script will do, e.g. `🔮 Will change 100 glyphs.`
  - `🛠️` prefixes an action report while the script is busy, e.g. `🛠️ Processing 123 glyphs…`
  - `🔠` plus a glyph name reports the glyph the script is working on, e.g. `🔠 adieresis`. Set it for every glyph
    (and redraw the status line, see `setStatus()` in KernCrasher), so that after a crash the status line shows the
    last glyph the script worked on.

  Do not use these seven emojis for anything else in a status line. Other emojis are fine for states the seven do
  not cover, e.g. `↩️ Kerning restored.` or `⏱️ Waiting for font activation…`, as long as they do not exactly match
  the purpose of one of the seven. Then use the matching one: a prediction is `🔮`, not another emoji.
- **Name unsaved fonts by their family name.** A font without a file path has no file name to report. Print
  `f"{font.familyName} (unsaved)"` instead, never a placeholder like `<UNSAVED DOCUMENT>`:

  ```python
  fileName = font.filepath.lastPathComponent() if font.filepath else f"{font.familyName} (unsaved)"
  print(f"📄 {fileName}")
  ```

## Formatting Tools

```bash
# Format a single script
yapf --style .style.yapf -i path/to/script.py

# Lint (ignores tabs, bare except, long lines, etc. — see .flake8)
flake8

# Type check (adjust path to your Glyphs install)
export MYPYPATH="~/Code/Glyphs/Glyphs/Scripts/:$MYPYPATH"
mypy --ignore-missing-imports .
```

> **Note:** yapf has a known bug that can mis-indent closing parentheses/braces. Review after formatting.

## Key APIs

- `Glyphs` — app singleton: `Glyphs.font`, `Glyphs.fonts`, `Glyphs.defaults`, `Glyphs.clearLog()`, `Glyphs.showNotification()`, `Glyphs.registerDefault()`, `Glyphs.versionNumber`
- `GSFont`, `GSMaster`, `GSGlyph`, `GSLayer`, `GSPath`, `GSNode`, `GSAnchor`, `GSComponent` — core font model
- `vanilla` — UI toolkit for floating windows, dialogs, controls
- `AppKit`, `Foundation` — PyObjC frameworks (available at runtime inside Glyphs)

## API Documentation

Official Glyphs.app scripting references. Look an API up here instead of guessing a selector
(see “Version-dependent APIs” above), and check the version-appropriate page: the wrapper API
and the Objective-C core differ between Glyphs 3 and Glyphs 4.

**Primary resources** — consult these first:

- <https://docu.glyphsapp.com/> — Glyphs 4 Python API
- <https://docu.glyphsapp.com/Core/#language=python> — Glyphs 4 Core (Objective-C classes as seen from Python/PyObjC)
- <https://github.com/schriftgestalt/GlyphsSDK> — use the branch `Glyphs4`. Look at the `Glyphs3` branch only if explicitly requested.
- <https://github.com/schriftgestalt/GlyphsSDK/tree/Glyphs4/ObjectWrapper> — the source of the Python wrapper (`GlyphsApp`); check it for what properties and methods really exist.

Older references (only if explicitly requested):

| Resource | URL |
|---|---|
| Glyphs 3 API | <https://docu.glyphsapp.com/python3/> |
| Glyphs 3 Core | <https://docu.glyphsapp.com/Core3/> |

## Performance Guidelines

- Prefer tuples over lists where mutation is not needed.
- Use generator expressions: `(n for n in myList)` instead of `list(myList)`.
- Use the `timer` snippet for benchmarking hot paths:
  ```python
  from timeit import default_timer as timer
  start = timer()
  # ... hot code ...
  print(f"Elapsed: {timer() - start:.3f}s")
  ```

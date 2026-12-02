# MenuTitle: Build Small Figures
__doc__ = """
Takes a default set of figures (e.g., dnom), and derives the others (.numr, superior/.sups, inferior/.sinf, .subs) as component copies. Respects the italic angle.

Optionally also draws the fraction bar between zero.numr and zero.dnom, and composes onequarter, onehalf and threequarters from numerator, fraction and denominator, backing up existing glyphs in backup layers.

Reset calculates sensible default values from the current master. Hold down the Option key to turn Build into Move, which only moves the components in already existing derivatives.
"""

import math
import vanilla
from AppKit import NSAlternateKeyMask, NSColor, NSEvent, NSEventMaskFlagsChanged, NSLayoutConstraintOrientationHorizontal, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutConstraintOrientationVertical, NSLayoutPriorityWindowSizeStayPut
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSComponent, Message
from mekkablue import mekkaObject, newGlyphWithName, makeWindowResizable
from mekkablue.geometry import italicize

# fraction: all measured on zero.numr and zero.dnom
FRACTION_TUCK = 3 / 5  # how far the bar reaches under the neighboring numerator and denominator, relative to their bbox widths
FRACTION_MIN_DISTANCE = 6 / 5  # minimum distance to the neighbors, relative to the distance between two consecutive zero.dnom
FRACTION_MIN_WIDTH = 40  # minimum advance width
FRACTION_FALLBACK_THICKNESS = 50  # if there is neither a slash nor a one.numr to measure
FRACTION_DIAMETER_HEIGHT = 0.45  # relative height in one.numr at which its stem is measured

# the scope popup: the entries are in the order of the pref value
SCOPE_CHOICES = ("Current master of frontmost font", "All masters of frontmost font", "All masters of all open fonts")

# reset: the values the Reset button puts into the fields
RESET_DEFAULT_SUFFIX = ".dnom"  # denominators sit on the baseline, so they are the natural default
RESET_REFERENCE_FIGURES = {"one": "1", "four": "4", "five": "5", "seven": "7"}  # the figures with flat tops and flat bottoms, i.e. without overshoot; the digits are for reporting
RESET_STICK_OUT = 1 / 8  # how far superior reaches above the cap height and inferior below the baseline, relative to the cap height
RESET_ROUNDING = 10  # offsets are rounded to multiples of this


def roundedTo(value, grid=RESET_ROUNDING):
	"""Returns value rounded to the nearest multiple of grid, as an int."""
	return int(round(value / grid)) * grid


def stemAtHeight(layer, relativeHeight):
	"""Returns (horizontal width of the first stem at that relative bbox height, bounds), measured on the decomposed layer, or (None, None)."""
	decomposed = layer.copyDecomposedLayer()
	bounds = decomposed.bounds
	if bounds is None or bounds.size.height <= 0:
		return None, None
	height = bounds.origin.y + bounds.size.height * relativeHeight
	startPoint = NSPoint(bounds.origin.x - 10, height)
	endPoint = NSPoint(bounds.origin.x + bounds.size.width + 10, height)
	# the first and last points are the start and end point of the measurement line.
	# Read the coordinate as .x, not .pointValue().x: Glyphs 4 returns plain CGPoints here, while
	# Glyphs 3 returns NSValues — for which the Python wrapper defines .x and .y, so .x works on both.
	crossings = sorted(point.x for point in list(decomposed.intersectionsBetweenPoints(startPoint, endPoint))[1:-1])
	if len(crossings) < 2 or crossings[1] <= crossings[0]:
		return None, None
	return crossings[1] - crossings[0], bounds


def fractionThickness(font, master):
	"""Returns (thickness, source): that of the slash, else the stem of one.numr at 45% height, else 50."""
	slashGlyph = font.glyphs["slash"]
	if slashGlyph:
		slashWidth, slashBounds = stemAtHeight(slashGlyph.layers[master.id], 0.5)
		if slashWidth:
			run = slashBounds.size.width - slashWidth
			angle = math.atan2(slashBounds.size.height, run) if run > 0 else math.pi / 2
			return slashWidth * math.sin(angle), "slash"  # from the horizontal width of the slash to the thickness across the bar
	oneGlyph = font.glyphs["one.numr"]
	if oneGlyph:
		diameter, _ = stemAtHeight(oneGlyph.layers[master.id], FRACTION_DIAMETER_HEIGHT)
		if diameter:
			return diameter, "one.numr"
	return FRACTION_FALLBACK_THICKNESS, "fallback"


def fractionRun(span, height, thickness):
	"""
	Horizontal run of the bar (shift of its left edge from bottom to top) for which the bbox of the bar, i.e. run plus
	horizontal width of the bar (thickness divided by the sine of its angle), is exactly span wide.
	"""
	ratio = min(thickness / height, 0.99)
	run = (span - ratio * math.sqrt(height**2 * (1 - ratio**2) + span**2)) / (1 - ratio**2)
	return max(run, 0.0)


class smallFigureBuilder(mekkaObject):
	prefDict = {
		"default": ".dnom",
		"derive": ".numr:250, superior:350, inferior:-125",
		"scope": 0,
		"decomposeDefaultFigures": 0,
		"addFraction": 0,
		"composeVulgarFractions": 0,
		"openTab": 1,
		"reuseTab": 1,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 420
		windowHeight = 230  # Auto Layout grows the window if the content needs more
		# no minSize/maxSize: that keeps the window unresizable, and keeps the size limits
		# out of Auto Layout's way
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Build Small Figures",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		# the only multi-line label in this window; the rules below give it a fixed height of
		# 42 (three lines at the minimum window width), so the window height never depends on
		# how many lines the text wraps into, and dragging the right edge does not move the
		# bottom edge:
		self.w.text_0 = vanilla.TextBox("auto", "Takes the Default Suffix figures (e.g. .dnom) and builds compound copies with suffixes in Derivatives (comma-separated suffix:yOffset pairs). Respects Italic Angle when placing components.", sizeStyle='small', selectable=True)

		self.w.text_1 = vanilla.TextBox("auto", "Default Suffix:", sizeStyle='small')
		self.w.default = vanilla.EditText("auto", "", sizeStyle='small', callback=self.SavePreferences)
		self.w.default.setToolTip("Small figures with this suffix will be used as components in the derivative figures.")

		self.w.text_2 = vanilla.TextBox("auto", "Derivatives:", sizeStyle='small')
		self.w.derive = vanilla.EditText("auto", "", sizeStyle='small', callback=self.SavePreferences)
		self.w.derive.setToolTip("Add suffix:offset pairs (with a colon in between), separated by commas, e.g., ‘.numr:250, superior:350, inferior:-125’. Include the dot if the suffix is a dot suffix. The script will create the figure glyphs or overwrite existing ones.")

		scopeTooltip = "Which masters get the derivatives. The current master of the frontmost font is useful if you want different values for different masters."
		self.w.text_3 = vanilla.TextBox("auto", "Scope:", sizeStyle='small')
		self.w.text_3.setToolTip(scopeTooltip)
		self.w.scope = vanilla.PopUpButton("auto", SCOPE_CHOICES, callback=self.SavePreferences, sizeStyle='small')
		self.w.scope.setToolTip(scopeTooltip)

		self.w.decomposeDefaultFigures = vanilla.CheckBox("auto", "Decompose small figures with Default Suffix", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.decomposeDefaultFigures.setToolTip("If checked, will decompose the small figures with the suffix entered in ‘Default Suffix’, before placing them as components in the derivatives. Useful if the current defaults are e.g. numr, and you want to reset it to dnom, and keep all others (numr, superior, inferior) as compounds.")

		self.w.addFraction = vanilla.CheckBox("auto", "Add fraction", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.addFraction.setToolTip("Draws a slanted fraction bar from the top of zero.numr to the bottom of zero.dnom, as thick as the slash (else the stem of one.numr, else 50). The bar is tucked under the surrounding numerators and denominators, RSB =|, at least 40 units wide, and as slanted as needed to span two consecutive zero.dnom. An existing fraction is backed up in a backup layer first. Needs zero.numr and zero.dnom, which this script builds before the fraction.")

		self.w.composeVulgarFractions = vanilla.CheckBox("auto", "Compose ¼ ½ ¾", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.composeVulgarFractions.setToolTip("Builds onequarter, onehalf and threequarters in all masters, ignoring ‘Only apply to current master’: each is an automatically aligned composite of numerator (.numr), fraction and denominator (.dnom). Existing glyphs are backed up in backup layers first. Needs the figures and the fraction; tick ‘Add fraction’ to build it first. Exactly these three because they are the only precomposed fractions in Windows-1252, so legacy apps expect them as glyphs; all other fractions are better left to the frac OT feature, which composes them from .numr, fraction and .dnom on the fly.")

		self.w.openTab = vanilla.CheckBox("auto", "Open tab with affected glyphs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.openTab.setToolTip("If checked, will open a new tab with all figures that have default and derivative suffixes. Useful for checking.")
		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse current tab", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.reuseTab.setToolTip("If checked, will reuse the current tab rather than open a new one. Will open a new one if no tab is currently open and active, though.")

		# Status line and buttons:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle='small')
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Reports what the script is doing and how the last run ended.")

		self.w.resetButton = vanilla.Button("auto", "Reset", callback=self.resetValues)
		self.w.resetButton.setToolTip(
			"Puts default values into the two fields above, measured in the current master. "
			"Default Suffix becomes .dnom, because denominators sit on the baseline. "
			"Derivatives are calculated from the flat tops and bottoms of one.dnom, four.dnom, five.dnom and seven.dnom: "
			".numr butts their lowest top against the cap height, superior sticks out above the cap height and inferior below the baseline, "
			"each by an eighth of the cap height. All offsets are rounded to multiples of 10 units."
		)
		self.w.runButton = vanilla.Button("auto", "Build", callback=self.smallFigureBuilderMain)
		self.w.runButton.setToolTip(
			"Builds the derivative figures from the default suffix figures. "
			"Hold down the Option key to turn this into ‘Move’: then no glyph is created or overwritten, and only the components in "
			"already existing derivative figures are moved to the current offsets. Useful after building for the whole font, when you go "
			"through the masters and adjust the offsets master by master."
		)
		self.w.setDefaultButton(self.w.runButton)

		# the description is the one block that wraps: together with its fixed height in the
		# rules below, this makes it take the width it is given instead of demanding one long line
		self.w.text_0.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# Reset changes many settings and is hard to undo, so it sits far left, away from Build;
		# the status line therefore gets its own row above the buttons
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		for button in (self.w.resetButton, self.w.runButton):
			button.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			button.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the two field labels hug their text and share a width, so the fields line up:
		for label in (self.w.text_1, self.w.text_2, self.w.text_3):
			nsLabel = label.getNSTextField()
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes and square buttons do not resist vertical stretching by default; with
		# every control hugging vertically and no flexible gap in the chain, the window ends
		# up exactly as tall as Auto Layout needs. NSLayoutPriorityWindowSizeStayPut (500) is
		# the level at which a constraint starts outranking "keep the window size".
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[text_0]-inset-|",
				"H:|-inset-[text_1]-gap-[default]-inset-|",
				"H:|-inset-[text_2]-gap-[derive]-inset-|",
				"H:|-inset-[text_3]-gap-[scope]-inset-|",
				"H:|-inset-[decomposeDefaultFigures]-(>=inset)-|",
				"H:|-inset-[addFraction]-gap-[composeVulgarFractions]-(>=inset)-|",
				"H:|-inset-[openTab]-gap-[reuseTab]-(>=inset)-|",
				"H:|-inset-[status]-inset-|",
				"H:|-inset-[resetButton(>=70)]-(>=gap)-[runButton(>=70)]-inset-|",
				"V:|-gap-[text_0(42)]-row-[default]-row-[derive]-row-[scope]-row-[decomposeDefaultFigures]-row-[addFraction]-row-[openTab]-inset-[status]-gap-[runButton]-inset-|",
				"V:[resetButton]-inset-|",
				{"view1": self.w.text_2, "attribute1": "width", "view2": self.w.text_1, "attribute2": "width"},
				{"view1": self.w.text_3, "attribute1": "width", "view2": self.w.text_1, "attribute2": "width"},
				{"view1": self.w.text_3, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.text_1, "attribute1": "centerY", "view2": self.w.default, "attribute2": "centerY"},
				{"view1": self.w.text_2, "attribute1": "centerY", "view2": self.w.derive, "attribute2": "centerY"},
				{"view1": self.w.composeVulgarFractions, "attribute1": "centerY", "view2": self.w.addFraction, "attribute2": "centerY"},
				{"view1": self.w.reuseTab, "attribute1": "centerY", "view2": self.w.openTab, "attribute2": "centerY"},
			],
			metrics={"inset": 15, "gap": 8, "row": 8},
		)

		# the Option key turns Build into Move, so the button title follows the key:
		self.optionKeyMonitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(NSEventMaskFlagsChanged, self.optionKeyChanged)
		self.w.bind("close", self.removeMonitor)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		self.w.reuseTab.enable(self.w.openTab.get())

	def optionKeyChanged(self, event):
		self.w.runButton.setTitle("Move" if self.optionKeyPressed(event) else "Build")
		return event

	def removeMonitor(self, sender=None):
		if self.optionKeyMonitor is not None:
			NSEvent.removeMonitor_(self.optionKeyMonitor)
			self.optionKeyMonitor = None

	def optionKeyPressed(self, event=None):
		flags = event.modifierFlags() if event else NSEvent.modifierFlags()
		return bool(flags & NSAlternateKeyMask)

	def resetValues(self, sender=None):
		"""Puts the default suffix and freshly measured derivative offsets into the two fields."""
		try:
			font = Glyphs.font
			if font is None:
				self.setStatus("❌ No font open.")
				return
			master = font.selectedFontMaster
			capHeight = master.capHeight
			if not capHeight:
				self.setStatus(f"❌ {master.name}: no cap height.")
				return

			# the flat tops and bottoms of the figures without overshoot:
			tops = []
			bottoms = []
			missingDigits = []
			suffixName = RESET_DEFAULT_SUFFIX.lstrip(".")  # ‘dnom’, for short status messages
			for figure, digit in RESET_REFERENCE_FIGURES.items():
				glyphName = f"{figure}{RESET_DEFAULT_SUFFIX}"
				glyph = font.glyphs[glyphName]
				bounds = glyph.layers[master.id].bounds if glyph else None
				if bounds is None or bounds.size.height <= 0:
					missingDigits.append(digit)
					continue
				tops.append(bounds.origin.y + bounds.size.height)
				bottoms.append(bounds.origin.y)
			if not tops:
				self.setStatus(f"❌ {master.name}: no {suffixName} of {', '.join(missingDigits)}.")
				return

			lowestTop = min(tops)  # the top the numerators are supposed to reach
			highestBottom = max(bottoms)  # the baseline of the denominators
			stickOut = capHeight * RESET_STICK_OUT

			numrOffset = roundedTo(capHeight - lowestTop)
			superiorOffset = roundedTo(capHeight + stickOut - lowestTop)
			inferiorOffset = roundedTo(-stickOut - highestBottom)

			self.w.default.set(RESET_DEFAULT_SUFFIX)
			self.w.derive.set(f".numr:{numrOffset}, superior:{superiorOffset}, inferior:{inferiorOffset}")
			self.SavePreferences()

			status = f"✅ Reset for {master.name}: {numrOffset}, {superiorOffset}, {inferiorOffset}."
			if missingDigits:
				# no offsets here: the warning has to stay short enough for the status line
				status = f"⚠️ Reset without {suffixName} of {', '.join(missingDigits)}"
			self.setStatus(status)

		except Exception as e:
			self.setStatus("❌ Reset failed, see Macro Window.")
			Glyphs.showMacroWindow()
			print(f"Build Small Figures Reset Error: {e}")
			import traceback
			print(traceback.format_exc())

	def decomposeComponents(self, glyph, masterID=None):
		for layer in glyph.layers:
			if not masterID or layer.associatedMasterId == masterID:
				if layer.components and (layer.isMasterLayer or layer.isSpecialLayer):
					print("   - %i components on layer '%s'" % (len(layer.components), layer.name))
					layer.decomposeComponents()

	def backUpAndClear(self, glyph, masterIDs):
		"""Copies the layers of the glyph that belong to these masters into backup layers, then empties them and removes their special layers."""
		backups = []
		for layer in glyph.layers:
			if layer.associatedMasterId not in masterIDs or not (layer.isMasterLayer or layer.isSpecialLayer):
				continue
			if layer.shapes:
				layerCopy = layer.copy()
				layerCopy.background = layer.copyDecomposedLayer()
				layerCopy.name = f"Backup: {layer.name}"
				backups.append(layerCopy)
				print(f"\t💾 {glyph.name}: backed up layer ‘{layer.name}’")
			layer.clear()
			layer.anchors.clear()  # layer.clear() does not remove the anchors
			layer.background.clear()
			layer.leftMetricsKey = None
			layer.rightMetricsKey = None
		for backup in backups:
			glyph.layers.append(backup)
		for index in range(len(glyph.layers) - 1, -1, -1):
			if glyph.layers[index].isSpecialLayer and glyph.layers[index].associatedMasterId in masterIDs:
				del glyph.layers[index]
		glyph.updateGlyphInfo(changeName=False)

	def composeVulgarFractions(self, font):
		"""Builds onequarter, onehalf and threequarters in all masters from automatically aligned numerator, fraction and denominator. Returns (created, updated) glyph counts."""
		print("\n¼ Composing vulgar fractions:")
		fractionGlyph = font.glyphs["fraction"]
		if not fractionGlyph:
			print("\t⚠️ No fraction glyph in the font (tick ‘Add fraction’ to build it), skipping")
			return 0, 0
		masterIDs = [master.id for master in font.masters]
		createdCount = 0
		updatedCount = 0
		for glyphName, numeratorName, denominatorName in (
			("onequarter", "one.numr", "four.dnom"),
			("onehalf", "one.numr", "two.dnom"),
			("threequarters", "three.numr", "four.dnom"),
		):
			componentNames = (numeratorName, "fraction", denominatorName)
			missingNames = [name for name in componentNames if not font.glyphs[name]]
			if missingNames:
				print(f"\t⚠️ {glyphName}: missing {', '.join(missingNames)}, skipping")
				continue
			glyph = font.glyphs[glyphName]
			self.setStatus(f"🔠 {glyphName}")
			if glyph:
				self.backUpAndClear(glyph, masterIDs)
				updatedCount += 1
			else:
				createdCount += 1
				glyph = newGlyphWithName(glyphName)
				font.glyphs.append(glyph)
				glyph.updateGlyphInfo()
			for master in font.masters:
				layer = glyph.layers[master.id]
				for componentName in componentNames:
					component = GSComponent(componentName)
					component.automaticAlignment = True
					layer.shapes.append(component)
				layer.updateMetrics()
			print(f"\t✅ {glyphName}: {' + '.join(componentNames)}")
		return createdCount, updatedCount

	def fractionPlanForMaster(self, font, master):
		"""Measures everything the fraction needs in this master; returns a dict, or None if zero.numr or zero.dnom is missing or empty."""
		numrGlyph = font.glyphs["zero.numr"]
		dnomGlyph = font.glyphs["zero.dnom"]
		if not (numrGlyph and dnomGlyph):
			print(f"\t⚠️ {master.name}: zero.numr and zero.dnom are needed, skipping")
			return None
		numrLayer = numrGlyph.layers[master.id]
		dnomLayer = dnomGlyph.layers[master.id]
		numrBounds = numrLayer.bounds
		dnomBounds = dnomLayer.bounds
		if numrBounds is None or dnomBounds is None:
			print(f"\t⚠️ {master.name}: zero.numr or zero.dnom is empty, skipping")
			return None

		bottom = dnomBounds.origin.y
		top = numrBounds.origin.y + numrBounds.size.height
		height = top - bottom
		if height <= 0:
			print(f"\t⚠️ {master.name}: zero.numr does not reach above the bottom of zero.dnom, skipping")
			return None

		thickness, thicknessSource = fractionThickness(font, master)
		gap = dnomLayer.LSB + dnomLayer.RSB  # distance between two consecutive zero.dnom
		spanWidth = 2 * dnomBounds.size.width + gap  # bbox width of two consecutive zero.dnom

		# the bar has flat ends, so its horizontal width is thickness / sin(angle):
		run = fractionRun(spanWidth, height, thickness)
		barWidth = thickness * math.hypot(height, run) / height

		# tucked under numerator (left) and denominator (right); RSB =| makes both sides the same, so take the mean:
		tuckLeft = -(numrLayer.RSB + FRACTION_TUCK * numrBounds.size.width)
		tuckRight = -(dnomLayer.LSB + FRACTION_TUCK * dnomBounds.size.width)
		leftSidebearing = (tuckLeft + tuckRight) / 2

		# but never closer than 6/5 of the distance between two zero.dnom, measured at the bottom of the numerator
		# (left edge of the bar) and at the top of the denominator (right edge of the bar):
		minimumDistance = FRACTION_MIN_DISTANCE * gap
		slope = run / height
		runBelowNumerator = (numrBounds.origin.y - bottom) * slope
		runAboveDenominator = (top - (dnomBounds.origin.y + dnomBounds.size.height)) * slope
		leftSidebearing = max(
			leftSidebearing,
			minimumDistance - numrLayer.RSB - runBelowNumerator,
			minimumDistance - dnomLayer.LSB - runAboveDenominator,
		)

		# whole units, with RSB = LSB:
		leftSidebearing = round(leftSidebearing)
		runUnits = round(run)
		barUnits = round(barWidth)
		if runUnits + barUnits + 2 * leftSidebearing < FRACTION_MIN_WIDTH:
			leftSidebearing = math.ceil((FRACTION_MIN_WIDTH - runUnits - barUnits) / 2)

		return {
			"bottom": bottom,
			"top": top,
			"run": runUnits,
			"bar": barUnits,
			"lsb": leftSidebearing,
			"width": runUnits + barUnits + 2 * leftSidebearing,
			"thickness": thickness,
			"thicknessSource": thicknessSource,
			"angle": math.degrees(math.atan2(height, run)),
		}

	def buildFraction(self, font, masters, existingOnly=False):
		"""Creates the fraction glyph, or backs up and overwrites it. Returns "created", "updated" or None."""
		print("\n➗ Building fraction:")
		self.setStatus("🔠 fraction")
		glyph = font.glyphs["fraction"]
		if not glyph and existingOnly:
			print("\t⚠️ fraction: does not exist yet, not creating it in Move mode")
			return None

		plans = {}
		for master in masters:
			plan = self.fractionPlanForMaster(font, master)
			if plan:
				plans[master.id] = plan
		if not plans:
			return None

		if glyph:
			result = "updated"
			self.backUpAndClear(glyph, plans)
		else:
			result = "created"
			glyph = newGlyphWithName("fraction")
			font.glyphs.append(glyph)
			glyph.updateGlyphInfo()

		glyph.rightMetricsKey = "=|"
		for master in masters:
			if master.id not in plans:
				continue
			plan = plans[master.id]
			layer = glyph.layers[master.id]
			left = plan["lsb"]
			bottom = plan["bottom"]
			top = plan["top"]
			pen = layer.getPen()
			pen.moveTo((left, bottom))
			pen.lineTo((left + plan["bar"], bottom))
			pen.lineTo((left + plan["bar"] + plan["run"], top))
			pen.lineTo((left + plan["run"], top))
			pen.closePath()
			pen.endPath()
			layer.width = plan["width"]
			layer.syncMetrics()
			print(
				f"\t✅ {master.name}: {plan['angle']:.1f}° bar, {plan['thickness']:.0f} thick (from {plan['thicknessSource']}), "
				f"LSB = RSB = {left}, width {plan['width']}"
			)
		return result

	def buildInFont(self, thisFont, moveOnly, currentMasterOnly):
		"""Builds (or moves) the derivatives in one font. Returns the numbers of created, updated and moved glyphs."""
		print("\n📄 %s" % (thisFont.filepath.lastPathComponent() if thisFont.filepath else f"{thisFont.familyName} (unsaved)"))
		# parse user entries and preferences:
		default = self.pref("default").strip()
		derive = self.pref("derive")
		decomposeDefaultFigures = self.pref("decomposeDefaultFigures")
		figures = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
		offsets = {}
		for suffixPair in [pair.split(":") for pair in derive.split(",") if pair.strip()]:
			suffix = suffixPair[0].strip()
			value = float(suffixPair[1].strip())
			offsets[suffix] = value

		createdGlyphCount = 0
		updatedGlyphCount = 0
		movedGlyphCount = 0

		# go through 1, 2, 3, 4, 5...
		for i, fig in enumerate(figures):
			# determine default glyph:
			defaultGlyphName = "%s%s" % (fig, default)
			defaultGlyph = thisFont.glyphs[defaultGlyphName]

			if not defaultGlyph:
				print("\nNot found: %s" % defaultGlyphName)
			else:
				print("\n%s Deriving from %s:" % (
					"0️⃣1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣8️⃣9️⃣"[i * 3:i * 3 + 3],  # it is actually three unicodes
					defaultGlyphName,
				))

				# decompose if necessary:
				if decomposeDefaultFigures and not moveOnly:
					print(" - decomposing %s" % defaultGlyphName)
					if currentMasterOnly:
						mID = thisFont.selectedFontMaster.id
					else:
						mID = None
					self.decomposeComponents(defaultGlyph, mID)

				# step through derivative suffixes:
				for deriveSuffix in offsets:

					# create or overwrite derived glyph:
					deriveGlyphName = "%s%s" % (fig, deriveSuffix)
					deriveGlyph = thisFont.glyphs[deriveGlyphName]
					self.setStatus("🔠 %s" % deriveGlyphName)
					if not deriveGlyph:
						if moveOnly:
							print(" - ⚠️ %s does not exist yet, nothing to move" % deriveGlyphName)
							continue
						deriveGlyph = newGlyphWithName(deriveGlyphName)
						thisFont.glyphs.append(deriveGlyph)
						print(" - creating new glyph %s" % deriveGlyphName)
						createdGlyphCount += 1
					elif moveOnly:
						print(" - moving components in %s" % deriveGlyphName)
					else:
						print(" - overwriting glyph %s" % deriveGlyphName)
						updatedGlyphCount += 1

					if not moveOnly:
						# copy glyph attributes:
						deriveGlyph.leftKerningGroup = defaultGlyph.leftKerningGroup
						deriveGlyph.rightKerningGroup = defaultGlyph.rightKerningGroup

						# reset category & subcategory:
						deriveGlyph.updateGlyphInfo()

					# add or move component on each master layer:
					movedOnAnyLayer = False
					for thisMaster in thisFont.masters:
						isCurrentMaster = thisMaster.id == thisFont.selectedFontMaster.id
						if isCurrentMaster or not currentMasterOnly:
							mID = thisMaster.id
							offset = offsets[deriveSuffix]
							offsetPos = NSPoint(0, offset)
							if thisMaster.italicAngle != 0.0:
								offsetPos = italicize(offsetPos, italicAngle=thisMaster.italicAngle)
							deriveLayer = deriveGlyph.layers[mID]
							if moveOnly:
								# only reposition the components that are already there:
								existingComponents = [component for component in deriveLayer.components if component.componentName == defaultGlyphName]
								if not existingComponents:
									print("   - ⚠️ no %s component on layer ‘%s’, skipping" % (defaultGlyphName, deriveLayer.name))
									continue
								for existingComponent in existingComponents:
									existingComponent.position = offsetPos
								movedOnAnyLayer = True
							else:
								defaultComponent = GSComponent(defaultGlyphName, offsetPos)
								deriveLayer.clear()
								deriveLayer.shapes.append(defaultComponent)
					if movedOnAnyLayer:
						movedGlyphCount += 1

		# draw the fraction, after the figures it is measured on exist:
		fractionResult = None
		if self.pref("addFraction"):
			fractionMasters = [thisFont.selectedFontMaster] if currentMasterOnly else list(thisFont.masters)
			fractionResult = self.buildFraction(thisFont, fractionMasters, existingOnly=moveOnly)
			if fractionResult == "created":
				createdGlyphCount += 1
			elif fractionResult == "updated":
				updatedGlyphCount += 1

		# compose ¼ ½ ¾, after the fraction they contain exists;
		# skipped in Move mode: their components are automatically aligned, so there is nothing to move:
		if self.pref("composeVulgarFractions") and moveOnly:
			print("\n¼ Not composing vulgar fractions: their components are automatically aligned, nothing to move.")
		vulgarCreated, vulgarUpdated = self.composeVulgarFractions(thisFont) if self.pref("composeVulgarFractions") and not moveOnly else (0, 0)
		createdGlyphCount += vulgarCreated
		updatedGlyphCount += vulgarUpdated

		# open a new tab if requested
		if self.pref("openTab"):
			tabText = ""
			for suffix in [default] + sorted(offsets.keys()):
				escapedFigureNames = ["/%s%s" % (fig, suffix) for fig in figures]
				tabText += "".join(escapedFigureNames)
				tabText += "\n"
			if fractionResult:
				tabText += "/zero.numr/zero.numr/fraction/zero.dnom/zero.dnom"
			if vulgarCreated + vulgarUpdated:
				tabText += "\n/onequarter/onehalf/threequarters"
			tabText = tabText.strip()
			if thisFont.currentTab and self.pref("reuseTab"):
				# reuses current tab:
				thisFont.currentTab.text = tabText
			else:
				# opens new Edit tab:
				thisFont.newTab(tabText)

		return createdGlyphCount, updatedGlyphCount, movedGlyphCount

	def smallFigureBuilderMain(self, sender):
		# Option key held down: move the existing derivatives instead of building them
		moveOnly = self.optionKeyPressed()
		verb = "Move" if moveOnly else "Build"
		try:
			self.SavePreferences()
			self.setStatus("🛠️ %s…" % ("Moving" if moveOnly else "Building"))

			fonts = Glyphs.fonts if self.prefInt("scope") == 2 else ([Glyphs.font] if Glyphs.font else [])
			if not fonts:
				self.setStatus("❌ No font open.")
				Message(title="No Font Open", message="This script requires a font. Open a font source and try again.", OKButton=None)
				return
			currentMasterOnly = self.prefInt("scope") == 0

			# report in macro window:
			Glyphs.clearLog()
			print("Build Small Figures, report for: %s" % ", ".join(font.familyName for font in fonts))
			if moveOnly:
				print("⌥ Option key: moving existing derivatives only, creating and overwriting nothing.")

			createdGlyphCount = updatedGlyphCount = movedGlyphCount = 0
			for thisFont in fonts:
				created, updated, moved = self.buildInFont(thisFont, moveOnly, currentMasterOnly)
				createdGlyphCount += created
				updatedGlyphCount += updated
				movedGlyphCount += moved
			thisFont = fonts[0]  # frontmost font, for the notification

			# Status line and floating notification:
			if moveOnly:
				summary = "%i glyph%s moved" % (movedGlyphCount, "" if movedGlyphCount == 1 else "s")
				if updatedGlyphCount:
					summary += ", %i glyph%s updated" % (updatedGlyphCount, "" if updatedGlyphCount == 1 else "s")
			else:
				summary = "%i glyph%s created, %i glyph%s updated" % (
					createdGlyphCount,
					"" if createdGlyphCount == 1 else "s",
					updatedGlyphCount,
					"" if updatedGlyphCount == 1 else "s",
				)
			self.setStatus("✅ %s." % summary)
			if thisFont.currentTab:  # update the Edit view, which draws the changed content live
				thisFont.currentTab.redraw()
				thisFont.currentTab.reflow()

			Glyphs.showNotification(
				"%s: small figures %s" % (thisFont.familyName, "moved" if moveOnly else "built"),
				"%s. Detailed info in Macro Window." % summary,
			)

		except Exception as e:
			# brings macro window to front and reports error:
			self.setStatus("❌ %s failed, see Macro Window." % verb)
			Glyphs.showMacroWindow()
			print("Build Small Figures Error: %s" % e)
			import traceback
			print(traceback.format_exc())


smallFigureBuilder()

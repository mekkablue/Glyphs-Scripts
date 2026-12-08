# MenuTitle: Anti-Italic Anchor Corrector
__doc__ = """
Shifts the _top anchors of non-spacing combining marks to the right and their _bottom anchors to the left, away from the exact center in the italic angle. The matching top/bottom anchors stay put, move along, or are realigned.
"""

import vanilla
from AppKit import (
	NSColor,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityDefaultLow,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentRight,
)
from Foundation import NSPoint
from GlyphsApp import Glyphs
from mekkablue import mekkaObject, SteppingEditText, integerFormatter, makeWindowResizable, fontFileName, UpdateButton, caseDict
from mekkablue.geometry import italicize

markScopes = (
	"All combining marks",
	"All *comb* marks",
	"All marks with _top",
	"All marks with _bottom",
	"All marks with _top or _bottom",
)

masterScopes = (
	"Current master, if italic",
	"All italic masters of frontmost font",
	"All italic masters of all open fonts",
)

# _top moves right (+1), _bottom moves left (-1):
anchorDirections = (("_top", 1), ("_bottom", -1))

# marks whose names contain these particles are not recentered, because their anchors are deliberately off-center:
defaultRecenterExceptions = "acute, grave, cedilla, comma, hook, hungar"

# marks whose names contain these particles are excluded from processing altogether:
defaultExcludeNames = "acute, grave, hook"


def nameParts(text):
	"""Turns a comma-separated user entry into a list of lowercase name parts."""
	return [part.strip().lower() for part in text.split(",") if part.strip()]

# preferred base letters for the preview tab, in this order:
preferredUppercase = "OAUIHMNSTWVXYZCGR"
preferredLowercase = "oesuwyzcanrvz"


def targetFonts(scopeIndex):
	"""Returns a list of (font, masterIDs) for the master scope. Only italic masters (italic angle != 0) count; fonts without any are left out."""
	if scopeIndex == 2:
		fonts = list(Glyphs.fonts)
	else:
		fonts = [Glyphs.font] if Glyphs.font else []
	targets = []
	for font in fonts:
		if scopeIndex == 0:
			masters = [font.selectedFontMaster]
		else:
			masters = font.masters
		masterIDs = set(master.id for master in masters if master.italicAngle != 0)
		if masterIDs:
			targets.append((font, masterIDs))
	return targets


def hasShiftableAnchor(glyph, anchorNames, masterIDs):
	for layer in glyph.layers:
		if (layer.isMasterLayer or layer.isSpecialLayer) and layer.associatedMasterId in masterIDs:
			for anchorName in anchorNames:
				if layer.anchors[anchorName]:
					return True
	return False


def marksInScope(font, scopeIndex, masterIDs, excludedParts=()):
	"""Returns the glyphs of the font that match the scope and have a _top or _bottom anchor in at least one layer of the masters."""
	marks = []
	for glyph in font.glyphs:
		if any(part in glyph.name.lower() for part in excludedParts):
			continue
		if scopeIndex == 0 and not (glyph.category == "Mark" and glyph.subCategory == "Nonspacing"):
			continue
		if scopeIndex == 1 and "comb" not in glyph.name:
			continue
		if scopeIndex == 2:
			anchorNames = ("_top", )
		elif scopeIndex == 3:
			anchorNames = ("_bottom", )
		else:
			anchorNames = ("_top", "_bottom")
		if hasShiftableAnchor(glyph, anchorNames, masterIDs):
			marks.append(glyph)
	return marks


def recenteredX(layer, anchorY, italicAngle):
	"""x position of the center of the layer bounds, in the italic angle, at the height anchorY. None for empty layers."""
	if not layer.shapes:
		return None
	bounds = layer.bounds
	if bounds is None or bounds.size.width == 0:
		return None
	centerX = bounds.origin.x + bounds.size.width * 0.5
	centerY = bounds.origin.y + bounds.size.height * 0.5
	return italicize(NSPoint(centerX, anchorY), italicAngle, centerY).x


class AntiItalicAnchorCorrector(mekkaObject):
	prefDict = {
		"markScope": 0,
		"masterScope": 0,
		"excludeNames": defaultExcludeNames,
		"shiftAmount": 5,
		"realign": 0,
		"moveAlong": 0,
		"recenter": 0,
		"recenterExceptions": defaultRecenterExceptions,
		"backup": 1,
		"overwrite": 0,
	}

	def __init__(self):
		# original anchor positions of the last Shift, for one step of undo:
		self.undoStore = []

		# Window 'self.w':
		windowWidth = 500
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Anti-Italic Anchor Corrector",  # window title
			autosaveName=self.domain("mainwindow"),  # stores last window position and width
		)

		# UI elements:
		inset = 15
		self.w.descriptionText = vanilla.TextBox(
			"auto",
			"Shifts the _top anchors of non-spacing combining marks to the right and their _bottom anchors to the left, away from the exact center in the italic angle. The matching top and bottom anchors stay put by default, or optionally move along or are realigned.",
			sizeStyle="small",
			selectable=True,
		)
		# a wrapping block takes the width it is given instead of demanding one long line
		self.w.descriptionText.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		scopeTooltip = "Which marks to process. Only marks with a _top or _bottom anchor count."
		self.w.markScopeText = vanilla.TextBox("auto", "Marks", sizeStyle="small", selectable=True)
		self.w.markScopeText.setToolTip(scopeTooltip)
		self.w.markScope = vanilla.PopUpButton("auto", markScopes, callback=self.SavePreferences, sizeStyle="small")
		self.w.markScope.setToolTip(scopeTooltip)

		masterTooltip = "Which masters to process. Italic means italic angle ≠ 0; other masters are skipped."
		self.w.masterScopeText = vanilla.TextBox("auto", "Masters", sizeStyle="small", selectable=True)
		self.w.masterScopeText.setToolTip(masterTooltip)
		self.w.masterScope = vanilla.PopUpButton("auto", masterScopes, callback=self.SavePreferences, sizeStyle="small")
		self.w.masterScope.setToolTip(masterTooltip)

		excludeTooltip = "Comma-separated name parts. Marks with any of them in their names are skipped."
		self.w.excludeText = vanilla.TextBox("auto", "Exclude", sizeStyle="small", selectable=True)
		self.w.excludeText.setToolTip(excludeTooltip)
		self.w.excludeNames = vanilla.EditText("auto", defaultExcludeNames, callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeNames.setToolTip(excludeTooltip)
		self.w.resetExcludeButton = UpdateButton("auto", callback=self.resetExclude)
		self.w.resetExcludeButton.setToolTip("Reset to ‘" + defaultExcludeNames + "’.")

		shiftTooltip = "In units. Positive: _top moves right, _bottom left."
		self.w.shiftAmountText = vanilla.TextBox("auto", "Shift by", sizeStyle="small", selectable=True)
		self.w.shiftAmountText.setToolTip(shiftTooltip)
		self.w.shiftAmount = SteppingEditText("auto", "5", callback=self.SavePreferences, sizeStyle="small", formatter=integerFormatter(-1000, 1000))
		self.w.shiftAmount.setToolTip(shiftTooltip)
		self.w.shiftAmount.getNSTextField().setAlignment_(NSTextAlignmentRight)
		self.w.unitsText = vanilla.TextBox("auto", "units", sizeStyle="small")
		self.w.unitsText.setToolTip(shiftTooltip)

		self.w.realign = vanilla.CheckBox("auto", "Realign top/bottom in italic angle", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.realign.setToolTip("Realigns top/bottom to the shifted _top/_bottom in the italic angle. Otherwise they stay put.")

		self.w.moveAlong = vanilla.CheckBox("auto", "Move along instead", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.moveAlong.setToolTip("Shifts top/bottom by the same amount as _top/_bottom. Disables Realign.")

		self.w.recenter = vanilla.CheckBox("auto", "Recenter before shifting, except:", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.recenter.setToolTip("Centers _top/_bottom on the mark in its italic angle first, except for marks listed on the right.")
		exceptionsTooltip = "Comma-separated name parts. Marks with any of them in their names are not recentered."
		self.w.recenterExceptions = vanilla.EditText("auto", defaultRecenterExceptions, callback=self.SavePreferences, sizeStyle="small")
		self.w.recenterExceptions.setToolTip(exceptionsTooltip)
		self.w.resetExceptionsButton = UpdateButton("auto", callback=self.resetExceptions)
		self.w.resetExceptionsButton.setToolTip("Reset to ‘" + defaultRecenterExceptions + "’.")

		self.w.backup = vanilla.CheckBox("auto", "Backup in background", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.backup.setToolTip("Copies each layer to its background before changing it.")

		self.w.overwrite = vanilla.CheckBox("auto", "Overwrite existing background", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.overwrite.setToolTip("Also replaces backgrounds that already have content.")

		# Status line and buttons:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Prediction, progress and result.")
		self.w.undoButton = vanilla.Button("auto", "Undo", callback=self.undo)
		self.w.undoButton.setToolTip("Restores the anchors changed by the last Shift.")
		self.w.openTabButton = vanilla.Button("auto", "Open Tab", callback=self.openTab)
		self.w.openTabButton.setToolTip("Opens a tab with the affected marks, then precomposed letters per case.")
		self.w.runButton = vanilla.Button("auto", "Shift", callback=self.shiftMain)
		self.w.runButton.setToolTip("Shifts the _top and _bottom anchors of the affected marks.")
		self.w.setDefaultButton(self.w.runButton)

		# the status line takes the leftover width, the buttons stay as wide as their titles need:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		for button in (self.w.undoButton, self.w.openTabButton, self.w.runButton):
			button.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			button.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the recenter checkbox hugs its text, the exceptions field takes the leftover width:
		self.w.recenter.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.recenterExceptions.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# the popup takes the leftover width; the field stays narrow:
		self.w.shiftAmount.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.markScope.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.masterScope.getNSPopUpButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# right-aligned labels of equal width, measured against the widest one:
		labelNames = ("markScopeText", "masterScopeText", "excludeText", "shiftAmountText")
		widestLabel = "shiftAmountText"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"} for labelName in labelNames if labelName != widestLabel]

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[markScopeText]-gap-[markScope]-inset-|",
				"H:|-inset-[masterScopeText]-gap-[masterScope]-inset-|",
				"H:|-inset-[excludeText]-gap-[excludeNames]-gap-[resetExcludeButton(20)]-inset-|",
				"H:|-inset-[shiftAmountText]-gap-[shiftAmount(50)]-gap-[unitsText]-(>=inset)-|",
				"H:|-inset-[realign]-gap-[moveAlong]-(>=inset)-|",
				"H:|-inset-[recenter]-gap-[recenterExceptions]-gap-[resetExceptionsButton(20)]-inset-|",
				"H:|-inset-[backup]-gap-[overwrite]-(>=inset)-|",
				"H:|-inset-[status]-inset-|",
				"H:|-inset-[undoButton(>=70)]-(>=gap)-[openTabButton(>=70)]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[descriptionText(56)]-row-[markScope]-row-[masterScope]-row-[excludeNames]-row-[shiftAmount]-row-[realign]-stackRow-[recenter]-stackRow-[backup]-inset-[status]-row-[runButton]-inset-|",
				{"view1": self.w.markScopeText, "attribute1": "centerY", "view2": self.w.markScope, "attribute2": "centerY"},
				{"view1": self.w.masterScopeText, "attribute1": "centerY", "view2": self.w.masterScope, "attribute2": "centerY"},
				{"view1": self.w.overwrite, "attribute1": "centerY", "view2": self.w.backup, "attribute2": "centerY"},
				{"view1": self.w.moveAlong, "attribute1": "centerY", "view2": self.w.realign, "attribute2": "centerY"},
				{"view1": self.w.excludeText, "attribute1": "centerY", "view2": self.w.excludeNames, "attribute2": "centerY"},
				{"view1": self.w.resetExcludeButton, "attribute1": "centerY", "view2": self.w.excludeNames, "attribute2": "centerY"},
				{"view1": self.w.shiftAmountText, "attribute1": "centerY", "view2": self.w.shiftAmount, "attribute2": "centerY"},
				{"view1": self.w.unitsText, "attribute1": "centerY", "view2": self.w.shiftAmount, "attribute2": "centerY"},
				{"view1": self.w.recenterExceptions, "attribute1": "centerY", "view2": self.w.recenter, "attribute2": "centerY"},
				{"view1": self.w.resetExceptionsButton, "attribute1": "centerY", "view2": self.w.recenter, "attribute2": "centerY"},
				{"view1": self.w.undoButton, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
				{"view1": self.w.openTabButton, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + widthRules,
			metrics={"inset": inset, "gap": 8, "row": 6, "stackRow": 8},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		self.w.overwrite.enable(onOff=self.prefBool("backup"))
		self.w.undoButton.enable(onOff=bool(self.undoStore))
		self.w.realign.enable(onOff=not self.prefBool("moveAlong"))
		self.w.recenterExceptions.enable(onOff=self.prefBool("recenter"))
		self.w.resetExceptionsButton.enable(onOff=self.prefBool("recenter"))
		if Glyphs.font is None:
			self.setStatus("⚠️ No font open.")
			return
		targets = targetFonts(self.prefInt("masterScope"))
		if not targets:
			self.setStatus("⚠️ No italic master in scope.")
			return
		excluded = nameParts(self.pref("excludeNames"))
		count = sum(len(marksInScope(font, self.prefInt("markScope"), masterIDs, excluded)) for font, masterIDs in targets)
		if count:
			self.setStatus(f"🔮 Will process {count} mark{'' if count == 1 else 's'}{f' in {len(targets)} fonts' if len(targets) > 1 else ''}.")
		else:
			self.setStatus("⚠️ No matching marks with _top or _bottom.")

	def SavePreferences(self, sender=None):
		super().SavePreferences(sender)

	def undo(self, sender=None):
		currentGlyphName = None
		try:
			if not self.undoStore:
				self.undoStore = []
				self.w.undoButton.enable(onOff=False)
				self.setStatus("⚠️ Nothing to undo.")
				return
			print("Anti-Italic Anchor Corrector: Undo")
			restoredCount = 0
			for font, glyphName, layerID, anchorName, position in self.undoStore:
				currentGlyphName = glyphName
				self.setStatus(f"🔠 {glyphName}")
				if font not in Glyphs.fonts:
					continue
				layer = font.glyphs[glyphName].layers[layerID]
				anchor = layer.anchors[anchorName] if layer else None
				if anchor:
					anchor.position = NSPoint(position.x, position.y)
					restoredCount += 1
			self.undoStore = []
			self.w.undoButton.enable(onOff=False)
			self.setStatus(f"↩️ Restored {restoredCount} anchor{'' if restoredCount == 1 else 's'}.")
			for font in Glyphs.fonts:
				if font.currentTab:
					font.currentTab.redraw()
					font.currentTab.reflow()
		except Exception as e:
			self.setStatus(f"❌ Error at {currentGlyphName}. Details in Macro Window." if currentGlyphName else "❌ Error. Details in Macro Window.")
			Glyphs.showMacroWindow()
			print(f"Anti-Italic Anchor Corrector Undo Error: {e}")
			import traceback
			print(traceback.format_exc())

	def resetExclude(self, sender=None):
		self.w.excludeNames.set(defaultExcludeNames)
		self.SavePreferences()

	def resetExceptions(self, sender=None):
		self.w.recenterExceptions.set(defaultRecenterExceptions)
		self.SavePreferences()

	def previewLetters(self, font, marks):
		"""Returns lists of precomposed glyph names, one list per case (upper, lower, small caps, …), with one glyph per mark and case, in the preferred order, where available."""
		markNames = set(mark.name for mark in marks)
		masterID = font.masters[0].id
		# petite caps are recognized by their .pc suffix, not by their case:
		caseOrder = [caseDict["Upper"], caseDict["Lower"], caseDict["SC"], "pc", caseDict["Minor"], caseDict["NoCase"]]
		candidates = {}  # (markName, case): [(rank, componentCount, glyphName)]
		for glyph in font.glyphs:
			if glyph.name in markNames:
				continue
			layer = glyph.layers[masterID]
			if layer is None or len(layer.components) < 2:
				continue
			baseName = layer.components[0].componentName
			baseStem = baseName.split(".")[0]
			if baseStem in preferredUppercase:
				rank = preferredUppercase.index(baseStem)
			elif baseStem[:1].isupper():
				rank = len(preferredUppercase)
			elif baseStem in preferredLowercase:
				rank = 100 + preferredLowercase.index(baseStem)
			elif baseStem[:1].islower():
				rank = 100 + len(preferredLowercase)
			else:
				rank = 1000
			for component in layer.components[1:]:
				if component.componentName in markNames:
					candidates.setdefault((component.componentName, "pc" if "pc" in glyph.name.split(".")[1:] else glyph.case), []).append((rank, len(layer.components), glyph.name))
		cases = sorted(set(case for markName, case in candidates), key=lambda case: caseOrder.index(case) if case in caseOrder else len(caseOrder))
		letterGroups = []
		for case in cases:
			letterNames = []
			for mark in marks:
				if (mark.name, case) in candidates:
					letterName = sorted(candidates[(mark.name, case)])[0][2]
					if letterName not in letterNames:
						letterNames.append(letterName)
			letterGroups.append(letterNames)
		return letterGroups

	def openTab(self, sender=None):
		targets = targetFonts(self.prefInt("masterScope"))
		if not targets:
			self.setStatus("⚠️ No italic master in scope.")
			return
		excluded = nameParts(self.pref("excludeNames"))
		markCount = 0
		letterCount = 0
		for font, masterIDs in targets:
			marks = marksInScope(font, self.prefInt("markScope"), masterIDs, excluded)
			if not marks:
				continue
			letterGroups = self.previewLetters(font, marks)
			lines = ["".join(f"/{mark.name}" for mark in marks)]
			lines.extend("".join(f"/{letterName}" for letterName in letterNames) for letterNames in letterGroups)
			tab = font.newTab("\n".join(lines))
			if font.masters[tab.masterIndex].id not in masterIDs:
				# switch to the first italic master that has affected anchors:
				for masterIndex, master in enumerate(font.masters):
					if master.id in masterIDs and any(hasShiftableAnchor(mark, ("_top", "_bottom"), {master.id}) for mark in marks):
						tab.masterIndex = masterIndex
						break
			markCount += len(marks)
			letterCount += sum(len(letterNames) for letterNames in letterGroups)
		if not markCount:
			self.setStatus("⚠️ No marks to show.")
			return
		self.setStatus(f"🤖 Opened {markCount} mark{'' if markCount == 1 else 's'} and {letterCount} letter{'' if letterCount == 1 else 's'}.")

	def shiftLayer(self, font, layer, glyphName, amount, realign, moveAlong, recenter, exceptions, backup, overwrite):
		"""Shifts _top and _bottom of one layer. Returns the number of shifted underscore anchors."""
		pairs = [(anchorName, direction) for anchorName, direction in anchorDirections if layer.anchors[anchorName]]
		if not pairs:
			return 0

		for anchorName in ("_top", "_bottom", "top", "bottom"):
			anchor = layer.anchors[anchorName]
			if anchor:
				self.undoStore.append((font, glyphName, layer.layerId, anchorName, NSPoint(anchor.position.x, anchor.position.y)))

		if backup:
			if (len(layer.background.shapes) or len(layer.background.anchors)) and not overwrite:
				print(f"\t☑️ {glyphName}, {layer.name}: background not empty, not backed up")
			else:
				layer.background = layer.copy()

		italicAngle = layer.italicAngle or 0.0
		mayRecenter = recenter and not any(particle in glyphName.lower() for particle in exceptions)
		shiftedCount = 0
		for underscoreName, direction in pairs:
			underscoreAnchor = layer.anchors[underscoreName]
			oldX = underscoreAnchor.position.x
			newX = oldX
			if mayRecenter:
				centeredX = recenteredX(layer, underscoreAnchor.position.y, italicAngle)
				if centeredX is not None:
					newX = centeredX
			newX += direction * amount
			if newX != oldX:
				underscoreAnchor.position = NSPoint(newX, underscoreAnchor.position.y)
				shiftedCount += 1
				print(f"\t↔️ {glyphName}, {layer.name}: {underscoreName} {oldX:g} → {newX:g}")

			defaultAnchor = layer.anchors[underscoreName[1:]]
			if defaultAnchor:
				if moveAlong:
					if newX != oldX:
						defaultAnchor.position = NSPoint(defaultAnchor.position.x + newX - oldX, defaultAnchor.position.y)
				elif realign:
					straightPosition = NSPoint(underscoreAnchor.position.x, defaultAnchor.position.y)
					defaultAnchor.position = italicize(straightPosition, italicAngle, underscoreAnchor.position.y)
		return shiftedCount

	def shiftMain(self, sender=None):
		currentGlyphName = None
		try:
			Glyphs.clearLog()
			print("Anti-Italic Anchor Corrector:")
			self.SavePreferences()

			if Glyphs.font is None:
				self.setStatus("⚠️ No font open.")
				return
			targets = targetFonts(self.prefInt("masterScope"))
			if not targets:
				self.setStatus("⚠️ No italic master in scope.")
				return

			amount = self.prefInt("shiftAmount")
			realign = self.prefBool("realign")
			moveAlong = self.prefBool("moveAlong")
			recenter = self.prefBool("recenter")
			exceptions = nameParts(self.pref("recenterExceptions"))
			excluded = nameParts(self.pref("excludeNames"))
			backup = self.prefBool("backup")
			overwrite = self.prefBool("overwrite")

			self.setStatus("🛠️ Processing…")
			self.undoStore = []
			shiftedCount = 0
			layerCount = 0
			markCount = 0
			for font, masterIDs in targets:
				print(f"\n📄 {fontFileName(font)}")
				marks = marksInScope(font, self.prefInt("markScope"), masterIDs, excluded)
				markCount += len(marks)
				for mark in marks:
					currentGlyphName = mark.name
					self.setStatus(f"🔠 {mark.name}")
					for layer in mark.layers:
						if (layer.isMasterLayer or layer.isSpecialLayer) and layer.associatedMasterId in masterIDs:
							shifted = self.shiftLayer(font, layer, mark.name, amount, realign, moveAlong, recenter, exceptions, backup, overwrite)
							if shifted:
								layerCount += 1
								shiftedCount += shifted
				if font.currentTab:
					font.currentTab.redraw()
					font.currentTab.reflow()

			self.w.undoButton.enable(onOff=bool(self.undoStore))
			if not markCount:
				self.setStatus("⚠️ No marks to process.")
				return
			print(f"\nShifted {shiftedCount} anchors in {layerCount} layers of {markCount} marks.\nDone.")
			self.setStatus(f"✅ Shifted {shiftedCount} anchor{'' if shiftedCount == 1 else 's'} in {markCount} mark{'' if markCount == 1 else 's'}.")
			Glyphs.showNotification("Anti-Italic Anchor Corrector", f"Shifted {shiftedCount} anchors. Details in Macro Window.")

		except Exception as e:
			self.setStatus(f"❌ Error at {currentGlyphName}. Details in Macro Window." if currentGlyphName else "❌ Error. Details in Macro Window.")
			Glyphs.showMacroWindow()
			print(f"Anti-Italic Anchor Corrector Error: {e}")
			import traceback
			print(traceback.format_exc())


AntiItalicAnchorCorrector()

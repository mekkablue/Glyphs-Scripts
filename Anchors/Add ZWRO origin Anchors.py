# MenuTitle: Add ZWRO *origin Anchors
__doc__ = """
Insert *origin anchors for ZWRO in all combining marks of specified scripts. Works on the selected glyphs, all glyphs of the frontmost font, or all glyphs of all open fonts (see Scope).
"""

from AppKit import (
	NSColor, NSPoint, NSTextAlignmentRight, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut,
	NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical,
)
import vanilla
from GlyphsApp import Glyphs, Message
from mekkablue import mekkaObject, newAnchorWithName, UpdateButton, fontFileName, setMacroDivider, SteppingEditText, integerFormatter, makeWindowResizable, scopeFlags, fontsInScope, glyphsInScope


def moveMacroWindowSeparator(pos=20):
	setMacroDivider(pos / 100.0)


scopes = (
	"Selected marks",
	"All marks in frontmost font",
	"All marks in all open fonts",
)

positions = (
	"right sidebearing",  # 0
	"right bbox edge",    # 1
	"bbox center",        # 2
	"width center",       # 3
	"left bbox edge",     # 4
	"left sidebearing",   # 5
)


class AddZWROOriginAnchors(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"where": 1,  # right bbox edge
		"offset": 0,
		"scripts": "latin, thai",
		"excludeTransformed": 1,
		"excludeComposites": 1,
		"scope": 1,
		"reuseTab": 1,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 440
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Add *origin Anchors to Combining Marks",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15
		self.w.whereText = vanilla.TextBox("auto", "Add *origin anchors at", sizeStyle="small", selectable=True)
		self.w.where = vanilla.PopUpButton("auto", positions, sizeStyle="small", callback=self.SavePreferences)
		tooltip = "Where on the baseline you want the *origin anchor to go in each combining mark. Typically, in marks for an RTL script, you want it to be on the left; and in LTR marks, you want it to be on the right side of the shape."
		self.w.whereText.setToolTip(tooltip)
		self.w.where.setToolTip(tooltip)

		self.w.offsetText = vanilla.TextBox("auto", "Horizontal offset", sizeStyle="small", selectable=True)
		offsetFormatter = integerFormatter()
		self.w.offset = SteppingEditText("auto", "0", callback=self.SavePreferences, sizeStyle="small", formatter=offsetFormatter)
		tooltip = "The number entered here will be added to the calculated position. Negative numbers for moving to the left, positive numbers for moving the anchor further to the right."
		self.w.offsetText.setToolTip(tooltip)
		self.w.offset.setToolTip(tooltip)

		self.w.scriptsText = vanilla.TextBox("auto", "Marks of scripts", sizeStyle="small", selectable=True)
		self.w.scripts = vanilla.EditText("auto", "latin, thai", callback=self.SavePreferences, sizeStyle="small")
		self.w.scripts.getNSTextField().setPlaceholderString_("latin, thai")
		self.w.updateScripts = UpdateButton("auto", callback=self.updateScripts)
		tooltip = "Comma-separated list of scripts, e.g. ‘latin, thai’. Only marks whose script will match one listed here will be processed. Leave empty for ALL combining marks. Click the ⟳ button to populate with all scripts in the frontmost font."
		self.w.scriptsText.setToolTip(tooltip)
		self.w.scripts.setToolTip(tooltip)
		self.w.updateScripts.setToolTip(tooltip)

		self.w.excludeTransformed = vanilla.CheckBox("auto", "Exclude marks used in transformed components", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeTransformed.setToolTip("Do not add *origin anchors to marks that themselves are being used as scaled, slanted or rotated components inside other glyphs. Leave this on unless you know what you are doing, and you will be doing an insane amount of testing.")

		self.w.excludeComposites = vanilla.CheckBox("auto", "Exclude composites", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.excludeComposites.setToolTip("Ignore marks that contain components.")

		tooltip = "Which marks to process: the marks currently selected in the frontmost font, all marks of the frontmost font, or all marks of all open fonts. Only combining marks of the listed scripts get an *origin anchor."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", tuple(f"⚠️ {choice}" if index == 2 else choice for index, choice in enumerate(scopes)), callback=self.SavePreferences, sizeStyle="small")
		self.w.textScope.setToolTip(tooltip)
		self.w.scope.setToolTip(tooltip)

		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse current tab", value=True, callback=self.SavePreferences, sizeStyle="small")
		self.w.reuseTab.setToolTip("A tab with all processed marks opens in every font processed. If enabled, an already open tab of that font is reused instead of opening a new one.")

		# Status line:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		nsStatus = self.w.status.getNSTextField()
		nsStatus.setTextColor_(NSColor.tertiaryLabelColor())
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Add Anchors", callback=self.AddZWROOriginAnchorsMain)
		self.w.runButton.setToolTip("Add the *origin anchors to the combining marks.")
		self.w.setDefaultButton(self.w.runButton)
		nsRunButton = self.w.runButton.getNSButton()
		nsRunButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsRunButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# Labels: right-aligned, all as wide as the widest one
		labelNames = ("whereText", "offsetText", "scriptsText", "textScope")
		widestLabel = "whereText"  # the label with the longest text
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in labelNames if labelName != widestLabel
		]

		# checkboxes default to stretching vertically; let the window take its height from the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[whereText]-gap-[where]-inset-|",
				"H:|-inset-[offsetText]-gap-[offset]-inset-|",
				"H:|-inset-[scriptsText]-gap-[scripts]-gap-[updateScripts]-inset-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:[excludeTransformed]-(>=inset)-|",
				"H:[excludeComposites]-(>=inset)-|",
				"H:|-inset-[reuseTab]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-inset-[where]-row-[offset]-row-[scripts]-row-[scope]-row-[excludeTransformed]-checkRow-[excludeComposites]-checkRow-[reuseTab]-inset-[runButton]-inset-|",
				{"view1": self.w.whereText, "attribute1": "centerY", "view2": self.w.where, "attribute2": "centerY"},
				{"view1": self.w.offsetText, "attribute1": "centerY", "view2": self.w.offset, "attribute2": "centerY"},
				{"view1": self.w.scriptsText, "attribute1": "centerY", "view2": self.w.scripts, "attribute2": "centerY"},
				{"view1": self.w.updateScripts, "attribute1": "centerY", "view2": self.w.scripts, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.excludeTransformed, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeComposites, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + widthRules,
			metrics={"inset": 15, "gap": 8, "row": 6, "checkRow": 5},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateScripts(self, sender=None):
		font = Glyphs.font
		if not font:
			return
		scripts = []
		for g in font.glyphs:
			if g.script and g.script not in scripts:
				scripts.append(g.script)
		self.w.scripts.set(", ".join(scripts))
		self.SavePreferences()

	def updateUI(self, sender=None):
		self.w.status.set(self.prediction())

	def transformedNames(self, font):
		"""Names of all glyphs that are used as scaled, slanted or rotated component somewhere in the font."""
		names = set()
		for glyph in font.glyphs:
			for layer in glyph.layers:
				if layer.isMasterLayer or layer.isSpecialLayer:
					for component in layer.components:
						if component.transform[:4] != (1.0, 0.0, 0.0, 1.0):
							names.add(component.componentName)
		return names

	def prediction(self):
		allFonts, allGlyphs, _ = scopeFlags(self.prefInt("scope"))
		theseFonts = fontsInScope(allFonts)
		if not theseFonts:
			return "⚠️ No font open."
		excludeComposites = bool(self.pref("excludeComposites"))
		excludeTransformed = bool(self.pref("excludeTransformed"))
		scriptNames = [scriptName.strip() for scriptName in self.pref("scripts").split(",") if scriptName.strip()]
		markCount = 0
		for thisFont in theseFonts:
			transformed = self.transformedNames(thisFont) if excludeTransformed else set()
			for glyph in glyphsInScope(thisFont, allGlyphs):
				if glyph.category != "Mark" or glyph.subCategory != "Nonspacing":
					continue
				if not (glyph.script in scriptNames or ("latin" in scriptNames and glyph.script is None) or not scriptNames):
					continue
				if excludeComposites and any(layer.components for layer in glyph.layers if layer.isMasterLayer or layer.isSpecialLayer):
					continue
				if glyph.name in transformed:
					continue
				markCount += 1
		return f"🔮 Will add *origin to {markCount} mark{'' if markCount == 1 else 's'}."

	def AddZWROOriginAnchorsMain(self, sender=None):
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			allFonts, allGlyphs, _ = scopeFlags(self.prefInt("scope"))
			theseFonts = fontsInScope(allFonts)
			if not theseFonts:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
				return

			reuseTab = bool(self.pref("reuseTab"))
			excludeComposites = bool(self.pref("excludeComposites"))
			excludeTransformed = bool(self.pref("excludeTransformed"))
			scriptNames = [scriptName.strip() for scriptName in self.pref("scripts").split(",") if scriptName.strip()]
			offset = self.prefInt("offset")
			where = self.prefInt("where")

			self.setStatus("🛠️ Processing…")
			print("Add ZWRO origin Anchors Report\n")
			glyphCount = 0
			anchorCount = 0
			for thisFont in theseFonts:
				print(f"📄 {fontFileName(thisFont)}")
				glyphsForTab = []
				transformedNames = self.transformedNames(thisFont) if excludeTransformed else set()

				for glyph in glyphsInScope(thisFont, allGlyphs):
					self.setStatus(f"🔠 {glyph.name}")
					if glyph.category != "Mark" or glyph.subCategory != "Nonspacing":
						continue
					addToTab = False
					if glyph.script in scriptNames or ("latin" in scriptNames and glyph.script is None) or not scriptNames:
						if excludeComposites and any([layer.components for layer in glyph.layers if layer.isMasterLayer or layer.isSpecialLayer]):
							print(f"⚠️ Skipping {glyph.name} because it is a composite and composites are excluded.")
							continue

						if excludeTransformed:
							if glyph.name in transformedNames:
								print(f"⚠️ Skipping {glyph.name} because it is used in a transformed component.")
								countAnchors = 0
								for layer in glyph.layers:
									originAnchor = layer.anchors["*origin"]
									if originAnchor:
										countAnchors += 1
										del layer.anchors["*origin"]
								if countAnchors:
									print(f"🚫 Removed {countAnchors} existing anchor{'' if countAnchors == 1 else 's'} in all layers of {glyph.name}.")
								continue

						for layer in glyph.layers:
							if layer.isMasterLayer or layer.isSpecialLayer:
								addToTab = True
								x = 0  # default where = 5; left sidebearing
								if where == 0:
									# "right sidebearing", # 0
									x = layer.width
								elif where == 1:
									# "right bbox edge",   # 1
									if layer.shapes:
										x = layer.bounds.origin.x + layer.bounds.size.width
								elif where == 2:
									# "bbox center",       # 2
									if layer.shapes:
										x = layer.bounds.origin.x + layer.bounds.size.width / 2
								elif where == 3:
									# "width center",      # 3
									x = layer.width / 2
								elif where == 4:
									# "left bbox edge",    # 4
									if layer.shapes:
										x = layer.bounds.origin.x
								x += offset
								anchorPosition = NSPoint(x, 0)
								anchor = newAnchorWithName("*origin", anchorPosition)
								layer.anchors.append(anchor)
								anchorCount += 1
								print(f"⚓️ {glyph.name}, {layer.name}: added {anchor.name} at {int(anchor.position.x)}x 0y")

					if addToTab:
						glyphCount += 1
						glyphsForTab.append(glyph.name)

				if glyphsForTab:
					tabText = "/" + "/".join(glyphsForTab)
					if reuseTab and thisFont.currentTab:
						thisFont.currentTab.text = tabText
					else:
						thisFont.newTab(tabText)

				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

			# Glyphs.showMacroWindow()
			moveMacroWindowSeparator()
			summary = f"Added {anchorCount} *origin anchor{'' if anchorCount == 1 else 's'} in {glyphCount} mark{'' if glyphCount == 1 else 's'}."
			self.setStatus(f"✅ {summary}")
			print(f"\n✅ {summary}")
			Glyphs.showNotification("Add ZWRO origin Anchors", f"{summary} Details in Macro Window.")

		except Exception as e:
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			self.setStatus("❌ Error, see Macro Window.")
			print(f"Add ZWRO origin Anchors Error: {e}")
			import traceback
			print(traceback.format_exc())


AddZWROOriginAnchors()

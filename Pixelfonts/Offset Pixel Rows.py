# MenuTitle: Offset Pixel Rows
__doc__ = """
Offsets each row of pixels by a percentage. Rhythm of 2 = every other line offset by half of a pixel’s width; rhythm of 3 = every second line by a third, every third line by two thirds; and so on. Useful for offsetting hexagon-shaped pixels, etc.
"""

import vanilla
from mekkablue import mekkaObject, UpdateButton, match, reportFontName, SteppingEditText, integerFormatter, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope
from GlyphsApp import Glyphs, Message
from AppKit import (
	NSColor,
	NSLayoutPriorityDefaultLow,
	NSLayoutConstraintOrientationHorizontal,
	NSLayoutConstraintOrientationVertical,
	NSLayoutPriorityDefaultHigh,
	NSLayoutPriorityRequired,
	NSLayoutPriorityWindowSizeStayPut,
	NSTextAlignmentRight,
)


class OffsetPixelRows(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"scope": 1,
		"pixelWidth": 100,
		"pixelName": "*pix*",
		"rhythm": 2,
		"shouldResetGrid": True,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 290
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Offset Pixel Rows",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		tooltipText = "Will increasingly offset every n lines, first line not at all, each following line by 1/n pixel more. Use negative number for moving to the left."
		self.w.rhythmText = vanilla.TextBox("auto", "Line rhythm", sizeStyle="small", selectable=True)
		rhythmFormatter = integerFormatter()
		self.w.rhythm = SteppingEditText("auto", "2", callback=self.SavePreferences, sizeStyle="small", formatter=rhythmFormatter)
		self.w.rhythmText.setToolTip(tooltipText)
		self.w.rhythm.setToolTip(tooltipText)

		tooltipText = "Only components matching this name will be moved. You can use ? and * as wildcards. Leave empty for all components."
		self.w.pixelNameText = vanilla.TextBox("auto", "Pixel name", sizeStyle="small", selectable=True)
		self.w.pixelName = vanilla.EditText("auto", "*pix*", callback=self.SavePreferences, sizeStyle="small")
		self.w.pixelNameText.setToolTip(tooltipText)
		self.w.pixelName.setToolTip(tooltipText)

		tooltipText = "Pixel size. All offsets are calculated based on this"
		self.w.pixelWidthText = vanilla.TextBox("auto", "Pixel width", sizeStyle="small", selectable=True)
		pixelWidthFormatter = integerFormatter(1)
		self.w.pixelWidth = SteppingEditText("auto", "100", callback=self.SavePreferences, sizeStyle="small", formatter=pixelWidthFormatter)
		self.w.pixelWidthText.setToolTip(tooltipText)
		self.w.pixelWidth.setToolTip(tooltipText)
		self.w.pixelWidthUpdate = UpdateButton("auto", callback=self.updateUI)
		self.w.pixelWidthUpdate.setToolTip("Take the pixel width from the grid of the frontmost font.")

		tooltipText = "Which glyphs and masters get their pixel rows offset: current or all masters of the selected glyphs, of all glyphs in the frontmost font, or all masters of all glyphs in all open fonts."
		self.w.scopeText = vanilla.TextBox("auto", "Scope", sizeStyle="small", selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=True), callback=self.SavePreferences, sizeStyle="small")
		self.w.scopeText.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.shouldResetGrid = vanilla.CheckBox("auto", "Reset grid to pixel width ÷ rhythm", value=False, callback=self.SavePreferences, sizeStyle="small")
		self.w.shouldResetGrid.setToolTip("Sets the font's grid step to the pixel width divided by the line rhythm, so the offset pixels snap to the grid.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows what the script is doing, and how many pixel components it offset.")

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Offset", callback=self.OffsetPixelRowsMain)
		self.w.runButton.setToolTip("Offsets the rows of pixels by the percentage defined by the line rhythm.")
		self.w.setDefaultButton(self.w.runButton)

		# the status line takes the leftover width and truncates instead of widening the window:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# labels in front of fields: right-aligned, one shared width
		labelNames = ("rhythmText", "pixelNameText", "pixelWidthText", "scopeText")
		widestLabel = "pixelWidthText"
		for labelName in labelNames:
			nsLabel = getattr(self.w, labelName).getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)
		widthRules = [
			{"view1": getattr(self.w, labelName), "attribute1": "width", "view2": getattr(self.w, widestLabel), "attribute2": "width"}
			for labelName in labelNames if labelName != widestLabel
		]

		self.w.scope.getNSPopUpButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; hug so the window is as tall as its content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[rhythmText]-gap-[rhythm(60)]-(>=inset)-|",
				"H:|-inset-[pixelNameText]-gap-[pixelName]-inset-|",
				"H:|-inset-[pixelWidthText]-gap-[pixelWidth(60)]-gap-[pixelWidthUpdate(20)]-(>=inset)-|",
				"H:[shouldResetGrid]-(>=inset)-|",
				"H:|-inset-[scopeText]-gap-[scope(>=100)]-inset-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-inset-[rhythm]-row-[pixelName]-row-[pixelWidth]-row-[shouldResetGrid]-row-[scope]-inset-[runButton]-inset-|",
				{"view1": self.w.rhythmText, "attribute1": "centerY", "view2": self.w.rhythm, "attribute2": "centerY"},
				{"view1": self.w.pixelNameText, "attribute1": "centerY", "view2": self.w.pixelName, "attribute2": "centerY"},
				{"view1": self.w.pixelWidthText, "attribute1": "centerY", "view2": self.w.pixelWidth, "attribute2": "centerY"},
				{"view1": self.w.pixelWidthUpdate, "attribute1": "centerY", "view2": self.w.pixelWidth, "attribute2": "centerY"},
				{"view1": self.w.scopeText, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				# the checkbox starts where the fields start:
				{"view1": self.w.shouldResetGrid, "attribute1": "leading", "view2": self.w.pixelWidth, "attribute2": "leading"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			] + widthRules,
			metrics={"inset": inset, "gap": 8, "row": 6, "checkRow": 5},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		if not self.LoadPreferences():
			print("⚠️ ‘Offset Pixel Rows’ could not load preferences. Will resort to defaults.")

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		font = Glyphs.font
		if not font:
			return

		if sender is self.w.pixelWidthUpdate:
			self.setPref("pixelWidth", int(font.gridLength))
			self.LoadPreferences()

	def OffsetPixelRowsMain(self, sender=None):
		lastItem = ""
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			if not self.SavePreferences():
				print("⚠️ ‘Offset Pixel Rows’ could not write preferences.")

			allFonts, allGlyphs, allMasters = scopeFlags(self.prefInt("scope"), withMasters=True)
			thisFonts = fontsInScope(allFonts)
			if not thisFonts:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				pixelWidth = self.prefInt("pixelWidth")
				pixelName = self.pref("pixelName")
				rhythm = self.prefInt("rhythm")
				if rhythm == 0:
					self.setStatus("⚠️ The line rhythm must not be 0.")
					Message(title="Invalid Rhythm", message="The line rhythm must not be 0. Use 2 or higher, or a negative number for moving to the left.", OKButton=None)
					return
				shouldResetGrid = self.pref("shouldResetGrid")
				self.setStatus("🛠️ Offsetting pixel rows…")
				offsetCount = 0

				for thisFont in thisFonts:
					print(f"Offset Pixel Rows Report for {reportFontName(thisFont)}")
					print()
					currentMasterID = thisFont.selectedFontMaster.id

					if shouldResetGrid:
						thisFont.grid = abs(int(pixelWidth))
						thisFont.gridSubDivisions = abs(int(rhythm))

					for glyph in glyphsInScope(thisFont, allGlyphs):
						lastItem = glyph.name
						self.setStatus(f"🔠 {glyph.name}")
						print(f"🔤 {glyph.name}")
						for layer in glyph.layers:
							if not layer.components:
								continue

							if not layer.isMasterLayer or layer.isSpecialLayer:
								continue

							if not (allMasters or layer.associatedMasterId == currentMasterID):
								continue

							for component in layer.components:
								if pixelName and not match(pixelName, component.componentName):
									continue

								verticalPosition = component.y
								offsetFactor = int(verticalPosition / pixelWidth) % rhythm
								if offsetFactor:
									component.x += (rhythm / abs(rhythm)) * offsetFactor * pixelWidth / rhythm
									offsetCount += 1

					if thisFont.currentTab:
						thisFont.currentTab.redraw()
						thisFont.currentTab.reflow()
					else:
						thisFont.fontView.redraw()

				self.setStatus(f"✅ Offset {offsetCount} pixel components.")

			print("\nDone.")

		except Exception as e:
			self.setStatus(f"❌ Error at 🔠 {lastItem}" if lastItem else "❌ Error.")
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Offset Pixel Rows Error: {e}")
			import traceback
			print(traceback.format_exc())


OffsetPixelRows()

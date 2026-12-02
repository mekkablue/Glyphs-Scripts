# MenuTitle: Find Close Encounters of Orthogonal Line Segments
__doc__ = """
Goes through all vertical and horizontal line segments in the current master or all masters of the selected glyphs or of all glyphs of the frontmost font, or in all masters of all glyphs of all open fonts (see Scope), and finds pairs that are close, but do not align completely.
"""

import vanilla
from AppKit import NSColor, NSTextAlignmentRight, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut
from Foundation import NSPoint
from GlyphsApp import Glyphs, GSGuide, Message
from mekkablue import mekkaObject, fontFileName, SteppingEditText, decimalFormatter, makeWindowResizable, scopeChoices, scopeFlags, fontsInScope, glyphsInScope
from mekkablue.geometry import angle


class FindCloseEncounters(mekkaObject):
	prefDict = {
		# "prefName": defaultValue,
		"threshold": 2,
		"includeComposites": True,
		"includeNonExporting": True,
		"excludeGlyphs": True,
		"excludeGlyphsContaining": ".ornm, .dnom, .numr, superior, inferior, .blackCircled, apple, BlackIndex",
		"reuseTab": True,
		"scope": 3,
	}
	markerEmoji = "😰"

	def __init__(self):
		# Window 'self.w':
		windowWidth = 480
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Find Close Encounters of Orthogonal Line Segments",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Find orthogonal line segments that are close but not aligning:", sizeStyle='small', selectable=True)

		formatter = decimalFormatter(0)
		self.w.thresholdText = vanilla.TextBox("auto", "Max distance in units:", sizeStyle='small', selectable=True)
		tooltipText = "Maximum distance in units between two orthogonal line segments for them to be reported as a close encounter."
		self.w.thresholdText.setToolTip(tooltipText)
		self.w.threshold = SteppingEditText("auto", self.prefDict["threshold"], callback=self.SavePreferences, sizeStyle='small', formatter=formatter)
		self.w.threshold.setToolTip(tooltipText)

		self.w.includeComposites = vanilla.CheckBox("auto", "Include composites (otherwise only glyphs with paths)", value=self.prefDict["includeComposites"], callback=self.SavePreferences, sizeStyle='small')
		self.w.includeComposites.setToolTip("Also checks glyphs that have no paths of their own, i.e., composites. If off, only glyphs with paths are checked.")
		self.w.includeNonExporting = vanilla.CheckBox("auto", "Include non-exporting glyphs", value=self.prefDict["includeNonExporting"], callback=self.SavePreferences, sizeStyle='small')
		self.w.includeNonExporting.setToolTip("Also checks glyphs that are set not to export.")

		self.w.excludeGlyphs = vanilla.CheckBox("auto", "Exclude glyphs containing:", value=True, callback=self.SavePreferences, sizeStyle='small')
		tooltipText = "Comma-separated list of name fragments. Glyphs whose names contain any of them are skipped."
		self.w.excludeGlyphs.setToolTip(tooltipText)
		self.w.excludeGlyphsContaining = vanilla.EditText("auto", self.prefDict["excludeGlyphsContaining"], callback=self.SavePreferences, sizeStyle='small')
		self.w.excludeGlyphsContaining.setToolTip(tooltipText)

		tooltipText = "Which layers of which glyphs to check: the current master (with its special layers) or all masters of the selected glyphs, of all glyphs in the frontmost font, or (last entry) all masters of all glyphs in all open fonts (slow for large fonts)."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle='small', selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices(withMasters=True, warn=(4, )), callback=self.SavePreferences, sizeStyle='small')
		self.w.textScope.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.reuseTab = vanilla.CheckBox("auto", "Reuse current tab for report", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.reuseTab.setToolTip("Shows the report in the current tab instead of opening a new tab.")

		# Status line:
		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		nsStatus = self.w.status.getNSTextField()
		nsStatus.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		nsStatus.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Find", callback=self.FindCloseEncountersMain)
		self.w.runButton.setToolTip("Finds close but not aligning orthogonal line segments and reports them in a tab.")
		self.w.setDefaultButton(self.w.runButton)
		nsRunButton = self.w.runButton.getNSButton()
		nsRunButton.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		nsRunButton.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# checkboxes stretch vertically by default; with everything hugging, the window
		# ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# the labels are right-aligned and share one width (see the width rule), so both controls start at the same x:
		for label in (self.w.thresholdText, self.w.textScope):
			nsLabel = label.getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# the checkbox hugs its title, the field behind it takes the leftover width:
		self.w.excludeGlyphs.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.excludeGlyphsContaining.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[thresholdText]-gap-[threshold(50)]-(>=inset)-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:[includeComposites]-(>=inset)-|",
				"H:[includeNonExporting]-(>=inset)-|",
				"H:[excludeGlyphs]-gap-[excludeGlyphsContaining]-inset-|",
				"H:|-inset-[reuseTab]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-inset-[descriptionText]-row-[threshold]-row-[scope]-row-[includeComposites]-stackRow-[includeNonExporting]-stackRow-[excludeGlyphsContaining]-stackRow-[reuseTab]-inset-[runButton]-inset-|",
				{"view1": self.w.thresholdText, "attribute1": "centerY", "view2": self.w.threshold, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.textScope, "attribute1": "width", "view2": self.w.thresholdText, "attribute2": "width"},
				{"view1": self.w.includeComposites, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.includeNonExporting, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeGlyphs, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.excludeGlyphs, "attribute1": "centerY", "view2": self.w.excludeGlyphsContaining, "attribute2": "centerY"},
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "row": 8, "stackRow": 8},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def updateUI(self, sender=None):
		self.w.excludeGlyphsContaining.enable(self.pref("excludeGlyphs"))
		self.w.runButton.enable(abs(self.prefFloat("threshold")) > 0)

	def FindCloseEncountersMain(self, sender=None):
		lastItem = "start"
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			# read prefs:
			threshold = abs(self.prefFloat("threshold"))
			includeComposites = self.pref("includeComposites")
			includeNonExporting = self.pref("includeNonExporting")
			excludeGlyphs = self.pref("excludeGlyphs")
			excludeGlyphsContaining = [particle.strip() for particle in self.pref("excludeGlyphsContaining").split(",") if particle.strip()]
			reuseTab = self.pref("reuseTab")
			allFonts, allGlyphs, allMasters = scopeFlags(self.prefInt("scope"), withMasters=True)

			theseFonts = fontsInScope(allFonts)
			if not theseFonts:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
				return

			self.setStatus("🛠️ Processing…")
			totalLayers = 0
			checkedGlyphs = 0
			affectedFonts = 0

			for thisFont in theseFonts:
				print("Find Close Encounters of Orthogonal Line Segments Report for %s" % fontFileName(thisFont))
				print()

				currentMasterID = thisFont.selectedFontMaster.id
				collectedLayers = []
				for g in glyphsInScope(thisFont, allGlyphs):
					lastItem = g.name
					self.setStatus("🔠 %s" % lastItem)
					checkedGlyphs += 1

					# cleaning up existing guide markers
					for layer in g.layers:
						if not layer.isMasterLayer and not layer.isSpecialLayer:
							continue
						if layer.guides:
							for i in range(len(layer.guides) - 1, -1, -1):
								guide = layer.guides[i]
								if guide.name and guide.name.startswith(self.markerEmoji):
									del layer.guides[i]

					# see if glyph/layer needs to be skipped:
					if not g.export and not includeNonExporting:
						continue
					if excludeGlyphs:
						particleInGlyphName = [particle in g.name for particle in excludeGlyphsContaining]
						if any(particleInGlyphName):
							continue
					for layer in g.layers:
						if not layer.isMasterLayer and not layer.isSpecialLayer:
							continue
						if not allMasters and layer.associatedMasterId != currentMasterID:
							continue
						if not layer.paths and not includeComposites:
							continue

						# look for line segments:
						decomposedLayer = layer.copyDecomposedLayer()
						segmentDict = {
							0: [],
							90: [],
						}
						for path in decomposedLayer.paths:
							for segment in path.segments:
								if len(segment) == 2:
									segmentAngle = int(angle(segment[0], segment.lastPoint()) % 180)
									if segmentAngle in segmentDict.keys():
										#  0 deg --> compare y
										# 90 deg --> compare x
										segmentDict[segmentAngle].append(segment.middlePoint()[int(1 - segmentAngle / 90)])
						for segmentAngle in segmentDict.keys():
							coords = sorted(set(segmentDict[segmentAngle]))
							if len(coords) > 1:
								for i in range(1, len(coords)):
									prevCoord = coords[i - 1]
									thisCoord = coords[i]
									dist = abs(thisCoord - prevCoord)
									if dist <= threshold:
										print("%s 📐%i 🔢 %i ~ %i 🔠 %s (%s)" % (
											self.markerEmoji,
											segmentAngle,
											prevCoord,
											thisCoord,
											g.name,
											layer.name,
										))
										for coord in prevCoord, thisCoord:
											gd = GSGuide()
											gd.angle = segmentAngle
											gd.name = "%s %i" % (self.markerEmoji, coord)
											gd.position = NSPoint(
												0 if segmentAngle == 0 else coord,
												0 if segmentAngle == 90 else coord,
											)
											layer.guides.append(gd)
										if layer not in collectedLayers:
											collectedLayers.append(layer)

				if collectedLayers:
					if reuseTab and thisFont.currentTab:
						tab = thisFont.currentTab
					else:
						tab = thisFont.newTab()
					tab.layers = collectedLayers
					totalLayers += len(collectedLayers)
					affectedFonts += 1
				elif len(theseFonts) == 1:
					Message(
						title="No close encounters found",
						message="Congratulations! No non-aliging line segments not further than %iu in this font." % abs(threshold),
						OKButton=None,
					)
				else:
					print("✅ No close encounters found in this font.")
				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

			if totalLayers:
				self.setStatus("✅ Found %i layer%s with close encounters in %i font%s, checked %i glyph%s." % (
					totalLayers,
					"" if totalLayers == 1 else "s",
					affectedFonts,
					"" if affectedFonts == 1 else "s",
					checkedGlyphs,
					"" if checkedGlyphs == 1 else "s",
				))
			else:
				self.setStatus("✅ No close encounters found in %i glyph%s." % (checkedGlyphs, "" if checkedGlyphs == 1 else "s"))

			self.w.close()  # delete if you want window to stay open

			# Final report:
			Glyphs.showNotification(
				f"{thisFont.familyName}: Done",
				"Find Close Encounters of Orthogonal Line Segments is finished. Details in Macro Window",
			)
			print("\nDone.")

		except Exception as e:
			self.setStatus("❌ Error at %s. Details in Macro Window." % lastItem)
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print(f"Find Close Encounters of Orthogonal Line Segments Error: {e}")
			import traceback
			print(traceback.format_exc())


FindCloseEncounters()

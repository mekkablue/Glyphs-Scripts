# MenuTitle: Merge Suffixed Glyphs into Color Layers
__doc__ = """
Takes the master layer of suffixed glyphs (e.g., x.shadow, x.body, x.front) and turns them in a specified order into CPAL Color layers of the unsuffixed glyph (e.g., Color 1, Color 0, Color 2 of x).
"""

from copy import copy
import vanilla
from mekkablue import mekkaObject, getLegibleFont, makeWindowResizable
from GlyphsApp import Glyphs, Message
from AppKit import NSColor, NSLayoutConstraintOrientationHorizontal, NSLayoutConstraintOrientationVertical, NSLayoutPriorityDefaultHigh, NSLayoutPriorityDefaultLow, NSLayoutPriorityRequired, NSLayoutPriorityWindowSizeStayPut


class MergeSuffixedGlyphsIntoColorLayers(mekkaObject):
	prefDict = {
		"indexToSuffix": "# CPAL index, followed by ‘=’, followed by glyph name suffix\n# list them in chronological order, i.e., bottom-up\n# use hashtags for comments\n0=.shadow\n2=.body\n1=.front",
		"disableSuffixedGlyphs": 1,
		"deletePreexistingColorLayers": 1,
		"processCompleteFont": 1,
	}

	def __init__(self):
		# Window 'self.w':
		windowWidth = 420
		windowHeight = 300
		# resizable, so the user can enlarge the text editor:
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Merge Suffixed Glyphs into Color Layers",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and size
		)

		# UI elements:
		inset = 15

		self.w.descriptionText = vanilla.TextBox("auto", "Merge suffixed glyphs into the following color indexes:", sizeStyle='small', selectable=True)

		self.w.indexToSuffix = vanilla.TextEditor("auto", "# Syntax: CPAL index = glyph name suffix\n# list them in chronological order (bottom-up)\n# use hashtags for comments\n0=.shadow\n2=.body\n1=.front", callback=self.SavePreferences, checksSpelling=False)
		# self.w.indexToSuffix.setToolTip("Syntax: colorindex=.suffix, use hashtags for comments. List them in chronological order (bottom-up). Example:\n0=.shadow\n2=.body\n1=.front")

		self.w.indexToSuffix.getNSScrollView().setHasVerticalScroller_(1)
		self.w.indexToSuffix.getNSScrollView().setHasHorizontalScroller_(1)
		self.w.indexToSuffix.getNSScrollView().setRulersVisible_(0)

		legibleFont = getLegibleFont()

		textView = self.w.indexToSuffix.getNSTextView()
		textView.setFont_(legibleFont)
		textView.setHorizontallyResizable_(1)
		textView.setVerticallyResizable_(1)
		textView.setAutomaticDataDetectionEnabled_(1)
		textView.setAutomaticLinkDetectionEnabled_(1)
		textView.setDisplaysLinkToolTips_(1)
		textSize = textView.minSize()
		textSize.width = 1000
		textView.setMinSize_(textSize)

		self.w.disableSuffixedGlyphs = vanilla.CheckBox("auto", "Deactivate export for glyphs with listed suffixes", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.disableSuffixedGlyphs.setToolTip("Turns off export for the glyphs with the listed suffixes, because they are merged into the color layers.")

		self.w.deletePreexistingColorLayers = vanilla.CheckBox("auto", "Delete preexisting Color layers in target glyphs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.deletePreexistingColorLayers.setToolTip("Deletes the Color layers that already exist in the target glyphs before adding the new ones.")

		self.w.processCompleteFont = vanilla.CheckBox("auto", "Process complete font (otherwise only add into selected glyphs)", value=False, callback=self.SavePreferences, sizeStyle='small')
		self.w.processCompleteFont.setToolTip("If checked, processes all suitable glyphs in the font. Otherwise only the selected glyphs receive color layers.")

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows which glyph the script is working on, and how many glyphs received color layers.")

		# Run Button:
		self.w.runButton = vanilla.Button("auto", "Merge", callback=self.MergeSuffixedGlyphsIntoColorLayersMain)
		self.w.runButton.setToolTip("Merges the suffixed glyphs into color layers of the unsuffixed glyphs.")
		# self.w.setDefaultButton(self.w.runButton)

		# everything hugs its content vertically, except the text editor, which takes the leftover height:
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)
		self.w.indexToSuffix.getNSScrollView().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationVertical)

		# the status line takes the leftover width and truncates; the button stays as wide as its title needs:
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[indexToSuffix]-inset-|",
				"H:|-inset-[disableSuffixedGlyphs]-(>=inset)-|",
				"H:|-inset-[deletePreexistingColorLayers]-(>=inset)-|",
				"H:|-inset-[processCompleteFont]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=80)]-inset-|",
				"V:|-gap-[descriptionText]-gap-[indexToSuffix(>=100)]-gap-[disableSuffixedGlyphs]-checkRow-[deletePreexistingColorLayers]-checkRow-[processCompleteFont]-inset-[runButton]-inset-|",
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
			],
			metrics={"inset": inset, "gap": 8, "checkRow": 5},
		)

		makeWindowResizable(self.w, vertical=True)  # resizable, limits in content sizes

		# Load Settings:
		self.LoadPreferences()

		# Open window and focus on it:
		self.w.open()
		self.w.makeKey()

	def nameContainsAnyOfTheseSuffixes(self, glyphName, allSuffixes):
		for suffix in allSuffixes:
			if suffix in glyphName:
				return True
		return False

	def allSuffixes(self, suffixMapping):
		suffixes = []
		for mapping in suffixMapping:
			suffix = mapping[0]
			suffixes.append(suffix)
		return set(suffixes)

	def parseIndexSuffixList(self, textEntry):
		suffixMapping = []
		for line in textEntry.splitlines():
			if "#" in line:
				hashtagOffset = line.find("#")
				line = line[:hashtagOffset]
			if "=" in line:
				items = line.split("=")
				colorIndex = int(items[0].strip())
				suffix = items[1].strip().split()[0]
				suffixMapping.append((suffix, colorIndex))
		return suffixMapping

	def MergeSuffixedGlyphsIntoColorLayersMain(self, sender=None):
		lastItem = ""
		try:
			# clear macro window log:
			Glyphs.clearLog()

			# update settings to the latest user input:
			self.SavePreferences()

			thisFont = Glyphs.font  # frontmost font
			if thisFont is None:
				self.setStatus("⚠️ No font open.")
				Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			else:
				print("Merge Suffixed Glyphs into Color Layers Report for %s" % thisFont.familyName)
				if thisFont.filepath:
					print(thisFont.filepath)
				else:
					print("⚠️ The font file has not been saved yet.")
				print()

				indexToSuffix = self.pref("indexToSuffix")
				disableSuffixedGlyphs = self.pref("disableSuffixedGlyphs")
				deletePreexistingColorLayers = self.pref("deletePreexistingColorLayers")
				processCompleteFont = self.pref("processCompleteFont")

				suffixMapping = self.parseIndexSuffixList(indexToSuffix)
				if not suffixMapping:
					self.setStatus("⚠️ No mapping found. Use colorindex=.suffix.")
					Message(title="Merge Error", message="No mapping could be derived from your text entry. Stick to the colorindex=.suffix syntax.", OKButton=None)
				else:
					allSuffixes = self.allSuffixes(suffixMapping)
					if processCompleteFont:
						glyphsToProcess = [g for g in thisFont.glyphs if not self.nameContainsAnyOfTheseSuffixes(g.name, allSuffixes)]
					else:
						glyphsToProcess = [layer.parent for layer in thisFont.selectedLayers if not self.nameContainsAnyOfTheseSuffixes(layer.parent.name, allSuffixes)]

					self.setStatus(f"🛠️ Merging into {len(glyphsToProcess)} glyphs…")
					mergedLayerCount = 0
					for targetGlyph in glyphsToProcess:
						glyphName = targetGlyph.name
						lastItem = glyphName
						self.setStatus(f"🔠 {glyphName}")
						print("🔠 %s" % glyphName)

						if deletePreexistingColorLayers:
							print("⚠️ Deleting preexisting Color layers...")
							for i in reversed(range(len(targetGlyph.layers))):
								potentialColorLayer = targetGlyph.layers[i]
								if not potentialColorLayer.isMasterLayer:
									deleteThisLayer = False
									try:
										# GLYPHS 3
										if potentialColorLayer.isColorPaletteLayer():
											deleteThisLayer = True
									except:
										# GLYPHS 2
										if potentialColorLayer.name.startswith("Color "):
											deleteThisLayer = True

									if deleteThisLayer:
										print("  🚫 Removing Color layer ‘%s’" % potentialColorLayer.name)
										targetGlyph.removeLayerForId_(potentialColorLayer.layerId)

						for mapping in suffixMapping:
							suffix = mapping[0]
							colorIndex = mapping[1]
							suffixGlyphName = "%s%s" % (glyphName, suffix)
							suffixGlyph = thisFont.glyphs[suffixGlyphName]
							if not suffixGlyph:
								print("⚠️ Not found: %s" % suffixGlyphName)
							else:
								print("✅ Merging %s into CPAL Color %i" % (suffixGlyphName, colorIndex))
								if suffixGlyph.export and disableSuffixedGlyphs:
									suffixGlyph.export = False

								for master in thisFont.masters:
									mID = master.id
									colorLayer = copy(suffixGlyph.layers[mID])
									colorLayer.associatedMasterId = mID
									colorLayer.attributes["colorPalette"] = colorIndex  # makes it a CPAL layer
									targetGlyph.layers.append(colorLayer)
									mergedLayerCount += 1

				# self.w.close()  # delete if you want window to stay open
				if suffixMapping:  # otherwise the warning stays in the status line
					self.setStatus(f"✅ Added {mergedLayerCount} color layers to {len(glyphsToProcess)} glyphs.")

				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

				# Final report:
				Glyphs.showNotification(
					"%s: Done" % (thisFont.familyName),
					"Merge Suffixed Glyphs into Color Layers is finished. Details in Macro Window",
				)
				print("\nDone.")

		except Exception as e:
			self.setStatus(f"❌ Error at 🔠 {lastItem}")
			# brings macro window to front and reports error:
			Glyphs.showMacroWindow()
			print("Merge Suffixed Glyphs into Color Layers Error: %s" % e)
			import traceback
			print(traceback.format_exc())


MergeSuffixedGlyphsIntoColorLayers()

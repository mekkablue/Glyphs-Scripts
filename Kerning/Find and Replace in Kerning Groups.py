# MenuTitle: Find and Replace in Kerning Groups
__doc__ = """
Finds and replaces text in the metrics keys of selected glyphs. Leave the Find string blank to hang the replace string at the end of the metrics keys.
"""

import vanilla
from mekkablue import mekkaObject, makeWindowResizable
from GlyphsApp import Glyphs, Message

try:
	from GlyphsApp import LTR as GSLTR, RTL as GSRTL, LTRTTB as GSVertical
except ImportError:
	from GlyphsApp import GSLTR, GSRTL, GSVertical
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


class KerningGroupReplacer(mekkaObject):
	prefDict = {
		"leftSearchFor": "",
		"leftReplaceBy": "",
		"rightSearchFor": "",
		"rightReplaceBy": "",
	}

	def __init__(self):
		windowWidth = 335
		windowHeight = 1  # Auto Layout grows the window to the height the content needs
		self.w = vanilla.FloatingWindow(
			(windowWidth, windowHeight),  # default window size
			"Find and Replace in Kerning Groups",  # window title
			autosaveName=self.domain("mainwindow")  # stores last window position and width
		)

		inset = 12

		self.w.descriptionText = vanilla.TextBox("auto", "In selected glyphs, replace in group names:", sizeStyle='small', selectable=True)

		self.w.text_left = vanilla.TextBox("auto", "Left Groups", sizeStyle='small')
		self.w.text_right = vanilla.TextBox("auto", "Right Groups", sizeStyle='small')

		self.w.text_Find = vanilla.TextBox("auto", "Find", sizeStyle='small')
		self.w.leftSearchFor = vanilla.EditText("auto", ".tf", callback=self.SavePreferences, sizeStyle='small', placeholder='(leave these blank ...')
		self.w.rightSearchFor = vanilla.EditText("auto", ".tf", callback=self.SavePreferences, sizeStyle='small', placeholder='... to append)')
		self.w.rightSearchFor.setToolTip("The text to find in the right kerning groups of the selected glyphs. Leave blank to append the replacement.")
		self.w.leftSearchFor.setToolTip("The text to find in the left kerning groups of the selected glyphs. Leave blank to append the replacement.")

		self.w.text_Replace = vanilla.TextBox("auto", "Replace", sizeStyle='small')
		self.w.leftReplaceBy = vanilla.EditText("auto", "", callback=self.SavePreferences, sizeStyle='small', placeholder='(empty)')
		self.w.leftReplaceBy.setToolTip("The text that replaces the search text in the left kerning groups.")
		self.w.rightReplaceBy = vanilla.EditText("auto", "", callback=self.SavePreferences, sizeStyle='small', placeholder='(empty)')
		self.w.rightReplaceBy.setToolTip("The text that replaces the search text in the right kerning groups.")

		self.w.runButton = vanilla.Button("auto", "Replace", callback=self.KerningGroupReplaceMain)
		self.w.runButton.setToolTip("Replaces the text in the kerning group names of the selected glyphs.")
		self.w.setDefaultButton(self.w.runButton)

		self.w.status = vanilla.TextBox("auto", "🤖 Ready. 💬 See tooltips for help.", sizeStyle="small")
		self.w.status.getNSTextField().setTextColor_(NSColor.tertiaryLabelColor())
		self.w.status.setToolTip("Shows the progress and the result of the run.")
		self.w.status.getNSTextField().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.status.getNSTextField().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityDefaultLow, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
		self.w.runButton.getNSButton().setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		# with everything hugging, the window ends up exactly as tall as the content
		for view in self.w.getNSWindow().contentView().subviews():
			view.setContentHuggingPriority_forOrientation_(NSLayoutPriorityWindowSizeStayPut, NSLayoutConstraintOrientationVertical)

		# labels are right-aligned and hug their text, so the fields take the leftover width:
		for label in (self.w.text_Find, self.w.text_Replace):
			nsLabel = label.getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[text_Find]-gap-[leftSearchFor]-gap-[rightSearchFor]-inset-|",
				"H:|-inset-[text_Replace]-gap-[leftReplaceBy]-gap-[rightReplaceBy]-inset-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[descriptionText]-gap-[text_left]-headGap-[leftSearchFor]-row-[leftReplaceBy]-inset-[runButton]-inset-|",
				{"view1": self.w.status, "attribute1": "centerY", "view2": self.w.runButton, "attribute2": "centerY"},
				{"view1": self.w.text_right, "attribute1": "centerY", "view2": self.w.text_left, "attribute2": "centerY"},
				{"view1": self.w.rightSearchFor, "attribute1": "centerY", "view2": self.w.leftSearchFor, "attribute2": "centerY"},
				{"view1": self.w.rightReplaceBy, "attribute1": "centerY", "view2": self.w.leftReplaceBy, "attribute2": "centerY"},
				{"view1": self.w.text_Find, "attribute1": "centerY", "view2": self.w.leftSearchFor, "attribute2": "centerY"},
				{"view1": self.w.text_Replace, "attribute1": "centerY", "view2": self.w.leftReplaceBy, "attribute2": "centerY"},
				# labels share one width, and so do the two columns:
				{"view1": self.w.text_Find, "attribute1": "width", "view2": self.w.text_Replace, "attribute2": "width"},
				{"view1": self.w.rightSearchFor, "attribute1": "width", "view2": self.w.leftSearchFor, "attribute2": "width"},
				{"view1": self.w.rightReplaceBy, "attribute1": "width", "view2": self.w.leftReplaceBy, "attribute2": "width"},
				# column headers sit above their columns:
				{"view1": self.w.text_left, "attribute1": "leading", "view2": self.w.leftSearchFor, "attribute2": "leading"},
				{"view1": self.w.text_left, "attribute1": "width", "view2": self.w.leftSearchFor, "attribute2": "width"},
				{"view1": self.w.text_right, "attribute1": "leading", "view2": self.w.rightSearchFor, "attribute2": "leading"},
				{"view1": self.w.text_right, "attribute1": "width", "view2": self.w.rightSearchFor, "attribute2": "width"},
			],
			metrics={"inset": inset, "gap": 8, "row": 6, "headGap": 4},
		)

		makeWindowResizable(self.w)  # resizable horizontally only

		self.LoadPreferences()

		self.w.open()
		self.w.makeKey()

	def replaceGroupName(self, groupName, searchString, replaceString):
		try:
			if groupName:
				if searchString == "":
					# simply append replaceString if no search string is supplied:
					return groupName + replaceString
				else:
					return groupName.replace(searchString, replaceString)
			else:
				return None
		except Exception as e:
			print(e)

	def renameGroupKeyInKerningDicts(self, thisFont, oldGroupName, newGroupName):
		# Renames the @MMK_ key of a kerning group in all directional kerning dictionaries
		# (LTR, RTL and vertical) of all masters, via setKerningForPair()/removeKerningForPair()
		# so Glyphs keeps its internal bookkeeping (Kerning window, undo, saving) intact.
		# The old group key is looked up with both prefixes (@MMK_L_ and @MMK_R_) at both
		# levels of the pair, because the side mapping differs between LTR and RTL kerning.
		# Without this, renaming a group orphans its pairs in the kerning window, i.e. the
		# kerning is lost.
		if not oldGroupName or not newGroupName or oldGroupName == newGroupName:
			return
		keyMap = {}
		for side in ("L", "R"):
			oldKey = f"@MMK_{side}_{oldGroupName}".replace(f"@MMK_{side}_@MMK_{side}_", f"@MMK_{side}_")
			newKey = f"@MMK_{side}_{newGroupName}".replace(f"@MMK_{side}_@MMK_{side}_", f"@MMK_{side}_")
			keyMap[oldKey] = newKey
		# kerning dict keys are glyph IDs or @MMK_ group keys; the API wants glyph names or group keys:
		nameForID = {glyph.id: glyph.name for glyph in thisFont.glyphs}

		def nameForKey(key):
			return key if key.startswith("@") else nameForID.get(key, key)

		def setPair(masterID, leftKey, rightKey, value, direction):
			try:
				thisFont.setKerningForPair(masterID, leftKey, rightKey, value, direction=direction)
			except TypeError:
				# older Glyphs without directional kerning: no direction parameter
				thisFont.setKerningForPair(masterID, leftKey, rightKey, value)

		def removePair(masterID, leftKey, rightKey, direction):
			try:
				thisFont.removeKerningForPair(masterID, leftKey, rightKey, direction=direction)
			except TypeError:
				# older Glyphs without directional kerning: no direction parameter
				thisFont.removeKerningForPair(masterID, leftKey, rightKey)

		# Glyphs 2 only has font.kerning, Glyphs 3 splits into LTR/RTL/vertical:
		directionalKernings = (
			(getattr(thisFont, "kerningLTR", None) or thisFont.kerning, GSLTR, "LTR"),
			(getattr(thisFont, "kerningRTL", None), GSRTL, "RTL"),
			(getattr(thisFont, "kerningVertical", None), GSVertical, "vertical"),
		)
		totalRenamed = 0
		for master in thisFont.masters:
			for directionalKerning, direction, directionName in directionalKernings:
				if not directionalKerning or master.id not in directionalKerning:
					continue
				masterKerning = directionalKerning[master.id]
				if not masterKerning:
					continue
				renamedCount = 0
				# first level of the pair (left key):
				for oldKey, newKey in keyMap.items():
					if oldKey in masterKerning:
						for secondKey, value in tuple(masterKerning[oldKey].items()):
							setPair(master.id, newKey, nameForKey(secondKey), value, direction)
							removePair(master.id, oldKey, nameForKey(secondKey), direction)
							renamedCount += 1
				# second level of the pair (right key):
				for firstKey in tuple(masterKerning.keys()):
					subDict = masterKerning[firstKey]
					for oldKey, newKey in keyMap.items():
						if oldKey in subDict:
							setPair(master.id, nameForKey(firstKey), newKey, subDict[oldKey], direction)
							removePair(master.id, nameForKey(firstKey), oldKey, direction)
							renamedCount += 1
				if renamedCount:
					totalRenamed += renamedCount
					print(f"  {master.name} ({directionName}): renamed {renamedCount} pair(s) {oldGroupName} → {newGroupName}")
		if not totalRenamed:
			print(f"  ⚠️ no kerning pairs found for group '{oldGroupName}' in any master/direction.")

	def replaceInGroups(self, thisFont, thisGlyph, LsearchFor, LreplaceBy, RsearchFor, RreplaceBy):
		# thisGlyph.beginUndo()  # undo grouping causes crashes
		thisGlyphName = thisGlyph.name

		# Left Group:
		oldLeftGroup = thisGlyph.leftKerningGroup
		if not oldLeftGroup:
			print("%s: no left group set. Left unchanged." % thisGlyphName)
		else:
			newLeftGroup = self.replaceGroupName(oldLeftGroup, LsearchFor, LreplaceBy)
			if oldLeftGroup == newLeftGroup:
				print("%s: left group unchanged (%s)." % (thisGlyphName, newLeftGroup))
			else:
				thisGlyph.leftKerningGroup = newLeftGroup
				self.renameGroupKeyInKerningDicts(thisFont, oldLeftGroup, newLeftGroup)
				print("%s: new left group: '%s'." % (thisGlyphName, newLeftGroup))

		# Right Group:
		oldRightGroup = thisGlyph.rightKerningGroup
		if not oldRightGroup:
			print("%s: no right group set. Right unchanged." % thisGlyphName)
		else:
			newRightGroup = self.replaceGroupName(oldRightGroup, RsearchFor, RreplaceBy)
			if oldRightGroup == newRightGroup:
				print("%s: right group unchanged (%s)." % (thisGlyph.name, newRightGroup))
			else:
				thisGlyph.rightKerningGroup = newRightGroup
				self.renameGroupKeyInKerningDicts(thisFont, oldRightGroup, newRightGroup)
				print("%s: new right group: '%s'." % (thisGlyph.name, newRightGroup))

		# thisGlyph.endUndo()  # undo grouping causes crashes

	def KerningGroupReplaceMain(self, sender):
		Glyphs.clearLog()
		Font = Glyphs.font
		if Font is None:
			Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			self.setStatus("⚠️ No font open.")
			return

		Font.disableUpdateInterface()
		try:
			self.SavePreferences()

			selectedLayers = Font.selectedLayers
			currentLayers = [layer for layer in selectedLayers if layer.parent.name is not None]

			LsearchFor = self.pref("leftSearchFor")
			LreplaceBy = self.pref("leftReplaceBy")
			RsearchFor = self.pref("rightSearchFor")
			RreplaceBy = self.pref("rightReplaceBy")

			self.setStatus(f"🛠️ Processing {len(currentLayers)} glyphs…")
			errorGlyphName = None
			for thisLayer in currentLayers:
				thisGlyph = thisLayer.parent
				self.setStatus(f"🔠 {thisGlyph.name}")
				try:
					self.replaceInGroups(Font, thisGlyph, LsearchFor, LreplaceBy, RsearchFor, RreplaceBy)
				except Exception as e:
					print("Error while processing glyph %s:" % thisGlyph.name)
					print(e)
					errorGlyphName = thisGlyph.name
					self.setStatus(f"❌ Error at {thisGlyph.name}. Details in Macro Window.")

			if errorGlyphName is not None:
				self.setStatus(f"❌ Error at {errorGlyphName}. Details in Macro Window.")
			elif currentLayers:
				self.setStatus(f"✅ Processed {len(currentLayers)} glyphs.")
			else:
				self.setStatus("⚠️ No glyphs selected.")
			self.w.close()

		except Exception as e:
			raise e

		finally:
			Font.enableUpdateInterface()


KerningGroupReplacer()

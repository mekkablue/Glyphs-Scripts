# MenuTitle: Find and Replace in Kerning Groups
__doc__ = """
Finds and replaces text in the kerning group names of the selected glyphs, of all glyphs in the frontmost font, or of all glyphs in all open fonts, separately for left and right groups. Leave the Find string blank to append the Replace string to the group names. Optionally moves the kerning pairs of the renamed groups (LTR and RTL) along to the new group names, so no kerning is lost.
"""

import vanilla
from mekkablue import mekkaObject, makeWindowResizable, fontFileName
from GlyphsApp import Glyphs, Message

if Glyphs.versionNumber < 4.0:
	# Glyphs 3 only had the old names, renamed in Glyphs 4:
	from GlyphsApp import LTR as GSLTR, RTL as GSRTL
else:
	from GlyphsApp import GSLTR, GSRTL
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


scopeChoices = (
	"Selected glyphs",
	"All glyphs in frontmost font",
	"All glyphs in all open fonts",
)


class KerningGroupReplacer(mekkaObject):
	prefDict = {
		"leftSearchFor": "",
		"leftReplaceBy": "",
		"rightSearchFor": "",
		"rightReplaceBy": "",
		"scope": 0,
		"updateKerning": True,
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

		self.w.descriptionText = vanilla.TextBox("auto", "In the glyphs of the scope, replace in group names:", sizeStyle='small', selectable=True)

		self.w.text_left = vanilla.TextBox("auto", "Left Groups", sizeStyle='small')
		self.w.text_right = vanilla.TextBox("auto", "Right Groups", sizeStyle='small')

		self.w.text_Find = vanilla.TextBox("auto", "Find", sizeStyle='small')
		self.w.leftSearchFor = vanilla.EditText("auto", ".tf", callback=self.SavePreferences, sizeStyle='small', placeholder='(leave these blank ...')
		self.w.rightSearchFor = vanilla.EditText("auto", ".tf", callback=self.SavePreferences, sizeStyle='small', placeholder='... to append)')
		self.w.rightSearchFor.setToolTip("The text to find in the right kerning groups of the glyphs in the scope. Leave blank to append the replacement.")
		self.w.leftSearchFor.setToolTip("The text to find in the left kerning groups of the glyphs in the scope. Leave blank to append the replacement.")

		self.w.text_Replace = vanilla.TextBox("auto", "Replace", sizeStyle='small')
		self.w.leftReplaceBy = vanilla.EditText("auto", "", callback=self.SavePreferences, sizeStyle='small', placeholder='(empty)')
		self.w.leftReplaceBy.setToolTip("The text that replaces the search text in the left kerning groups.")
		self.w.rightReplaceBy = vanilla.EditText("auto", "", callback=self.SavePreferences, sizeStyle='small', placeholder='(empty)')
		self.w.rightReplaceBy.setToolTip("The text that replaces the search text in the right kerning groups.")

		tooltipText = "Which glyphs to change the kerning groups of: the glyphs currently selected in the frontmost font, all glyphs of the frontmost font, or all glyphs of all open fonts."
		self.w.textScope = vanilla.TextBox("auto", "Scope", sizeStyle='small', selectable=True)
		self.w.scope = vanilla.PopUpButton("auto", scopeChoices, callback=self.SavePreferences, sizeStyle='small')
		self.w.textScope.setToolTip(tooltipText)
		self.w.scope.setToolTip(tooltipText)

		self.w.updateKerning = vanilla.CheckBox("auto", "Also update in kern pairs", value=True, callback=self.SavePreferences, sizeStyle='small')
		self.w.updateKerning.setToolTip("Moves the kerning of renamed groups to the new group names, so no pairs are orphaned (LTR and RTL). If other glyphs still use the old group, its pairs are copied instead of moved.")

		self.w.runButton = vanilla.Button("auto", "Replace", callback=self.KerningGroupReplaceMain)
		self.w.runButton.setToolTip("Replaces the text in the kerning group names of the glyphs in the scope.")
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
		for label in (self.w.text_Find, self.w.text_Replace, self.w.textScope):
			nsLabel = label.getNSTextField()
			nsLabel.setAlignment_(NSTextAlignmentRight)
			nsLabel.setContentHuggingPriority_forOrientation_(NSLayoutPriorityDefaultHigh, NSLayoutConstraintOrientationHorizontal)
			nsLabel.setContentCompressionResistancePriority_forOrientation_(NSLayoutPriorityRequired, NSLayoutConstraintOrientationHorizontal)

		self.w.addAutoPosSizeRules(
			[
				"H:|-inset-[descriptionText]-inset-|",
				"H:|-inset-[text_Find]-gap-[leftSearchFor]-gap-[rightSearchFor]-inset-|",
				"H:|-inset-[text_Replace]-gap-[leftReplaceBy]-gap-[rightReplaceBy]-inset-|",
				"H:|-inset-[textScope]-gap-[scope]-inset-|",
				"H:[updateKerning]-(>=inset)-|",
				"H:|-inset-[status]-gap-[runButton(>=70)]-inset-|",
				"V:|-gap-[descriptionText]-gap-[text_left]-headGap-[leftSearchFor]-row-[leftReplaceBy]-section-[scope]-row-[updateKerning]-inset-[runButton]-inset-|",
				{"view1": self.w.textScope, "attribute1": "centerY", "view2": self.w.scope, "attribute2": "centerY"},
				{"view1": self.w.updateKerning, "attribute1": "leading", "view2": self.w.scope, "attribute2": "leading"},
				{"view1": self.w.textScope, "attribute1": "width", "view2": self.w.text_Replace, "attribute2": "width"},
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
			metrics={"inset": inset, "gap": 8, "row": 6, "headGap": 4, "section": 12},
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

	def replaceInGroups(self, thisGlyph, LsearchFor, LreplaceBy, RsearchFor, RreplaceBy):
		"""Renames the kerning groups of the glyph and returns the renames as a set of (side, oldName, newName)."""
		# thisGlyph.beginUndo()  # undo grouping causes crashes
		thisGlyphName = thisGlyph.name
		renamedGroups = set()

		# Left Group:
		oldLeftGroup = thisGlyph.leftKerningGroup
		if not oldLeftGroup:
			print("%s: no left group set. Didn't touch it." % thisGlyphName)
		else:
			newLeftGroup = self.replaceGroupName(oldLeftGroup, LsearchFor, LreplaceBy)
			if oldLeftGroup == newLeftGroup:
				print("%s: left group unchanged (%s)." % (thisGlyphName, newLeftGroup))
			else:
				thisGlyph.leftKerningGroup = newLeftGroup
				renamedGroups.add(("left", oldLeftGroup, newLeftGroup))
				print("%s: new left group: '%s'." % (thisGlyphName, newLeftGroup))

		# Right Group:
		oldRightGroup = thisGlyph.rightKerningGroup
		if not oldRightGroup:
			print("%s: no right group set. Didn't touch it." % thisGlyphName)
		else:
			newRightGroup = self.replaceGroupName(oldRightGroup, RsearchFor, RreplaceBy)
			if oldRightGroup == newRightGroup:
				print("%s: right group unchanged (%s)." % (thisGlyph.name, newRightGroup))
			else:
				thisGlyph.rightKerningGroup = newRightGroup
				renamedGroups.add(("right", oldRightGroup, newRightGroup))
				print("%s: new right group: '%s'." % (thisGlyph.name, newRightGroup))

		# thisGlyph.endUndo()  # undo grouping causes crashes
		return renamedGroups

	def updateGroupsInKerning(self, thisFont, renamedGroups):
		"""
		Renames the @MMK_ keys of the renamed groups in the LTR and RTL kerning of all masters.
		Goes through setKerningForPair() and removeKerningForPair(), so Glyphs keeps its bookkeeping
		(Kerning window, undo, saving) intact. Vertical kerning uses top and bottom groups, not left and right.
		If other glyphs still use the old group, its pairs are copied and the old ones stay.
		Returns the number of pairs written under a new key.
		"""
		# groups that are still in use after the renaming, because glyphs outside the scope keep them:
		groupsInUse = set()
		for thisGlyph in thisFont.glyphs:
			if thisGlyph.leftKerningGroup:
				groupsInUse.add(("left", thisGlyph.leftKerningGroup))
			if thisGlyph.rightKerningGroup:
				groupsInUse.add(("right", thisGlyph.rightKerningGroup))

		# The prefix of a kerning key follows the position in the pair, not the side of the glyph.
		# LTR: the left group of a glyph is the second part of a pair (@MMK_R_). RTL pairs are stored
		# in typing order, so there it is the first part (@MMK_L_). Same for the right group.
		prefixes = (
			(thisFont.kerning, GSLTR, "LTR", {"left": "@MMK_R_", "right": "@MMK_L_"}),
			(thisFont.kerningRTL, GSRTL, "RTL", {"left": "@MMK_L_", "right": "@MMK_R_"}),
		)
		nameForID = {thisGlyph.id: thisGlyph.name for thisGlyph in thisFont.glyphs}  # the API wants glyph names, the dicts have IDs
		totalPairs = 0
		for kerning, direction, directionName, prefixForSide in prefixes:
			# old key -> (new key, whether to keep the old pairs)
			keyMap = {}
			for side, oldGroup, newGroup in renamedGroups:
				prefix = prefixForSide[side]
				keyMap[prefix + oldGroup] = (prefix + newGroup, (side, oldGroup) in groupsInUse)
			for master in thisFont.masters:
				if master.id not in kerning:
					continue
				operations = []
				for firstKey, subDict in kerning[master.id].items():
					for secondKey, value in subDict.items():
						newFirstKey, keepFirst = keyMap.get(firstKey, (firstKey, False))
						newSecondKey, keepSecond = keyMap.get(secondKey, (secondKey, False))
						if (newFirstKey, newSecondKey) != (firstKey, secondKey):
							operations.append((firstKey, secondKey, newFirstKey, newSecondKey, value, keepFirst or keepSecond))
				for firstKey, secondKey, newFirstKey, newSecondKey, value, keepOldPair in operations:
					thisFont.setKerningForPair(master.id, nameForID.get(newFirstKey, newFirstKey), nameForID.get(newSecondKey, newSecondKey), value, direction=direction)
					if not keepOldPair:
						thisFont.removeKerningForPair(master.id, nameForID.get(firstKey, firstKey), nameForID.get(secondKey, secondKey), direction=direction)
				if operations:
					totalPairs += len(operations)
					print(f"\t↔️ {master.name} ({directionName}): {len(operations)} kern pair(s) updated")
		if not totalPairs:
			print("\t⚠️ no kern pairs found for the renamed groups.")
		return totalPairs

	def glyphsInScope(self, thisFont):
		if self.prefInt("scope") == 0:
			# selected glyphs, each only once:
			glyphs = []
			glyphNames = set()
			for thisLayer in thisFont.selectedLayers:
				thisGlyph = thisLayer.parent
				if thisGlyph.name is not None and thisGlyph.name not in glyphNames:
					glyphNames.add(thisGlyph.name)
					glyphs.append(thisGlyph)
			return glyphs
		return list(thisFont.glyphs)

	def KerningGroupReplaceMain(self, sender):
		Glyphs.clearLog()
		print("Find and Replace in Kerning Groups\n")
		if Glyphs.font is None:
			Message(title="No Font Open", message="The script requires a font. Open a font and run the script again.", OKButton=None)
			self.setStatus("⚠️ No font open.")
			return

		self.SavePreferences()
		LsearchFor = self.pref("leftSearchFor")
		LreplaceBy = self.pref("leftReplaceBy")
		RsearchFor = self.pref("rightSearchFor")
		RreplaceBy = self.pref("rightReplaceBy")
		updateKerning = self.prefBool("updateKerning")
		fonts = tuple(Glyphs.fonts) if self.prefInt("scope") == 2 else (Glyphs.font, )

		glyphCount = 0
		pairCount = 0
		errorGlyphName = None
		touchedFonts = []
		try:
			for thisFont in fonts:
				glyphs = self.glyphsInScope(thisFont)
				if not glyphs:
					continue
				print(f"📄 {fontFileName(thisFont)}")
				thisFont.disableUpdateInterface()
				touchedFonts.append(thisFont)
				self.setStatus(f"🛠️ Processing {len(glyphs)} glyphs…")
				renamedGroups = set()
				for thisGlyph in glyphs:
					self.setStatus(f"🔠 {thisGlyph.name}")
					try:
						renamedGroups.update(self.replaceInGroups(thisGlyph, LsearchFor, LreplaceBy, RsearchFor, RreplaceBy))
						glyphCount += 1
					except Exception as e:
						print("Error while processing glyph %s:" % thisGlyph.name)
						print(e)
						errorGlyphName = thisGlyph.name
						self.setStatus(f"❌ Error at {thisGlyph.name}. Details in Macro Window.")
				if updateKerning and renamedGroups:
					self.setStatus(f"🛠️ Updating kern pairs in {thisFont.familyName}…")
					pairCount += self.updateGroupsInKerning(thisFont, renamedGroups)
		finally:
			for thisFont in touchedFonts:
				thisFont.enableUpdateInterface()
				if thisFont.currentTab:  # update the Edit view, which draws the changed content live
					thisFont.currentTab.redraw()
					thisFont.currentTab.reflow()

		if errorGlyphName is not None:
			self.setStatus(f"❌ Error at {errorGlyphName}. Details in Macro Window.")
		elif glyphCount:
			summary = f"Processed {glyphCount} glyphs"
			if updateKerning:
				summary += f", updated {pairCount} kern pairs"
			self.setStatus(f"✅ {summary}.")
			Glyphs.showNotification("Find and Replace in Kerning Groups", f"{summary}. Details in Macro Window.")
			self.w.close()
		else:
			self.setStatus("⚠️ No glyphs in scope." if self.prefInt("scope") else "⚠️ No glyphs selected.")


KerningGroupReplacer()

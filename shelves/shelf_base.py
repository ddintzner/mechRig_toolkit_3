"""
Credit to vshotarov
https://bindpose.com/scripting-custom-shelf-in-maya-python/
"""

import os

from maya import cmds


def _null(*args):
    pass


class _shelf():
    """A simple class to build shelves in maya. Since the build method is empty,
    it should be extended by the derived class to build the necessary shelf elements.
    By default it creates an empty shelf called "customShelf"."""

    # Optional: set in a derived class to ALSO get a tear-off menu in Maya's main menu bar.
    # It mirrors every left-click popup menu of the shelf (one tear-off submenu per shelf icon).
    # Popup menus themselves can't be torn off (cmds.popupMenu has no tearOff flag),
    # but a menu-bar menu (cmds.menu) and its submenus can.
    mainMenuTitle = None
    mainMenuName = "mechRigMainMenu"
    # Optional {icon file name without extension: submenu title}, otherwise derived from the icon name.
    menuTitles = {}
    # Optional [(label, command)] placed at the very top of the main menu, above the submenus
    mainMenuTopItems = []

    def __init__(self, name="customShelf", iconPath=""):
        self.name = name

        self.iconPath = iconPath

        self.labelBackground = (0, 0, 0, 0)
        self.labelColour = (.9, .9, .9)

        self._lastIconName = ""
        self._popups = []      # [(popup name, title)] in creation order
        self._menuItems = {}   # parent name -> [(created name, kwargs)]

        self._cleanOldShelf()
        cmds.setParent(self.name)

        recorder = _MenuRecorder(self) if self.mainMenuTitle else None
        try:
            if recorder:
                recorder.start()
            self.build()
        finally:
            if recorder:
                recorder.stop()

        if recorder:
            try:
                self._buildMainMenu()
            except Exception as err:  # never let the extra menu break the shelf
                cmds.warning("Could not build main-menu tear-off: {}".format(err))

    def build(self):
        """This method should be overwritten in derived classes to actually build the shelf
        elements. Otherwise, nothing is added to the shelf."""
        pass

    def addButton(self, label, icon="commandButton.png", ann="", command=_null, doubleCommand=_null, overlayLabelColor=(.9, .9, .9)):
        """Adds a shelf button with the specified label, command, double click command and image."""
        cmds.setParent(self.name)
        self._lastIconName = os.path.splitext(os.path.basename(icon or ""))[0]
        if icon:
            icon = self.iconPath + icon
        cmds.shelfButton(width=37, height=37, ann=ann, image=icon, l=label, command=command, dcc=doubleCommand,
                         imageOverlayLabel=label, olb=self.labelBackground, olc=self.labelColour)

    def addMenuItem(self, parent, label, command=_null, icon=""):
        """Adds a shelf button with the specified label, command, double click command and image."""
        if icon:
            icon = self.iconPath + icon
        return cmds.menuItem(p=parent, l=label, c=command, i="")

    def addMenuItemDivider(self, parent, divider=True, dividerLabel=""):
        """Adds a shelf button with the specified label, command, double click command and image."""
        return cmds.menuItem(p=parent, divider=divider, dividerLabel=dividerLabel)

    def addSubMenu(self, parent, label, icon=None):
        """Adds a sub menu item with the specified label and icon to the specified parent popup menu."""
        if icon:
            icon = self.iconPath + icon
        return cmds.menuItem(p=parent, l=label, i=icon, subMenu=1)

    def _cleanOldShelf(self):
        """Checks if the shelf exists and empties it if it does or creates it if it does not."""
        if cmds.shelfLayout(self.name, ex=1):
            if cmds.shelfLayout(self.name, q=1, ca=1):
                for each in cmds.shelfLayout(self.name, q=1, ca=1):
                    cmds.deleteUI(each)
        else:
            cmds.shelfLayout(self.name, p="ShelfLayout")

    # ------------------------------------------------------------------
    # Tear-off main menu (mirror of the shelf popups)
    # ------------------------------------------------------------------
    def _popupTitle(self, iconName):
        if iconName in self.menuTitles:
            return self.menuTitles[iconName]
        out = ""
        for ch in iconName:  # generalTools -> General Tools
            if ch.isupper() and out:
                out += " "
            out += ch
        return out[:1].upper() + out[1:] if out else "Menu"

    def _replay(self, srcParent, dstParent, createItem):
        """Re-create the items recorded under srcParent inside dstParent."""
        for created, kw in self._menuItems.get(srcParent, []):
            kw = dict(kw)
            kw.pop("parent", None)
            kw["p"] = dstParent
            if kw.get("subMenu") or kw.get("sm"):
                kw["tearOff"] = True          # submenus can be torn off too
                kw.pop("to", None)
                newSub = createItem(**kw)
                self._replay(created, newSub, createItem)
            else:
                createItem(**kw)

    def _buildMainMenu(self):
        if cmds.menu(self.mainMenuName, exists=True):
            cmds.deleteUI(self.mainMenuName)
        mainWin = "MayaWindow"
        menu = cmds.menu(self.mainMenuName, label=self.mainMenuTitle, parent=mainWin,
                         tearOff=True, allowOptionBoxes=True)
        for label, command in self.mainMenuTopItems:
            _REAL_MENU_ITEM(p=menu, l=label, c=command)
        if self.mainMenuTopItems:
            _REAL_MENU_ITEM(p=menu, divider=True)
        for popup, title in self._popups:
            sub = _REAL_MENU_ITEM(p=menu, l=title, subMenu=True, tearOff=True)
            self._replay(popup, sub, _REAL_MENU_ITEM)


_REAL_MENU_ITEM = cmds.menuItem
_REAL_POPUP_MENU = cmds.popupMenu


class _MenuRecorder(object):
    """While the shelf builds, remember every menu created by cmds.popupMenu /
    cmds.menuItem (with the exact kwargs, lambdas included) so they can be replayed."""

    _EDIT_KEYS = ("q", "query", "e", "edit")

    def __init__(self, shelf):
        self.shelf = shelf

    def start(self):
        cmds.popupMenu = self._popupMenu
        cmds.menuItem = self._menuItem

    def stop(self):
        cmds.popupMenu = _REAL_POPUP_MENU
        cmds.menuItem = _REAL_MENU_ITEM

    def _popupMenu(self, *args, **kwargs):
        result = _REAL_POPUP_MENU(*args, **kwargs)
        if not any(k in kwargs for k in self._EDIT_KEYS) and isinstance(result, ("".__class__, u"".__class__)):
            self.shelf._popups.append(
                (result, self.shelf._popupTitle(self.shelf._lastIconName)))
        return result

    def _menuItem(self, *args, **kwargs):
        result = _REAL_MENU_ITEM(*args, **kwargs)
        if not any(k in kwargs for k in self._EDIT_KEYS) and isinstance(result, ("".__class__, u"".__class__)):
            parent = kwargs.get("p", kwargs.get("parent"))
            if parent:
                self.shelf._menuItems.setdefault(parent, []).append((result, kwargs))
        return result

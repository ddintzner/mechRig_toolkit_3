# -*- coding: utf-8 -*-
"""
Orient Pivot  -  Maya shelf tool  (Maya 2022+, PySide2 / PySide6)

Run:  from mechRig_toolkit_3.utils import orient_pivot; orient_pivot.show()

Sets the orientation of the pivot / manipulator of the selected transform(s)
while the geometry (and child objects) stay exactly where they are in world space.
The pivot POSITION is kept where it is.

Maya has no stored "pivot orientation", so - like Modify > Bake Pivot - the tool
changes the transform's rotation and bakes the difference into the vertices
(temporary group + Freeze Transformations). All the work is done by
match_transform.match_one(), so it behaves the same way:
  * meshes with history are fine, one Ctrl+Z undoes everything
  * skinned meshes: weights are saved, mesh unbound, re-pivoted, rebound to the
    same joints with the same settings and the weights restored (joints must be
    in bind pose)
  * a geometry drift check is written to the log

1. ROTATION   Read the current value, type your own X / Y / Z (degrees) and press
              "Apply rotation".
                 World  = the world-space orientation of the pivot
                 Local  = the node's Rotate X/Y/Z channels (relative to its parent)
              Values use the node's own Rotate Order.
2. TWEAK      Adds to the current orientation. Positive or negative: type -15 to
              go the other way. "Local axes" turns the pivot about its own X / Y / Z
              (like the Rotate tool in Object mode); "World axes" turns it about the
              world axes. The X, Y and Z values are applied in one go.
"""
import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtWidgets
    from shiboken2 import wrapInstance

try:
    from mechRig_toolkit_3.utils import match_transform as mt
except ImportError:                       # running standalone
    import match_transform as mt

WINDOW_TITLE = "Orient Pivot"
_WIN = None
_TMP = "orientPivot_tmp"


# ----------------------------------------------------------------------------
# Core
# ----------------------------------------------------------------------------
def read_rotation(obj, space="world"):
    """Current pivot rotation as (x, y, z) degrees, in the node's own rotate order."""
    if space == "local":
        return tuple(cmds.getAttr(obj + ".rotate")[0])
    return tuple(cmds.xform(obj, query=True, worldSpace=True, rotation=True))


def rotate_order_name(obj):
    try:
        names = ("xyz", "yzx", "zxy", "xzy", "yxz", "zyx")
        return names[int(cmds.getAttr(obj + ".rotateOrder"))]
    except Exception:
        return "xyz"


def _make_target(obj, euler=None, space="world", delta=None, axes="local"):
    """Temporary transform that sits at obj's rotate pivot with the wanted orientation.
    Returns the list of temp nodes to delete (the first one is the target)."""
    ro = cmds.getAttr(obj + ".rotateOrder")
    pivot = cmds.xform(obj, query=True, worldSpace=True, rotatePivot=True)
    nodes = []
    tgt = cmds.group(empty=True, world=True, name=_TMP)
    nodes.append(tgt)
    cmds.setAttr(tgt + ".rotateOrder", ro)

    if delta is not None:                                   # tweak: current + delta
        cur = cmds.xform(obj, query=True, worldSpace=True, rotation=True)
        cmds.xform(tgt, worldSpace=True, rotation=cur)
        cmds.xform(tgt, worldSpace=True, translation=pivot)
        kw = {"objectSpace": True} if axes == "local" else {"worldSpace": True}
        cmds.rotate(delta[0], delta[1], delta[2], tgt, relative=True, **kw)
        return nodes

    if space == "local":                                    # relative to the obj's parent
        par = (cmds.listRelatives(obj, parent=True, fullPath=True) or [None])[0]
        if par:
            ref = cmds.group(empty=True, world=True, name=_TMP + "_parent")
            nodes.insert(0, ref)
            cmds.setAttr(ref + ".rotateOrder", cmds.getAttr(par + ".rotateOrder"))
            cmds.xform(ref, worldSpace=True,
                       rotation=cmds.xform(par, query=True, worldSpace=True, rotation=True))
            tgt = cmds.parent(tgt, ref, relative=True)[0]
            nodes[1] = tgt
        cmds.setAttr(tgt + ".rotate", euler[0], euler[1], euler[2], type="double3")
    else:
        cmds.xform(tgt, worldSpace=True, rotation=euler)
    cmds.xform(tgt, worldSpace=True, translation=pivot)
    return nodes


def _apply(obj, nodes, log, rebind):
    if mt._is_locator(obj):
        raise RuntimeError("is a locator - just rotate it, there is no geometry to keep in place")
    tgt = nodes[1] if len(nodes) > 1 else nodes[0]
    mt.match_one(tgt, obj, mt.MODE_KEEP_GEO, True, True, log, rebind=rebind)


def orient_one(obj, euler, space, log, rebind=True):
    nodes = _make_target(obj, euler=euler, space=space)
    try:
        _apply(obj, nodes, log, rebind)
    finally:
        for n in nodes:
            if cmds.objExists(n):
                cmds.delete(n)


def tweak_one(obj, delta, axes, log, rebind=True):
    nodes = _make_target(obj, delta=delta, axes=axes)
    try:
        _apply(obj, nodes, log, rebind)
    finally:
        for n in nodes:
            if cmds.objExists(n):
                cmds.delete(n)


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None


def _spin(minimum=-99999.0, maximum=99999.0):
    sb = QtWidgets.QDoubleSpinBox()
    sb.setRange(minimum, maximum)
    sb.setDecimals(4)
    sb.setSingleStep(1.0)
    sb.setKeyboardTracking(False)
    sb.setMinimumWidth(95)
    sb.setAlignment(QtCore.Qt.AlignRight)
    return sb


class OrientPivotUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mechRigOrientPivot")
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumSize(480, 560)
        self._job = None
        self._build_ui()
        self._job = cmds.scriptJob(event=["SelectionChanged", self._on_selection])
        self.read_current()

    # -- layout ------------------------------------------------------------
    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)

        top = QtWidgets.QHBoxLayout()
        self.lbl_sel = QtWidgets.QLabel("Nothing selected")
        self.lbl_sel.setStyleSheet("font-weight: bold;")
        top.addWidget(self.lbl_sel, 1)
        b = QtWidgets.QPushButton("Show axis")
        b.setToolTip("Display the local rotation axes of the selection (Display > Transform Display > Local Rotation Axes)")
        b.clicked.connect(lambda: self.show_axis(True))
        top.addWidget(b)
        b = QtWidgets.QPushButton("Hide axis")
        b.clicked.connect(lambda: self.show_axis(False))
        top.addWidget(b)
        lay.addLayout(top)

        # --- 1. rotation -----------------------------------------------------
        g = QtWidgets.QGroupBox("1. Pivot rotation")
        gl = QtWidgets.QGridLayout(g)
        gl.addWidget(QtWidgets.QLabel("Space:"), 0, 0)
        self.cmb_space = QtWidgets.QComboBox()
        self.cmb_space.addItems(["World", "Local (Rotate channels)"])
        self.cmb_space.setToolTip("World = world-space orientation of the pivot.\n"
                                  "Local = the node's Rotate X/Y/Z, relative to its parent.")
        self.cmb_space.currentIndexChanged.connect(lambda _i: self.read_current())
        gl.addWidget(self.cmb_space, 0, 1, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Rotate:"), 1, 0)
        self.rot = []
        for i, axis in enumerate("XYZ"):
            sb = _spin()
            sb.setPrefix(axis + "  ")
            sb.lineEdit().returnPressed.connect(self.apply_rotation)
            self.rot.append(sb)
            gl.addWidget(sb, 1, 1 + i)
        row = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton("Read current")
        b.setToolTip("Fill the fields with the selection's current pivot rotation")
        b.clicked.connect(self.read_current)
        row.addWidget(b)
        b = QtWidgets.QPushButton("Zero")
        b.clicked.connect(lambda: [s.setValue(0.0) for s in self.rot])
        row.addWidget(b)
        self.lbl_order = QtWidgets.QLabel("")
        row.addWidget(self.lbl_order, 1)
        gl.addLayout(row, 2, 0, 1, 4)
        b = QtWidgets.QPushButton("Apply rotation")
        b.setMinimumHeight(30)
        b.clicked.connect(self.apply_rotation)
        gl.addWidget(b, 3, 0, 1, 4)
        lay.addWidget(g)

        # --- 2. tweak ----------------------------------------------------------
        g = QtWidgets.QGroupBox("2. Tweak  (adds to the current rotation - negative values turn the other way)")
        gl = QtWidgets.QGridLayout(g)
        gl.addWidget(QtWidgets.QLabel("Turn around:"), 0, 0)
        self.cmb_axes = QtWidgets.QComboBox()
        self.cmb_axes.addItems(["Local axes (pivot's own X / Y / Z)", "World axes"])
        gl.addWidget(self.cmb_axes, 0, 1, 1, 3)
        gl.addWidget(QtWidgets.QLabel("Tweak by:"), 1, 0)
        self.tw = []
        for i, axis in enumerate("XYZ"):
            sb = _spin()
            sb.setPrefix(axis + "  ")
            sb.setSuffix(" °")
            sb.lineEdit().returnPressed.connect(self.apply_tweak)
            self.tw.append(sb)
            gl.addWidget(sb, 1, 1 + i)
        row = QtWidgets.QHBoxLayout()
        self.chk_reset = QtWidgets.QCheckBox("Clear tweak fields after applying")
        self.chk_reset.setChecked(True)
        row.addWidget(self.chk_reset, 1)
        b = QtWidgets.QPushButton("Zero")
        b.clicked.connect(self.zero_tweak)
        row.addWidget(b)
        gl.addLayout(row, 2, 0, 1, 4)
        b = QtWidgets.QPushButton("Apply tweak")
        b.setMinimumHeight(30)
        b.clicked.connect(self.apply_tweak)
        gl.addWidget(b, 3, 0, 1, 4)
        lay.addWidget(g)

        # --- options -----------------------------------------------------------
        g = QtWidgets.QGroupBox("Options")
        gl = QtWidgets.QVBoxLayout(g)
        self.chk_rebind = QtWidgets.QCheckBox("Skinned meshes: unbind > re-orient > rebind (joints in bind pose)")
        self.chk_rebind.setChecked(True)
        gl.addWidget(self.chk_rebind)
        self.chk_auto = QtWidgets.QCheckBox("Read the rotation automatically when the selection changes")
        self.chk_auto.setChecked(True)
        gl.addWidget(self.chk_auto)
        lay.addWidget(g)

        self.log_box = QtWidgets.QPlainTextEdit()
        self.log_box.setReadOnly(True)
        lay.addWidget(self.log_box, 1)

    # -- helpers -----------------------------------------------------------
    def log(self, msg):
        self.log_box.appendPlainText(msg)

    def _space(self):
        return "world" if self.cmb_space.currentIndex() == 0 else "local"

    def _axes(self):
        return "local" if self.cmb_axes.currentIndex() == 0 else "world"

    def _sel(self):
        return [n for n in mt.selection_nodes() if cmds.objExists(n)]

    def _on_selection(self):
        try:
            if self.chk_auto.isChecked():
                self.read_current()
        except RuntimeError:                     # window already deleted
            self._kill_job()

    def _kill_job(self):
        if self._job is not None:
            try:
                if cmds.scriptJob(exists=self._job):
                    cmds.scriptJob(kill=self._job, force=True)
            except Exception:
                pass
            self._job = None

    def closeEvent(self, event):
        self._kill_job()
        super().closeEvent(event)

    # -- actions -----------------------------------------------------------
    def read_current(self, *_):
        sel = self._sel()
        if not sel:
            self.lbl_sel.setText("Nothing selected")
            self.lbl_order.setText("")
            return
        first = sel[0]
        more = "  (+%d more)" % (len(sel) - 1) if len(sel) > 1 else ""
        self.lbl_sel.setText(mt._short(first) + more)
        self.lbl_order.setText("rotate order: %s" % rotate_order_name(first))
        for sb, v in zip(self.rot, read_rotation(first, self._space())):
            sb.setValue(round(v, 4))

    def show_axis(self, state):
        for n in self._sel():
            cmds.toggle(n, localAxis=True, state=state)

    def zero_tweak(self):
        for s in self.tw:
            s.setValue(0.0)

    def _run(self, title, fn):
        sel = self._sel()
        if not sel:
            self.log("Select the object(s) to orient first.")
            return
        done = 0
        cmds.undoInfo(openChunk=True, chunkName=title)
        try:
            for obj in sel:
                try:
                    fn(obj)
                    done += 1
                except Exception as e:
                    self.log("  %s: ERROR %s" % (mt._short(obj), e))
        finally:
            cmds.undoInfo(closeChunk=True)
        self.log("Done: %d of %d object(s)." % (done, len(sel)))
        try:
            cmds.select(sel, replace=True)          # keep the selection for the next tweak
        except Exception:
            pass

    def apply_rotation(self):
        euler = [s.value() for s in self.rot]
        space = self._space()
        self.log("Apply rotation %s (%s)" % (tuple(euler), space))
        self._run("OrientPivot", lambda o: orient_one(o, euler, space, self.log,
                                                      rebind=self.chk_rebind.isChecked()))
        self.read_current()

    def apply_tweak(self):
        delta = [s.value() for s in self.tw]
        if not any(delta):
            self.log("Tweak is 0, 0, 0 - nothing to do.")
            return
        axes = self._axes()
        self.log("Tweak %s degrees around %s axes" % (tuple(delta), axes))
        self._run("OrientPivotTweak", lambda o: tweak_one(o, delta, axes, self.log,
                                                          rebind=self.chk_rebind.isChecked()))
        if self.chk_reset.isChecked():
            self.zero_tweak()
        self.read_current()


def show():
    global _WIN
    main = maya_main_window()
    for old in (main.findChildren(QtWidgets.QDialog, "mechRigOrientPivot") if main else []):
        old.close()
        old.deleteLater()
    _WIN = OrientPivotUI(main)
    _WIN.show()
    return _WIN

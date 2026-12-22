# -*- coding: utf-8 -*-
"""
Match Transform  -  Maya shelf tool  (Maya 2022+, PySide2 / PySide6)

Run:  from mechRig_toolkit_3.utils import match_transform; match_transform.show()

Terminology follows Maya's own docs:
    TARGET  = the thing you match TO (a locator, joint, any transform)
    SOURCE  = the object(s) that get modified to match the target
(cmds.matchTransform(source, target) modifies the source to match the target;
 constraints take the target(s) first and the constrained object last.)

Select the TARGET first, then the SOURCE object(s)  ->  "Match from Selection".
A checkbox flips this to "target is last selected" if you prefer Maya's Match
Transformations order. In the pivot modes a single locator picked in the wrong
place is recognised and used as the target automatically.

Modes
-----
 1. Snap source to target
      The source object moves/rotates to the target (geo and children go with it).

 2. Move source pivot to target (position only)
      The source does not move; its pivot is placed at the target position.
      Pivots cannot be rotated in Maya, so rotation is ignored.

 3. Match source pivot + rotation to target, keep geometry in place
      The source's pivot ends up at the target's position with the target's
      orientation, while the geometry (and child objects) stay exactly where
      they are in world space. Maya has no stored "pivot orientation", so this
      works like Modify > Bake Pivot: a temporary group + Freeze
      Transformations bakes the difference into the vertices. Works on meshes
      with history, single Ctrl+Z.
      SKINNED meshes (one skinCluster): with 'Skinned meshes: unbind > match >
      rebind' ticked the tool saves the weights, unbinds, re-pivots, rebinds to
      the same joints with the same settings and restores the weights by vertex
      index. Joints MUST be in bind pose. Other deformers are skipped.

The log prints target and source pivot / rotation before and after, plus a
check that the geometry did not move.
"""
import math
import os
import shutil
import tempfile

import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance

WINDOW_TITLE = "Match Transform"
MODE_SNAP, MODE_PIVOT, MODE_KEEP_GEO = 0, 1, 2
_WIN = None


# ----------------------------------------------------------------------------
# Pure matrix helpers (16-float, Maya row-major, row 3 = translation)
# ----------------------------------------------------------------------------
def _vlen(v):
    return math.sqrt(sum(x * x for x in v))


def _vnorm(v):
    l = _vlen(v)
    return [x / l for x in v] if l > 1e-12 else list(v)


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def build_matrix(tgt, obj, do_pos, do_rot):
    """World matrix for the object being modified: the target's rotation / position,
    the object's own scale (and handedness) kept."""
    d = [list(obj[0:3]), list(obj[4:7]), list(obj[8:11])]
    if do_rot:
        s = [list(tgt[0:3]), list(tgt[4:7]), list(tgt[8:11])]
        rows = [[c * _vlen(d[i]) for c in _vnorm(s[i])] for i in range(3)]
        if _dot(_cross(d[0], d[1]), d[2]) < 0:      # destination is mirrored
            rows[0] = [-c for c in rows[0]]
    else:
        rows = d
    t = list(tgt[12:15]) if do_pos else list(obj[12:15])
    return rows[0] + [0.0] + rows[1] + [0.0] + rows[2] + [0.0] + t + [1.0]


def _max_diff(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


# ----------------------------------------------------------------------------
# Scene helpers
# ----------------------------------------------------------------------------
def _short(node):
    return node.split("|")[-1]


def selection_nodes():
    sel = cmds.ls(orderedSelection=True, long=True) or cmds.ls(selection=True, long=True) or []
    out = []
    for s in sel:
        n = s.split(".")[0]
        if cmds.objectType(n, isAType="shape"):
            n = (cmds.listRelatives(n, parent=True, fullPath=True) or [n])[0]
        if n not in out:
            out.append(n)
    return out


def _is_locator(node):
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    return bool(shapes) and all(cmds.objectType(sh) == "locator" for sh in shapes)


def world_matrix(node):
    return list(cmds.xform(node, query=True, worldSpace=True, matrix=True))


def _fmt(v):
    return "(%s)" % ", ".join("%.3f" % x for x in v)


def _sample_world(obj):
    """World position of a few vertices of every mesh under obj (to prove geo did not move)."""
    out = []
    for s in cmds.listRelatives(obj, shapes=True, fullPath=True, noIntermediate=True, type="mesh") or []:
        n = cmds.polyEvaluate(s, vertex=True)
        for i in sorted({0, n // 3, (2 * n) // 3, n - 1}):
            out.append(cmds.xform("%s.vtx[%d]" % (s, i), query=True, worldSpace=True, translation=True))
    return out


def _analyze(obj):
    """-> dict(error=str|None, skin=skinCluster name|None, shape=visible mesh|None, orphans=[...])."""
    shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
    for sh in shapes:
        if cmds.objectType(sh) != "mesh":
            return {"error": "has a %s shape (only polygon meshes are supported in this mode)"
                             % cmds.objectType(sh), "skin": None, "shape": None, "orphans": []}
    visible = [sh for sh in shapes if not cmds.getAttr(sh + ".intermediateObject")]
    inter = [sh for sh in shapes if cmds.getAttr(sh + ".intermediateObject")]
    # leftover "...ShapeOrig" with no connections at all = junk from an earlier bind; harmless
    orphans = [sh for sh in inter
               if not cmds.listConnections(sh + ".outMesh", source=False, destination=True)
               and not cmds.listConnections(sh + ".inMesh", source=True, destination=False)]
    inter = [sh for sh in inter if sh not in orphans]
    skins, others = [], []
    for sh in visible:
        for n in cmds.listHistory(sh, pruneDagObjects=True) or []:
            t = cmds.objectType(n)
            if t == "tweak" or not cmds.objectType(n, isAType="geometryFilter"):
                continue
            (skins if t == "skinCluster" else others).append(n)
    if others:
        return {"error": "is deformed by %s - remove that deformer first" % ", ".join(others),
                "skin": None, "shape": None, "orphans": []}
    if inter and not skins:
        return {"error": "has intermediate shapes but no skinCluster - unknown deformation, skipped",
                "skin": None, "shape": None, "orphans": []}
    if len(skins) > 1 or (skins and len(visible) != 1):
        return {"error": "has more than one skinCluster / mesh - not supported", "skin": None, "shape": None, "orphans": []}
    return {"error": None, "skin": skins[0] if skins else None,
            "shape": visible[0] if visible else None, "orphans": orphans}


def _unbind_skin(obj, sc, log):
    """Save everything needed to rebuild the skin, then unbind."""
    st = {
        "name": sc,
        "infl": cmds.ls(cmds.skinCluster(sc, q=True, influence=True) or [], long=True),
        "max": cmds.getAttr(sc + ".maxInfluences"),
        "maintain": bool(cmds.getAttr(sc + ".maintainMaxInfluences")),
        "method": cmds.getAttr(sc + ".skinningMethod"),
        "norm": cmds.getAttr(sc + ".normalizeWeights"),
        "dir": tempfile.mkdtemp(prefix="matchxf_"),
        "file": "%s_weights.xml" % sc,
    }
    kw = dict(path=st["dir"].replace("\\", "/"), export=True, deformer=sc, method="index")
    try:
        cmds.deformerWeights(st["file"], weightPrecision=8, **kw)
    except TypeError:                       # older Maya: no precision flag (3 decimals)
        cmds.deformerWeights(st["file"], **kw)
    cmds.skinCluster(sc, edit=True, unbind=True)
    log("  skin %s saved (%d influences) and unbound" % (sc, len(st["infl"])))
    return st


def _rebind_skin(obj, st, log):
    new = cmds.skinCluster(st["infl"], obj, toSelectedBones=True, bindMethod=0,
                           skinMethod=st["method"], normalizeWeights=st["norm"],
                           maximumInfluences=st["max"], obeyMaxInfluences=st["maintain"],
                           name=st["name"])[0]
    path = os.path.join(st["dir"], st["file"])
    if new != st["name"]:                   # name got a suffix -> point the weight map at it
        with open(path, "r", encoding="utf-8", newline="") as f:
            txt = f.read()
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(txt.replace('deformer="%s"' % st["name"], 'deformer="%s"' % new))
    cmds.deformerWeights(st["file"], path=st["dir"].replace("\\", "/"), im=True,
                         deformer=new, method="index")
    if st["norm"]:
        cmds.skinCluster(new, edit=True, forceNormalizeWeights=True)
    shutil.rmtree(st["dir"], ignore_errors=True)
    log("  skin rebuilt as %s and weights restored" % new)


# ----------------------------------------------------------------------------
# Core
# ----------------------------------------------------------------------------
def match_one(tgt, obj, mode, do_pos, do_rot, log, rebind=True):
    if tgt == obj:
        raise RuntimeError("target and source are the same object")
    if mode != MODE_SNAP and _is_locator(obj):
        raise RuntimeError("is a locator - it can't be re-pivoted. Select the TARGET (the locator) "
                           "first, or use the explicit Target field")
    if not (do_pos or do_rot):
        raise RuntimeError("enable Position and/or Rotation")
    sm, dm = world_matrix(tgt), world_matrix(obj)
    name = _short(obj)

    if mode == MODE_PIVOT:
        if not do_pos:
            raise RuntimeError("'Move pivot only' needs Position enabled")
        cmds.xform(obj, worldSpace=True, pivots=sm[12:15])
        log("  %s: pivot moved to target %s %s" % (name, _short(tgt), _fmt(sm[12:15])))
        return

    target = build_matrix(sm, dm, do_pos, do_rot)

    if mode == MODE_SNAP:
        cmds.xform(obj, worldSpace=True, matrix=target)
        log("  %s: snapped to target %s" % (name, _short(tgt)))
        return

    # --- keep geometry in place: temp group at the target + freeze
    info = _analyze(obj)
    if info["error"]:
        raise RuntimeError(info["error"])
    skin = info["skin"]
    if info["orphans"]:
        log("  note: ignoring leftover unconnected shape(s): %s" % ", ".join(_short(o) for o in info["orphans"]))
    if skin and not rebind:
        raise RuntimeError("is skinned (%s) - tick 'Skinned meshes: unbind > match > rebind' "
                           "(joints in bind pose) or unbind it yourself first" % skin)
    before = _sample_world(obj)
    log("  %s before: pivot %s rot %s" % (name, _fmt(cmds.xform(obj, q=True, ws=True, rotatePivot=True)),
                                           _fmt(cmds.xform(obj, q=True, ws=True, ro=True))))
    log("  %s (target): pivot %s rot %s" % (_short(tgt), _fmt(sm[12:15]),
                                          _fmt(cmds.xform(tgt, q=True, ws=True, ro=True))))
    old_parent = (cmds.listRelatives(obj, parent=True, fullPath=True) or [None])[0]

    skin_state = _unbind_skin(obj, skin, log) if skin else None
    grp = cmds.group(empty=True, world=True, name=name + "_pivotTmp")
    try:
        cmds.xform(grp, worldSpace=True, matrix=target)
        obj = cmds.ls(cmds.parent(obj, grp, absolute=True), long=True)[0]     # keeps world pose
        cmds.makeIdentity(obj, apply=True, translate=True, rotate=True, scale=False)
        # transform is now identity under the group, so zeroing the pivot cannot shift anything
        cmds.xform(obj, objectSpace=True, pivots=(0, 0, 0))
        if old_parent:
            obj = cmds.ls(cmds.parent(obj, old_parent, absolute=True), long=True)[0]
        else:
            obj = cmds.ls(cmds.parent(obj, world=True, absolute=True), long=True)[0]
    finally:
        if cmds.objExists(grp):
            cmds.delete(grp)
        if skin_state:                      # always put the skin back, even if the freeze failed
            _rebind_skin(obj, skin_state, log)

    after = _sample_world(obj)
    drift = max([max(abs(a - b) for a, b in zip(p, q)) for p, q in zip(before, after)] or [0.0])
    got = world_matrix(obj)
    pivot = cmds.xform(obj, q=True, ws=True, rotatePivot=True)
    log("  %s after:  pivot %s rot %s" % (name, _fmt(pivot),
                                          _fmt(cmds.xform(obj, q=True, ws=True, ro=True))))
    if _max_diff(pivot, target[12:15]) > 1e-3:
        log("  WARNING pivot is at %s but the target is %s (leftover pivot-translate on the node?)"
            % (_fmt(pivot), _fmt(target[12:15])))
    if drift > 1e-3:
        log("  WARNING geometry moved by up to %.4f - press Ctrl+Z. %s" % (drift,
            "For skinned meshes this usually means the joints were not in bind pose."
            if skin else "Check for constraints / locked channels / animation."))
    else:
        log("  geometry check OK (max drift %.5f)" % drift)
    if _max_diff(got, target) > 1e-3:
        log("  note: final matrix differs from the target by %.4f (locked or constrained channels?)"
            % _max_diff(got, target))


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None


class MatchTransformUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mechRigMatchTransform")
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumSize(540, 620)
        self.target = None
        self.objs = []
        self._build_ui()

    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)

        g = QtWidgets.QGroupBox("Mode")
        gl = QtWidgets.QVBoxLayout(g)
        self.mode_btns = []
        for text, tip in (
                ("Snap source to target", "The source object (with its geometry and children) moves to the target."),
                ("Move source pivot to target (position only)", "Object stays put; its pivot goes to the target position."),
                ("Match source pivot + rotation to target, keep geometry in place",
                 "Pivot / manipulator takes the target's position + rotation; geo and children stay where they are.")):
            rb = QtWidgets.QRadioButton(text)
            rb.setToolTip(tip)
            gl.addWidget(rb)
            self.mode_btns.append(rb)
        self.mode_btns[MODE_KEEP_GEO].setChecked(True)
        row = QtWidgets.QHBoxLayout()
        self.chk_pos = QtWidgets.QCheckBox("Position")
        self.chk_pos.setChecked(True)
        self.chk_rot = QtWidgets.QCheckBox("Rotation")
        self.chk_rot.setChecked(True)
        row.addWidget(QtWidgets.QLabel("Copy:"))
        row.addWidget(self.chk_pos)
        row.addWidget(self.chk_rot)
        row.addStretch(1)
        gl.addLayout(row)
        self.chk_rebind = QtWidgets.QCheckBox("Skinned meshes: unbind > match > rebind (same joints + weights)")
        self.chk_rebind.setChecked(True)
        self.chk_rebind.setToolTip("Only used by 'keep geometry in place'. Joints must be in bind pose.\n"
                                   "Saves the weights, unbinds, re-pivots, rebinds and restores weights by index.")
        gl.addWidget(self.chk_rebind)
        for rb in self.mode_btns:
            rb.toggled.connect(self._mode_changed)
        lay.addWidget(g)

        g = QtWidgets.QGroupBox("Quick: select the TARGET first (e.g. the locator), then the SOURCE object(s)")
        gl = QtWidgets.QVBoxLayout(g)
        b = QtWidgets.QPushButton("Match from Selection  (first = Target, the rest = Source)")
        b.setMinimumHeight(34)
        b.setStyleSheet("font-weight: bold;")
        b.clicked.connect(self.match_from_selection)
        gl.addWidget(b)
        self.chk_last = QtWidgets.QCheckBox("Target is the LAST selected (Maya's Match Transformations order)")
        gl.addWidget(self.chk_last)
        lay.addWidget(g)

        g = QtWidgets.QGroupBox("Or set them explicitly")
        gl = QtWidgets.QGridLayout(g)
        self.tgt_edit = QtWidgets.QLineEdit()
        self.tgt_edit.setReadOnly(True)
        self.tgt_edit.setPlaceholderText("target (e.g. a locator)")
        b = QtWidgets.QPushButton("Pick target from selection")
        b.clicked.connect(self.pick_target)
        gl.addWidget(QtWidgets.QLabel("Target:"), 0, 0)
        gl.addWidget(self.tgt_edit, 0, 1)
        gl.addWidget(b, 0, 2)
        self.obj_list = QtWidgets.QListWidget()
        self.obj_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.obj_list.setMaximumHeight(100)
        gl.addWidget(QtWidgets.QLabel("Source object(s):"), 1, 0, QtCore.Qt.AlignTop)
        gl.addWidget(self.obj_list, 1, 1)
        bl = QtWidgets.QVBoxLayout()
        for text, fn in (("Add selected", self.add_objs), ("Remove", self.remove_objs),
                         ("Clear", self.clear_objs)):
            bb = QtWidgets.QPushButton(text)
            bb.clicked.connect(fn)
            bl.addWidget(bb)
        bl.addStretch(1)
        gl.addLayout(bl, 1, 2)
        gl.setColumnStretch(1, 1)
        b = QtWidgets.QPushButton("Match Source object(s) to Target")
        b.clicked.connect(self.match_explicit)
        gl.addWidget(b, 2, 0, 1, 3)
        lay.addWidget(g)

        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        lay.addWidget(self.log_view, 1)

    def log(self, msg):
        self.log_view.appendPlainText(msg)
        QtWidgets.QApplication.processEvents()

    def _mode(self):
        for i, rb in enumerate(self.mode_btns):
            if rb.isChecked():
                return i
        return MODE_KEEP_GEO

    def _mode_changed(self, _checked=False):
        pivot = self._mode() == MODE_PIVOT
        if pivot:
            self.chk_pos.setChecked(True)
            self.chk_rot.setChecked(False)
        self.chk_pos.setEnabled(not pivot)
        self.chk_rot.setEnabled(not pivot)

    # ---- explicit lists
    def pick_target(self):
        nodes = selection_nodes()
        if not nodes:
            self.log("Select the target first.")
            return
        self.target = nodes[0]
        self.tgt_edit.setText(_short(self.target))

    def _refresh_objs(self):
        self.obj_list.clear()
        for d in self.objs:
            self.obj_list.addItem(_short(d))

    def add_objs(self):
        for n in selection_nodes():
            if n not in self.objs:
                self.objs.append(n)
        self._refresh_objs()

    def remove_objs(self):
        rows = {self.obj_list.row(i) for i in self.obj_list.selectedItems()}
        self.objs = [d for i, d in enumerate(self.objs) if i not in rows]
        self._refresh_objs()

    def clear_objs(self):
        self.objs = []
        self._refresh_objs()

    # ---- run
    def match_from_selection(self):
        nodes = selection_nodes()
        if len(nodes) < 2:
            self.log("Select the target first, then one or more source objects "
                     "(or tick 'Target is the LAST selected').")
            return
        if self.chk_last.isChecked():
            tgt, objs = nodes[-1], nodes[:-1]
            where = "last selected"
        else:
            tgt, objs = nodes[0], nodes[1:]
            where = "first selected"
        # pivot modes can't write to a locator, so a single locator picked elsewhere is the target
        locs = [n for n in nodes if _is_locator(n)]
        if self._mode() != MODE_SNAP and len(locs) == 1 and locs[0] != tgt:
            tgt = locs[0]
            objs = [n for n in nodes if n != tgt]
            self.log("Selection order looked reversed - using locator %s as the target." % _short(tgt))
        else:
            self.log("Target (%s): %s" % (where, _short(tgt)))
        self._run(tgt, objs)

    def match_explicit(self):
        if not self.target or not self.objs:
            self.log("Pick a target and add at least one source object.")
            return
        self._run(self.target, list(self.objs))

    def _run(self, tgt, objs):
        mode = self._mode()
        done = 0
        cmds.undoInfo(openChunk=True, chunkName="MatchTransform")
        try:
            for d in objs:
                try:
                    match_one(tgt, d, mode, self.chk_pos.isChecked(), self.chk_rot.isChecked(), self.log,
                              rebind=self.chk_rebind.isChecked())
                    done += 1
                except Exception as e:
                    self.log("  %s: ERROR %s" % (_short(d), e))
        finally:
            cmds.undoInfo(closeChunk=True)
        self.log("Done: %d of %d source object(s)." % (done, len(objs)))


def show():
    global _WIN
    try:
        cmds.selectPref(trackSelectionOrder=True)
    except Exception:
        pass
    main = maya_main_window()
    for old in (main.findChildren(QtWidgets.QDialog, "mechRigMatchTransform") if main else []):
        old.close()
        old.deleteLater()
    _WIN = MatchTransformUI(main)
    _WIN.show()
    return _WIN

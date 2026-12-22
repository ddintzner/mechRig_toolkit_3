# -*- coding: utf-8 -*-
"""
Match Vertex Points  -  Maya shelf tool  (Maya 2022+, PySide2 / PySide6)

Copies the LOCAL (object-space) vertex positions of a source mesh onto one or
more target meshes, vertex index for vertex index. Use it when you re-shape
rt_finger_1_geo and want rt_finger_2_geo / rt_finger_3_geo to follow.

Run:  from mechRig_toolkit_3.utils import match_vertex_points; match_vertex_points.show()

Quick use
---------
  Select the SOURCE first, then the TARGET(s)  ->  "Match from Selection".
  (The tool turns on Maya's "track selection order" when it opens, so the
   first thing you select is the source. If you selected in the wrong order,
   use the explicit Source / Targets fields instead.)

Skinned geo
-----------
If a target is deformed (skinCluster etc.) writing to the visible shape would
just be overwritten by the deformer. By default the tool writes to the target's
pre-deformer ("...ShapeOrig") shape, so the skin keeps working.
It reads the source's visible shape by default, so keep the source joints in
bind pose when you match (or choose "Pre-deformer shape" for the source).

Undo
----
Points are written through the API, so Ctrl+Z does not undo them. Use the
"Undo last match" button (multi-level, kept until the window is closed).

Requirements: source and target must have identical topology (same vertex count
AND same face/vertex order, which a duplicate always has).
"""
import maya.cmds as cmds
import maya.OpenMayaUI as omui
import maya.api.OpenMaya as om

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance

WINDOW_TITLE = "Match Vertex Points"
_WIN = None
_UNDO = []   # [(shape long name, MPointArray before), ...] grouped per run


# ----------------------------------------------------------------------------
# Core
# ----------------------------------------------------------------------------
def _short(node):
    return node.split("|")[-1]


def selection_nodes():
    """Selected objects in selection order, components collapsed to their owner."""
    sel = cmds.ls(orderedSelection=True, long=True) or cmds.ls(selection=True, long=True) or []
    out = []
    for s in sel:
        n = s.split(".")[0]
        if n not in out:
            out.append(n)
    return out


def mesh_shapes(node):
    """-> (visible mesh shape or None, [intermediate mesh shapes]) for a transform or shape."""
    found = cmds.ls(node, long=True) or []
    if len(found) != 1:
        return None, []
    node = found[0]
    if cmds.objectType(node, isAType="shape"):
        node = (cmds.listRelatives(node, parent=True, fullPath=True) or [node])[0]
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True, type="mesh") or []
    visible = [s for s in shapes if not cmds.getAttr(s + ".intermediateObject")]
    inter = [s for s in shapes if cmds.getAttr(s + ".intermediateObject")]
    return (visible[0] if len(visible) == 1 else None), inter


def predeformer_shape(visible, inter):
    """The intermediate ('Orig') shape that feeds the deformers on `visible`, else None."""
    if not inter:
        return None
    hist = set(cmds.ls(cmds.listHistory(visible) or [], long=True))
    for s in inter:
        if s in hist:
            return s
    for s in inter:
        if cmds.listConnections(s + ".outMesh", source=False, destination=True):
            return s
    return None


def _mfn(shape):
    sel = om.MSelectionList()
    sel.add(shape)
    return om.MFnMesh(sel.getDagPath(0))


def _set_points(shape, pts):
    try:
        fn = _mfn(shape)
        fn.setPoints(pts, om.MSpace.kObject)
        fn.updateSurface()
    except Exception:
        # slow, but works on anything xform works on
        for i, p in enumerate(pts):
            cmds.xform("%s.vtx[%d]" % (shape, i), objectSpace=True, translation=(p.x, p.y, p.z))


def _topology(fn):
    counts, connects = fn.getVertices()
    return fn.numVertices, tuple(counts), tuple(connects)


def match_points(source, target, source_pre_deformer=False, target_pre_deformer=True,
                 check_topology=True):
    """
    Copy object-space points of `source` onto `target` (transform or shape names).
    Returns a dict: target_shape, written_to, verts, max_move, residual.
    Raises RuntimeError with a readable message when it can't proceed.
    """
    sv, sinter = mesh_shapes(source)
    if not sv:
        raise RuntimeError("'%s' is not a single polygon mesh" % _short(source))
    tv, tinter = mesh_shapes(target)
    if not tv:
        raise RuntimeError("'%s' is not a single polygon mesh" % _short(target))
    if sv == tv:
        raise RuntimeError("source and target are the same mesh")

    src_shape = (predeformer_shape(sv, sinter) or sv) if source_pre_deformer else sv
    tgt_shape = (predeformer_shape(tv, tinter) or tv) if target_pre_deformer else tv

    sfn, tfn = _mfn(src_shape), _mfn(tgt_shape)
    if sfn.numVertices != tfn.numVertices:
        raise RuntimeError("vertex count differs: %s has %d, %s has %d"
                           % (_short(src_shape), sfn.numVertices, _short(tgt_shape), tfn.numVertices))
    if check_topology and _topology(sfn) != _topology(tfn):
        raise RuntimeError("same vertex count but different face / vertex order - "
                           "index matching would scramble the mesh")

    new_pts = om.MPointArray(sfn.getPoints(om.MSpace.kObject))
    old_pts = om.MPointArray(tfn.getPoints(om.MSpace.kObject))
    max_move = max((new_pts[i] - old_pts[i]).length() for i in range(len(new_pts))) if len(new_pts) else 0.0

    _UNDO.append((tgt_shape, old_pts))
    _set_points(tgt_shape, new_pts)

    # compare what you actually see (valid when both rigs are in bind pose)
    vis_s = _mfn(sv).getPoints(om.MSpace.kObject)
    vis_t = _mfn(tv).getPoints(om.MSpace.kObject)
    residual = max((vis_s[i] - vis_t[i]).length() for i in range(len(vis_s))) if len(vis_s) else 0.0
    return {"target_shape": tv, "written_to": tgt_shape, "verts": len(new_pts),
            "max_move": max_move, "residual": residual}


def undo_last_match(log=None):
    """Restore the most recent run (everything pushed since the last marker)."""
    log = log or (lambda m: None)
    restored = 0
    while _UNDO:
        item = _UNDO.pop()
        if item is None:       # run marker
            break
        shape, pts = item
        if cmds.objExists(shape):
            _set_points(shape, pts)
            log("restored %s" % _short(shape))
            restored += 1
    return restored


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None


class MatchPointsUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mechRigMatchVertexPoints")
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumSize(520, 560)
        self.source = None
        self.targets = []
        self._build_ui()

    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)

        # quick mode
        g = QtWidgets.QGroupBox("Quick: select source first, then target(s)")
        gl = QtWidgets.QVBoxLayout(g)
        b = QtWidgets.QPushButton("Match from Selection  (first selected  ->  the rest)")
        b.setMinimumHeight(34)
        b.setStyleSheet("font-weight: bold;")
        b.clicked.connect(self.match_from_selection)
        gl.addWidget(b)
        lay.addWidget(g)

        # explicit
        g = QtWidgets.QGroupBox("Or set them explicitly")
        gl = QtWidgets.QGridLayout(g)
        self.src_edit = QtWidgets.QLineEdit()
        self.src_edit.setReadOnly(True)
        self.src_edit.setPlaceholderText("source mesh")
        b = QtWidgets.QPushButton("Pick source from selection")
        b.clicked.connect(self.pick_source)
        gl.addWidget(QtWidgets.QLabel("Source:"), 0, 0)
        gl.addWidget(self.src_edit, 0, 1)
        gl.addWidget(b, 0, 2)
        self.tgt_list = QtWidgets.QListWidget()
        self.tgt_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.tgt_list.setMaximumHeight(110)
        gl.addWidget(QtWidgets.QLabel("Targets:"), 1, 0, QtCore.Qt.AlignTop)
        gl.addWidget(self.tgt_list, 1, 1)
        bl = QtWidgets.QVBoxLayout()
        for text, fn in (("Add selected", self.add_targets), ("Remove", self.remove_targets),
                         ("Clear", self.clear_targets)):
            bb = QtWidgets.QPushButton(text)
            bb.clicked.connect(fn)
            bl.addWidget(bb)
        bl.addStretch(1)
        gl.addLayout(bl, 1, 2)
        gl.setColumnStretch(1, 1)
        b = QtWidgets.QPushButton("Match Source -> Targets")
        b.clicked.connect(self.match_explicit)
        gl.addWidget(b, 2, 0, 1, 3)
        lay.addWidget(g)

        # options
        g = QtWidgets.QGroupBox("Options")
        gl = QtWidgets.QGridLayout(g)
        self.src_combo = QtWidgets.QComboBox()
        self.src_combo.addItems(["Visible shape (what you see)", "Pre-deformer shape (ShapeOrig)"])
        self.src_combo.setToolTip("Visible: includes your edits; keep source joints in bind pose if skinned.\n"
                                  "Pre-deformer: the geo as it was before the skinCluster (no tweaks).")
        self.tgt_combo = QtWidgets.QComboBox()
        self.tgt_combo.addItems(["Auto: pre-deformer shape if deformed", "Visible shape only"])
        self.tgt_combo.setToolTip("Auto keeps skinning working: writes below the skinCluster.\n"
                                  "Visible only: points get overwritten by the deformer if the mesh is skinned.")
        self.chk_topo = QtWidgets.QCheckBox("Verify identical topology (face / vertex order)")
        self.chk_topo.setChecked(True)
        gl.addWidget(QtWidgets.QLabel("Read source from:"), 0, 0)
        gl.addWidget(self.src_combo, 0, 1)
        gl.addWidget(QtWidgets.QLabel("Write target to:"), 1, 0)
        gl.addWidget(self.tgt_combo, 1, 1)
        gl.addWidget(self.chk_topo, 2, 0, 1, 2)
        gl.setColumnStretch(1, 1)
        lay.addWidget(g)

        row = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton("Undo last match")
        b.clicked.connect(self.undo)
        row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        lay.addWidget(self.log_view, 1)

    # ---- helpers
    def log(self, msg):
        self.log_view.appendPlainText(msg)
        QtWidgets.QApplication.processEvents()

    def _refresh_targets(self):
        self.tgt_list.clear()
        for t in self.targets:
            self.tgt_list.addItem(_short(t))

    # ---- explicit lists
    def pick_source(self):
        nodes = selection_nodes()
        if not nodes:
            self.log("Select a mesh first.")
            return
        self.source = nodes[0]
        self.src_edit.setText(_short(self.source))

    def add_targets(self):
        for n in selection_nodes():
            if n not in self.targets:
                self.targets.append(n)
        self._refresh_targets()

    def remove_targets(self):
        rows = {self.tgt_list.row(i) for i in self.tgt_list.selectedItems()}
        self.targets = [t for i, t in enumerate(self.targets) if i not in rows]
        self._refresh_targets()

    def clear_targets(self):
        self.targets = []
        self._refresh_targets()

    # ---- run
    def match_from_selection(self):
        nodes = selection_nodes()
        if len(nodes) < 2:
            self.log("Select the source first, then one or more targets.")
            return
        self.log("Source (first selected): %s" % _short(nodes[0]))
        self._run(nodes[0], nodes[1:])

    def match_explicit(self):
        if not self.source or not self.targets:
            self.log("Pick a source and add at least one target.")
            return
        self._run(self.source, list(self.targets))

    def _run(self, source, targets):
        _UNDO.append(None)   # run marker
        done = 0
        for t in targets:
            try:
                r = match_points(source, t,
                                 source_pre_deformer=self.src_combo.currentIndex() == 1,
                                 target_pre_deformer=self.tgt_combo.currentIndex() == 0,
                                 check_topology=self.chk_topo.isChecked())
            except Exception as e:
                self.log("  %s: ERROR %s" % (_short(t), e))
                continue
            done += 1
            where = "" if r["written_to"] == r["target_shape"] else " (wrote to %s)" % _short(r["written_to"])
            self.log("  %s: %d verts matched%s, largest move %.4f" % (
                _short(t), r["verts"], where, r["max_move"]))
            if r["residual"] > 1e-4:
                self.log("    note: visible target still differs from source by up to %.4f - "
                         "expected if either rig is posed or has its own vertex tweaks." % r["residual"])
        if _UNDO and _UNDO[-1] is None:   # nothing was written in this run
            _UNDO.pop()
        self.log("Done: %d of %d target(s)." % (done, len(targets)))

    def undo(self):
        n = undo_last_match(self.log)
        self.log("Undo: restored %d mesh(es)." % n if n else "Nothing to undo.")


def show():
    global _WIN
    try:
        cmds.selectPref(trackSelectionOrder=True)
    except Exception:
        pass
    main = maya_main_window()
    for old in (main.findChildren(QtWidgets.QDialog, "mechRigMatchVertexPoints") if main else []):
        old.close()
        old.deleteLater()
    _WIN = MatchPointsUI(main)
    _WIN.show()
    return _WIN

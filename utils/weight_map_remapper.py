# -*- coding: utf-8 -*-
"""
Weight Map Remapper  -  Maya shelf tool  (Maya 2022+, PySide2 / PySide6)

Re-use an exported skin weight map (cmds.deformerWeights XML) on a duplicated
set of joints + geo by substituting the names stored inside the XML.

Typical use
-----------
1. Duplicate rt_finger_1 -> rt_finger_2 (joints + geo, same topology).
2. Run this tool, Add weight map...  (rt_finger_1.xml, rt_finger_1_extension.xml ...)
3. Add one or more Search/Replace renames (rt_finger_1 -> rt_finger_2), Apply to table
   (or type replacements by hand in the table). Edit the new weight map
   name per file in section 1 if you want something other than the default.
4. Rows go green when the replacement exists in the scene.
5. "Write weight map + Import to Scene":
      - writes the new weight maps (rt_finger_2.xml etc.)
      - finds (or creates) the skinCluster on the target geo
      - adds any missing influences
      - imports the weights by vertex index

Run:  from mechRig_toolkit_3.utils import weight_map_remapper
      weight_map_remapper.show()          (wired into the MechRig_utils shelf)

Notes
-----
* method 'index' needs identical vertex order/count (true for a duplicate).
  Use 'nearest' / 'barycentric' only for geo that differs in topology.
* When the tool has to CREATE a skinCluster, the joints should be in their
  bind pose at that moment.
"""
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance

WINDOW_TITLE = "Weight Map Remapper"
IMPORT_METHODS = ["index", "nearest", "barycentric", "bilinear", "over"]
_WIN = None


# ----------------------------------------------------------------------------
# Core: XML parsing / rewriting (no UI)
# ----------------------------------------------------------------------------
def parse_weight_file(path):
    """Read the names we care about from a deformerWeights XML."""
    root = ET.parse(path).getroot()
    shapes = [{"name": s.get("name"), "size": int(s.get("size", "0"))}
              for s in root.findall("shape")]
    weights = [{"deformer": w.get("deformer"), "source": w.get("source"),
                "shape": w.get("shape"), "size": int(w.get("size", "0"))}
               for w in root.findall("weights")]
    return {"path": path, "shapes": shapes, "weights": weights}


def first_weight_sample(path, shape_name, joint_name):
    """(vertexIndex, value) of the first stored point for a joint, or None."""
    root = ET.parse(path).getroot()
    for w in root.findall("weights"):
        if w.get("shape") == shape_name and w.get("source") == joint_name:
            p = w.find("point")
            if p is not None:
                return int(p.get("index")), float(p.get("value"))
    return None


def _set_attr(tag, attr, value):
    pat = r'(\b%s=")([^"]*)(")' % attr
    val = escape(value, {'"': "&quot;"})
    return re.sub(pat, lambda m: m.group(1) + val + m.group(3), tag, count=1)


def rewrite_xml(src, dst, shape_map, joint_map, deformer_for_shape, new_file_name=None):
    """
    Text-level substitution so everything else in the file (point data, world
    matrix, formatting) is left byte-for-byte alone.
      shape_map:          old shape name  -> new shape name
      joint_map:          old joint name  -> new joint name
      deformer_for_shape: NEW shape name  -> skinCluster name to write
    """
    with open(src, "r", encoding="utf-8", newline="") as f:
        text = f.read()

    def tag_sub(m):
        kind, tag = m.group(1), m.group(0)
        if kind == "shape":
            old = re.search(r'\bname="([^"]*)"', tag).group(1)
            return _set_attr(tag, "name", shape_map.get(old, old))
        if kind == "weights":
            old_shape = re.search(r'\bshape="([^"]*)"', tag).group(1)
            new_shape = shape_map.get(old_shape, old_shape)
            old_joint = re.search(r'\bsource="([^"]*)"', tag).group(1)
            tag = _set_attr(tag, "source", joint_map.get(old_joint, old_joint))
            tag = _set_attr(tag, "shape", new_shape)
            sc = deformer_for_shape.get(new_shape)
            if sc:
                tag = _set_attr(tag, "deformer", sc)
            return tag
        if kind == "headerInfo" and new_file_name:
            return _set_attr(tag, "fileName", new_file_name)
        return tag

    text = re.sub(r"<(shape|weights|headerInfo)\b[^>]*>", tag_sub, text)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.write(text)


# ----------------------------------------------------------------------------
# Core: scene helpers
# ----------------------------------------------------------------------------
def _short(node):
    return node.split("|")[-1]


def check_shape(name):
    """-> (long shape path or None, status message). Accepts shape or transform."""
    if not name:
        return None, "Empty"
    nodes = cmds.ls(name, long=True) or []
    if not nodes:
        return None, "Not found in scene"
    if len(nodes) > 1:
        return None, "Ambiguous (%d matches)" % len(nodes)
    node = nodes[0]
    if cmds.objectType(node, isAType="geometryShape"):
        return node, "OK"
    if cmds.objectType(node, isAType="transform"):
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
        if len(shapes) == 1:
            return shapes[0], "OK (transform -> %s)" % _short(shapes[0])
        return None, "Transform has %d shapes" % len(shapes)
    return None, "Not a geometry node"


def check_joint(name):
    if not name:
        return None, "Empty"
    nodes = cmds.ls(name, long=True) or []
    if not nodes:
        return None, "Not found in scene"
    if len(nodes) > 1:
        return None, "Ambiguous (%d matches)" % len(nodes)
    if cmds.objectType(nodes[0]) != "joint":
        return None, "Not a joint"
    return nodes[0], "OK"


def skin_cluster_of(shape):
    hist = cmds.listHistory(shape, pruneDagObjects=True) or []
    scs = cmds.ls(hist, type="skinCluster") or []
    return scs[0] if scs else None


def process(files, shape_map, joint_map, out_dir, out_name_fn, do_import, method,
            create_sc, add_infl, normalize, log):
    """Write remapped weight maps and optionally import them. Returns number of files done."""
    done = 0
    for f in files:
        src = f["path"]
        log("== %s" % os.path.basename(src))
        ok = True

        # ---- resolve geo
        shape_nodes, new_shape = {}, {}
        for s in f["shapes"]:
            old = s["name"]
            typed = shape_map.get(old, old)
            node, msg = check_shape(typed)
            if node:
                shape_nodes[old] = node
                new_shape[old] = _short(node)
            else:
                new_shape[old] = typed
                if do_import:
                    log("  ERROR geo '%s' -> '%s': %s" % (old, typed, msg))
                    ok = False

        # ---- resolve joints
        used = {w["source"] for w in f["weights"] if w["size"] > 0}
        joint_nodes, new_joint = {}, {}
        for src_j in {w["source"] for w in f["weights"]}:
            typed = joint_map.get(src_j, src_j)
            node, msg = check_joint(typed)
            joint_nodes[src_j] = node
            new_joint[src_j] = _short(node) if node else typed
            if not node and do_import:
                if src_j in used:
                    log("  ERROR joint '%s' -> '%s': %s" % (src_j, typed, msg))
                    ok = False
                else:
                    log("  warn: unused joint '%s' -> '%s' %s (no weights, ignored)"
                        % (src_j, typed, msg.lower()))
        if not ok:
            log("  skipped.")
            continue

        # ---- skinClusters
        deformer_for_shape, targets = {}, []
        for s in f["shapes"]:
            old = s["name"]
            node = shape_nodes.get(old)
            if not node:
                continue
            sc = skin_cluster_of(node)
            sources = [w["source"] for w in f["weights"] if w["shape"] == old]
            infl = [joint_nodes[j] for j in sources if joint_nodes.get(j)]
            if do_import:
                if cmds.nodeType(node) == "mesh" and method == "index":
                    n_vtx = cmds.polyEvaluate(node, vertex=True)
                    if n_vtx != s["size"]:
                        log("  ERROR '%s' has %d verts, map has %d (method=index)"
                            % (_short(node), n_vtx, s["size"]))
                        ok = False
                        continue
                if not sc:
                    if not create_sc:
                        log("  ERROR '%s' has no skinCluster (enable 'Create skinCluster')"
                            % _short(node))
                        ok = False
                        continue
                    xform = cmds.listRelatives(node, parent=True, fullPath=True)[0]
                    sc = cmds.skinCluster(infl, xform, toSelectedBones=True, bindMethod=0,
                                          skinMethod=0, normalizeWeights=1,
                                          obeyMaxInfluences=False,
                                          name=_short(xform) + "_skinCluster")[0]
                    log("  created %s on %s (%d influences)" % (sc, _short(xform), len(infl)))
                else:
                    cur = set(cmds.ls(cmds.skinCluster(sc, q=True, influence=True) or [], long=True))
                    for j in infl:
                        if j in cur:
                            continue
                        if add_infl:
                            cmds.skinCluster(sc, e=True, addInfluence=j, weight=0, lockWeights=False)
                            log("  added influence %s to %s" % (_short(j), sc))
                        elif _short(j) in {new_joint[x] for x in used}:
                            log("  ERROR %s is not an influence of %s (enable 'Add missing influences')"
                                % (_short(j), sc))
                            ok = False
            if sc:
                deformer_for_shape[new_shape[old]] = sc
                targets.append((old, node, sc))
        if not ok:
            log("  skipped.")
            continue

        # ---- write xml
        folder = out_dir or os.path.dirname(src)
        dst = os.path.join(folder, out_name_fn(src))
        if os.path.normcase(os.path.abspath(dst)) == os.path.normcase(os.path.abspath(src)):
            dst = os.path.splitext(dst)[0] + "_remapped.xml"
        if not os.path.isdir(os.path.dirname(dst)):
            os.makedirs(os.path.dirname(dst))
        rewrite_xml(src, dst, {o: new_shape[o] for o in new_shape},
                    new_joint, deformer_for_shape, dst.replace("\\", "/"))
        log("  wrote %s" % dst)

        # ---- import
        if do_import:
            for old, node, sc in targets:
                cmds.deformerWeights(os.path.basename(dst), path=os.path.dirname(dst).replace("\\", "/"),
                                     im=True, deformer=sc, method=method)
                log("  imported -> %s (%s, method=%s)" % (_short(node), sc, method))
                if cmds.nodeType(node) == "mesh":
                    _verify(src, old, node, joint_nodes, sc, log)
                if normalize:
                    cmds.skinCluster(sc, e=True, forceNormalizeWeights=True)
        done += 1
    return done


def _verify(src, old_shape, node, joint_nodes, sc, log):
    """Spot check: first stored weight in the file vs. what is on the skinCluster."""
    try:
        for w in parse_weight_file(src)["weights"]:
            if w["shape"] != old_shape or w["size"] == 0 or not joint_nodes.get(w["source"]):
                continue
            sample = first_weight_sample(src, old_shape, w["source"])
            if not sample:
                continue
            idx, expected = sample
            xform = cmds.listRelatives(node, parent=True, fullPath=True)[0]
            got = cmds.skinPercent(sc, "%s.vtx[%d]" % (xform, idx), q=True,
                                   transform=joint_nodes[w["source"]])
            if abs(got - expected) > 0.02:
                log("  WARNING spot check failed: %s.vtx[%d] = %.3f, expected %.3f"
                    % (_short(xform), idx, got, expected))
            else:
                log("  spot check OK (vtx[%d] %s = %.3f)" % (idx, _short(joint_nodes[w["source"]]), got))
            return
    except Exception as e:  # never let a check break the import
        log("  (spot check skipped: %s)" % e)


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None


class WeightRemapperUI(QtWidgets.QDialog):
    COL_TYPE, COL_SRC, COL_DST, COL_STATUS = range(4)
    OK_BG = QtGui.QColor(60, 110, 60)
    BAD_BG = QtGui.QColor(135, 55, 55)
    WARN_BG = QtGui.QColor(135, 105, 40)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mechRigWeightMapRemapper")
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumSize(780, 760)
        self.files = []
        self.edits = {}       # (kind, original) -> replacement typed by user
        self.out_names = {}   # weight map path -> new file name typed by user
        self.joint_used = {}  # joint name -> has weights in any loaded weight map
        self._last_dir = ""
        self._build_ui()

    # ---- layout
    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)

        # 1. weight maps + new names
        g = QtWidgets.QGroupBox("1. Weight maps")
        gl = QtWidgets.QHBoxLayout(g)
        self.file_table = QtWidgets.QTableWidget(0, 1)
        self.file_table.setHorizontalHeaderLabels(["Source weight map"])
        self.file_table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.file_table.verticalHeader().setVisible(False)
        self.file_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.file_table.setTextElideMode(QtCore.Qt.ElideLeft)
        self.file_table.setMinimumHeight(80)
        self.file_table.setMaximumHeight(110)
        gl.addWidget(self.file_table)
        bl = QtWidgets.QVBoxLayout()
        for text, fn in (("Add weight map...", self.add_files), ("Remove", self.remove_files),
                         ("Clear", self.clear_files)):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(fn)
            bl.addWidget(b)
        bl.addStretch(1)
        gl.addLayout(bl)
        lay.addWidget(g)

        # 2. renames
        g = QtWidgets.QGroupBox("2. Substitute names (applied top to bottom)")
        gl = QtWidgets.QHBoxLayout(g)
        self.pairs_table = QtWidgets.QTableWidget(0, 2)
        self.pairs_table.setHorizontalHeaderLabels(["Search", "Replace"])
        hh = self.pairs_table.horizontalHeader()
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.pairs_table.verticalHeader().setVisible(False)
        self.pairs_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.pairs_table.setMinimumHeight(90)
        self.pairs_table.setMaximumHeight(130)
        gl.addWidget(self.pairs_table)
        bl = QtWidgets.QVBoxLayout()
        for text, fn in (("+ Add rename", self.add_pair), ("- Remove rename", self.remove_pair),
                         ("Apply to table", self.apply_pairs_to_table), ("Reset table", self.reset_table)):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(lambda _=False, f=fn: f())
            bl.addWidget(b)
        bl.addStretch(1)
        gl.addLayout(bl)
        lay.addWidget(g)
        self.add_pair("", "")

        # names table
        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Type", "In weight map", "Replace with (editable)", "Scene status"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(self.COL_TYPE, QtWidgets.QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(self.COL_SRC, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(self.COL_DST, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(self.COL_STATUS, QtWidgets.QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._on_item_changed)
        lay.addWidget(self.table, 1)

        # 3. options
        g = QtWidgets.QGroupBox("3. Options")
        gl = QtWidgets.QGridLayout(g)
        self.method_combo = QtWidgets.QComboBox()
        self.method_combo.addItems(IMPORT_METHODS)
        self.method_combo.setToolTip("index = same vertex order (duplicates). "
                                     "nearest/barycentric/bilinear/over = different topology.")
        gl.addWidget(QtWidgets.QLabel("Import method:"), 0, 0)
        gl.addWidget(self.method_combo, 0, 1)
        self.chk_create = QtWidgets.QCheckBox("Create skinCluster if target geo has none")
        self.chk_create.setChecked(True)
        self.chk_add = QtWidgets.QCheckBox("Add missing influences to existing skinCluster")
        self.chk_add.setChecked(True)
        self.chk_norm = QtWidgets.QCheckBox("Normalize weights after import")
        self.chk_norm.setChecked(True)
        gl.addWidget(self.chk_create, 1, 0, 1, 3)
        gl.addWidget(self.chk_add, 2, 0, 1, 3)
        gl.addWidget(self.chk_norm, 3, 0, 1, 3)
        self.out_table = QtWidgets.QTableWidget(0, 2)
        self.out_table.setHorizontalHeaderLabels(["New weight map from", "New weight map name (editable)"])
        hh = self.out_table.horizontalHeader()
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.out_table.verticalHeader().setVisible(False)
        self.out_table.setMinimumHeight(80)
        self.out_table.setMaximumHeight(110)
        self.out_table.itemChanged.connect(self._on_file_item_changed)
        gl.addWidget(self.out_table, 4, 0, 1, 3)
        self.out_edit = QtWidgets.QLineEdit()
        self.out_edit.setPlaceholderText("(blank = same folder as each source weight map)")
        b_out = QtWidgets.QPushButton("Browse...")
        b_out.clicked.connect(self.browse_out)
        gl.addWidget(QtWidgets.QLabel("Output folder:"), 5, 0)
        gl.addWidget(self.out_edit, 5, 1)
        gl.addWidget(b_out, 5, 2)
        gl.setColumnStretch(1, 1)
        lay.addWidget(g)

        row = QtWidgets.QHBoxLayout()
        b_refresh = QtWidgets.QPushButton("Refresh status")
        b_refresh.clicked.connect(self.refresh_status)
        b_write = QtWidgets.QPushButton("Write new weight map only")
        b_write.clicked.connect(lambda: self.run(False))
        b_imp = QtWidgets.QPushButton("Write weight map + Import to Scene")
        b_imp.setStyleSheet("font-weight: bold;")
        b_imp.clicked.connect(lambda: self.run(True))
        row.addWidget(b_refresh)
        row.addStretch(1)
        row.addWidget(b_write)
        row.addWidget(b_imp)
        lay.addLayout(row)

        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(150)
        lay.addWidget(self.log_view)

    # ---- helpers
    def log(self, msg):
        self.log_view.appendPlainText(msg)
        QtWidgets.QApplication.processEvents()

    def _rows(self):
        for r in range(self.table.rowCount()):
            yield (r, self.table.item(r, self.COL_TYPE).text(),
                   self.table.item(r, self.COL_SRC).text(),
                   self.table.item(r, self.COL_DST).text().strip())

    # ---- rename pairs
    def add_pair(self, search="", replace=""):
        r = self.pairs_table.rowCount()
        self.pairs_table.insertRow(r)
        self.pairs_table.setItem(r, 0, QtWidgets.QTableWidgetItem(search))
        self.pairs_table.setItem(r, 1, QtWidgets.QTableWidgetItem(replace))
        if not search and r == 0:
            self.pairs_table.item(r, 0).setToolTip("e.g. rt_finger_1  ->  rt_finger_2")

    def remove_pair(self):
        rows = sorted({i.row() for i in self.pairs_table.selectedItems()}, reverse=True)
        if not rows and self.pairs_table.rowCount():
            rows = [self.pairs_table.rowCount() - 1]
        for r in rows:
            self.pairs_table.removeRow(r)

    def _pairs(self):
        out = []
        for r in range(self.pairs_table.rowCount()):
            s = self.pairs_table.item(r, 0).text()
            rep = self.pairs_table.item(r, 1).text()
            if s:
                out.append((s, rep))
        return out

    def _apply_pairs(self, name, pairs=None):
        for s, rep in (self._pairs() if pairs is None else pairs):
            name = name.replace(s, rep)
        return name

    def _guess_search(self):
        """Prefill the first Search cell with the prefix shared by every name."""
        if self._pairs() or not self.pairs_table.rowCount():
            return
        names = [s["name"] for f in self.files for s in f["shapes"]]
        names += [w["source"] for f in self.files for w in f["weights"]]
        if not names:
            return
        prefix = os.path.commonprefix(names)
        prefix = prefix[:prefix.rfind("_")] if "_" in prefix else prefix
        if prefix:
            self.pairs_table.item(0, 0).setText(prefix)

    # ---- weight map files
    def add_files(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Select weight maps", self._last_dir, "Weight map (*.xml)")
        for p in paths:
            if any(f["path"] == p for f in self.files):
                continue
            try:
                self.files.append(parse_weight_file(p))
            except Exception as e:
                self.log("Could not read %s: %s" % (p, e))
                continue
            self._last_dir = os.path.dirname(p)
        self._guess_search()
        self._refresh_file_table()
        self.rebuild_table()

    def remove_files(self):
        rows = {i.row() for i in self.file_table.selectedItems()}
        gone = {self.file_table.item(r, 0).data(QtCore.Qt.UserRole) for r in rows}
        self.files = [f for f in self.files if f["path"] not in gone]
        for p in gone:
            self.out_names.pop(p, None)
        self._refresh_file_table()
        self.rebuild_table()

    def clear_files(self):
        self.files = []
        self.out_names.clear()
        self._refresh_file_table()
        self.rebuild_table()

    def browse_out(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Output folder", self._last_dir)
        if d:
            self.out_edit.setText(d)

    def _default_out_name(self, path):
        base = os.path.basename(path)
        new = self._apply_pairs(base)
        return new if new != base else os.path.splitext(base)[0] + "_remapped.xml"

    def _out_name(self, path):
        name = (self.out_names.get(path) or self._default_out_name(path)).strip()
        return name if name.lower().endswith(".xml") else name + ".xml"

    def _refresh_file_table(self):
        self.file_table.blockSignals(True)
        self.out_table.blockSignals(True)
        self.file_table.setRowCount(len(self.files))
        self.out_table.setRowCount(len(self.files))
        for r, f in enumerate(self.files):
            for tbl, text in ((self.file_table, f["path"]), (self.out_table, os.path.basename(f["path"]))):
                src = QtWidgets.QTableWidgetItem(text)
                src.setFlags(src.flags() & ~QtCore.Qt.ItemIsEditable)
                src.setToolTip(f["path"])
                src.setData(QtCore.Qt.UserRole, f["path"])
                tbl.setItem(r, 0, src)
            self.out_table.setItem(r, 1, QtWidgets.QTableWidgetItem(
                self.out_names.get(f["path"]) or self._default_out_name(f["path"])))
        self.file_table.blockSignals(False)
        self.out_table.blockSignals(False)

    def _on_file_item_changed(self, item):
        if item.column() == 1:
            path = self.out_table.item(item.row(), 0).data(QtCore.Qt.UserRole)
            text = item.text().strip()
            if text:
                self.out_names[path] = text
            else:
                self.out_names.pop(path, None)

    # ---- name table
    def rebuild_table(self):
        shapes, joints = [], {}
        for f in self.files:
            for s in f["shapes"]:
                if s["name"] not in shapes:
                    shapes.append(s["name"])
            for w in f["weights"]:
                joints[w["source"]] = joints.get(w["source"], False) or w["size"] > 0
        self.joint_used = joints
        rows = [("Geo", n) for n in shapes] + [("Joint", n) for n in sorted(joints)]
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for r, (kind, name) in enumerate(rows):
            for c, text in ((self.COL_TYPE, kind), (self.COL_SRC, name),
                            (self.COL_DST, self.edits.get((kind, name), name)),
                            (self.COL_STATUS, "")):
                item = QtWidgets.QTableWidgetItem(text)
                if c != self.COL_DST:
                    item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                self.table.setItem(r, c, item)
        self.table.blockSignals(False)
        self.refresh_status()

    def reset_table(self):
        self.edits.clear()
        self.out_names.clear()
        self._refresh_file_table()
        self.rebuild_table()

    def apply_pairs_to_table(self):
        pairs = self._pairs()
        if not pairs:
            self.log("Enter at least one Search / Replace pair.")
            return
        self.table.blockSignals(True)
        hits = 0
        for r, kind, src, _dst in self._rows():
            new = self._apply_pairs(src, pairs)
            hits += new != src
            self.table.item(r, self.COL_DST).setText(new)
            self.edits[(kind, src)] = new
        self.table.blockSignals(False)
        self.log("Applied %d rename(s): %s  ->  %d of %d names changed." % (
            len(pairs), ", ".join("%s>%s" % p for p in pairs), hits, self.table.rowCount()))
        self._refresh_file_table()
        self.refresh_status()

    def _on_item_changed(self, item):
        if item.column() == self.COL_DST:
            r = item.row()
            self.edits[(self.table.item(r, self.COL_TYPE).text(),
                        self.table.item(r, self.COL_SRC).text())] = item.text().strip()
            self.refresh_status()

    def refresh_status(self):
        self.table.blockSignals(True)
        for r, kind, src, dst in self._rows():
            node, msg = check_shape(dst) if kind == "Geo" else check_joint(dst)
            color = self.OK_BG if node else self.BAD_BG
            if node and dst == src:
                msg, color = "OK (same as source!)", self.WARN_BG
            elif not node and kind == "Joint" and not self.joint_used.get(src, True):
                msg, color = msg + " (no weights, ignored)", self.WARN_BG
            it = self.table.item(r, self.COL_STATUS)
            it.setText(msg)
            it.setBackground(QtGui.QBrush(color))
            it.setForeground(QtGui.QBrush(QtGui.QColor(235, 235, 235)))
        self.table.blockSignals(False)

    # ---- run
    def run(self, do_import):
        if not self.files:
            self.log("Add at least one weight map first.")
            return
        out_dir = self.out_edit.text().strip()
        seen = {}
        for f in self.files:
            key = os.path.normcase(os.path.abspath(os.path.join(
                out_dir or os.path.dirname(f["path"]), self._out_name(f["path"]))))
            if key in seen:
                self.log("ERROR: '%s' and '%s' would both be written to %s - give them different names."
                         % (os.path.basename(seen[key]), os.path.basename(f["path"]), key))
                return
            seen[key] = f["path"]
        shape_map = {s: d for _r, k, s, d in self._rows() if k == "Geo"}
        joint_map = {s: d for _r, k, s, d in self._rows() if k == "Joint"}
        out_by_path = {f["path"]: self._out_name(f["path"]) for f in self.files}
        cmds.undoInfo(openChunk=True, chunkName="WeightMapRemap")
        try:
            n = process(self.files, shape_map, joint_map, out_dir,
                        lambda p: out_by_path[p], do_import, self.method_combo.currentText(),
                        self.chk_create.isChecked(), self.chk_add.isChecked(),
                        self.chk_norm.isChecked(), self.log)
            self.log("Done: %d of %d weight map(s)." % (n, len(self.files)))
        except Exception as e:
            self.log("FAILED: %s" % e)
            raise
        finally:
            cmds.undoInfo(closeChunk=True)
            self.refresh_status()


def show():
    global _WIN
    main = maya_main_window()
    for old in (main.findChildren(QtWidgets.QDialog, "mechRigWeightMapRemapper") if main else []):
        old.close()
        old.deleteLater()
    _WIN = WeightRemapperUI(main)
    _WIN.show()
    return _WIN

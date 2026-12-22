# -*- coding: utf-8 -*-
"""
SoftIK - selection wrapper for Tim's ikmaya.add_softIK(ik_handle, ik_ctl, base_name)

Run:  from mechRig_toolkit_3.utils import softik; softik.run()

Select the TWO-BONE IK handle and the IK control it is constrained to (either order - they are told
apart by node type), then run. A small window asks for a BASE NAME, which is only used to name the new
utility nodes (<base>_softIk_distance, <base>_soft_remapValue, ...). It starts as the control's name
without its _ctl suffix.

Checks before anything is built (so a bad selection can't leave a half-made setup):
  * exactly one IK handle + one other object
  * the IK handle drives exactly 2 joints (a two-bone chain) and the end joint exists
  * the control does not already have a 'softIk' attribute

Adds to the control: soft_value, dist_value and softIk attributes (softIk 0-20 is the one to animate).
One undo step.

"""
import re

import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtWidgets
    from shiboken2 import wrapInstance

try:
    from mechRig_toolkit_3.utils import ikmaya
except ImportError:                      # standalone
    import ikmaya

SOFT_ATTR = "softIk"
WINDOW_TITLE = "SoftIK"
_WIN = None


# ----------------------------------------------------------------------------
# Logic (no UI)
# ----------------------------------------------------------------------------
def _short(n):
    return n.split("|")[-1]


def read_selection():
    """-> (ik_handle, ik_ctl, error). Order of selection does not matter."""
    sel = [s.split(".")[0] for s in (cmds.ls(selection=True, long=True) or [])]
    handles = [s for s in sel if cmds.objectType(s) == "ikHandle"]
    others = [s for s in sel if s not in handles]
    if len(handles) != 1 or len(others) != 1:
        return None, None, ("Select the IK handle and the IK control (2 objects).  "
                            "Found %d IK handle(s) and %d other object(s)." % (len(handles), len(others)))
    return handles[0], others[0], None


def default_base_name(ik_ctl):
    """Control name without a trailing _ctl / _ik_ctl / _ctrl style suffix."""
    name = _short(ik_ctl)
    stripped = re.sub(r"(_?ik)?_?(ctl|ctrl|control|Ctl|Ctrl)$", "", name)
    return stripped or name


def chain_problem(ik_handle):
    """None if the handle drives a two-bone chain with an end joint, else a message."""
    joints = cmds.ikHandle(ik_handle, query=True, jointList=True) or []
    if len(joints) != 2:
        return ("%s drives %d joint(s). SoftIK needs a two-bone IK chain (2 joints + the end joint)."
                % (_short(ik_handle), len(joints)))
    if not cmds.listRelatives(joints[1], children=True, type="joint"):
        return "The end joint below %s was not found." % _short(joints[1])
    return None


def has_softik(ik_ctl):
    return bool(cmds.attributeQuery(SOFT_ATTR, node=ik_ctl, exists=True))


def problems(ik_handle, ik_ctl, base_name):
    out = []
    if has_softik(ik_ctl):
        out.append("%s already has a '%s' attribute - SoftIK is already added." % (_short(ik_ctl), SOFT_ATTR))
    msg = chain_problem(ik_handle)
    if msg:
        out.append(msg)
    if not base_name:
        out.append("Enter a base name.")
    return out


def add_softik(ik_handle, ik_ctl, base_name):
    """Validate, then run ikmaya.add_softIK as one undo step."""
    bad = problems(ik_handle, ik_ctl, base_name)
    if bad:
        raise RuntimeError("; ".join(bad))
    cmds.undoInfo(openChunk=True, chunkName="SoftIK")
    try:
        return ikmaya.add_softIK(ik_handle, ik_ctl, base_name)
    finally:
        cmds.undoInfo(closeChunk=True)


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None


class SoftIKUI(QtWidgets.QDialog):
    def __init__(self, ik_handle, ik_ctl, parent=None):
        super().__init__(parent)
        self.setObjectName("mechRigSoftIK")
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)
        self.setMinimumWidth(440)
        self.handle, self.ctl = ik_handle, ik_ctl

        lay = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        form.addRow("IK handle:", QtWidgets.QLabel(_short(ik_handle)))
        form.addRow("IK control:", QtWidgets.QLabel(_short(ik_ctl)))
        self.edit_base = QtWidgets.QLineEdit(default_base_name(ik_ctl))
        self.edit_base.setToolTip("Used to name the new utility nodes, e.g. <base>_softIk_distance")
        self.edit_base.textChanged.connect(lambda _t: self._refresh())
        form.addRow("Base name:", self.edit_base)
        lay.addLayout(form)

        self.status = QtWidgets.QPlainTextEdit()
        self.status.setReadOnly(True)
        lay.addWidget(self.status, 1)

        row = QtWidgets.QHBoxLayout()
        self.btn_add = QtWidgets.QPushButton("Add SoftIK")
        self.btn_add.setMinimumHeight(30)
        self.btn_add.clicked.connect(self.apply)
        row.addWidget(self.btn_add, 1)
        b = QtWidgets.QPushButton("Close")
        b.clicked.connect(self.close)
        row.addWidget(b)
        lay.addLayout(row)
        self._refresh()

    def _refresh(self):
        bad = problems(self.handle, self.ctl, self.edit_base.text().strip())
        self.status.setPlainText("\n".join(bad) if bad else
                                 "Ready: two-bone chain found, no existing '%s' on %s."
                                 % (SOFT_ATTR, _short(self.ctl)))
        self.btn_add.setEnabled(not bad)

    def apply(self):
        base = self.edit_base.text().strip()
        try:
            add_softik(self.handle, self.ctl, base)
        except Exception as e:
            self.status.appendPlainText("ERROR: %s" % e)
            return
        self._refresh()
        self.status.appendPlainText("Done: SoftIK added to %s (base name '%s'). "
                                    "Animate the '%s' attribute." % (_short(self.ctl), base, SOFT_ATTR))


def run():
    global _WIN
    handle, ctl, err = read_selection()
    if err:
        cmds.warning("SoftIK: " + err)
        return None
    main = maya_main_window()
    for old in (main.findChildren(QtWidgets.QDialog, "mechRigSoftIK") if main else []):
        old.close()
        old.deleteLater()
    _WIN = SoftIKUI(handle, ctl, main)
    _WIN.show()
    return _WIN

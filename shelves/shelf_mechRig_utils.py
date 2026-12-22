"""
    Creates mechRig_utils Maya shelf

    To use, run these Python commands in Maya:

        from mechRig_toolkit_3.shelves import shelf_mechRig_utils
        import imp

        imp.reload(shelf_mechRig_utils)
        shelf_mechRig_utils.load(name="MechRig_utils")

"""
SHELF_NAME = 'MechRig_utils'
VERSION_MAJOR = 0
VERSION_MINOR = 1
VERSION_PATCH = 0

version_info = (VERSION_MAJOR, VERSION_MINOR, VERSION_PATCH)
version = '{}.{}.{}'.format(*version_info)
__version__ = version

__all__ = ['version', 'version_info', '__version__']

import logging
import importlib as imp

LOG = logging.getLogger(__name__)

import os
import sys
import subprocess
from importlib import reload

from mechRig_toolkit_3.shelves import shelf_base as shelf_base

imp.reload(shelf_base)

from maya import cmds

from mechRig_toolkit_3.utils import locator
imp.reload(locator)
cmds.selectPref(trackSelectionOrder=True)

from mechRig_toolkit_3.utils import utility
imp.reload(utility)

from mechRig_toolkit_3.utils import week6
reload(week6)

from mechRig_toolkit_3.utils import ikmaya
imp.reload(ikmaya)

from mechRig_toolkit_3.utils import softik
imp.reload(softik)

from mechRig_toolkit_3.control_shapes import functions as ctl_func
imp.reload(ctl_func)

from mechRig_toolkit_3.control_shapes import core as ctl_core
imp.reload(ctl_core)

from mechRig_toolkit_3.control_shapes import color as ctl_color
imp.reload(ctl_color)

from mechRig_toolkit_3.control_shapes import transform as ctl_trans
imp.reload(ctl_trans)


ICON_DIR = os.path.join(os.path.dirname(__file__), 'shelf_mechRig_utils_icons')
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), 'shelf_mechRig_utils_scripts')
PLATFORM = sys.platform

sys.path.append(SCRIPTS_DIR)

RELOAD_SHELF_CMD = ("from mechRig_toolkit_3.shelves import shelf_mechRig_utils; import importlib as imp; "
                    "imp.reload(shelf_mechRig_utils); shelf_mechRig_utils.load(name='MechRig_utils')")
# evalDeferred: rebuilding the shelf/menu while one of its own items is still running can crash Maya
RELOAD_MENU_CMD = "from maya import cmds; cmds.evalDeferred(%r)" % RELOAD_SHELF_CMD


def explore_maya_project():
    """Opens explorer window to current Maya project location"""
    proj_dir = cmds.workspace(rd=True, q=True)
    subprocess.Popen(r'explorer /select,"{}scenes"'.format(proj_dir.replace("/", "\\")))
    LOG.info('Exploring to %s'.format(proj_dir))


def reload_shelf(shelf_name=SHELF_NAME):
    """Reloads shelf"""
    try:
        import shelf_base
        imp.reload(shelf_base)

        from mechRig_toolkit_3.shelves import shelf_mechRig_utils
        imp.reload(shelf_mechRig_utils)

        shelf_mechRig_utils.load(name=shelf_name)
        LOG.info("Successfully reloaded {} shelf".format(SHELF_NAME))
        return True
    except:
        LOG.error("Error reloading shelf")
        return


def load_mechRig_shelf(shelf_name=SHELF_NAME):
    """Reloads shelf"""
    try:
        import shelf_base
        import importlib as imp
        #imp.reload(shelf_base)

        import shelf_mechRig_utils
        imp.reload(shelf_mechRig_utils)
        #
        # shelf_mechRig_utils.load(name="MechRig_utils")

        LOG.info("Successfully reloaded {} shelf".format(SHELF_NAME))
        return True

    except:
        LOG.error("Error reloading shelf")
        return



def setup_mech_rig_marking_menu():

    from mechRig_toolkit_3.marking_menu import mechRig_marking_menu
    imp.reload(mechRig_marking_menu)
    mechRig_marking_menu.markingMenu()

    LOG.info("Setup Mech Rig Marking Menu")


class load(shelf_base._shelf):

    # Tear-off menu in Maya's main menu bar that mirrors the shelf popups
    mainMenuTitle = "MechRig"
    mainMenuTopItems = [("Reload Shelf", RELOAD_MENU_CMD)]
    menuTitles = {"generalTools": "General Tools", "snapTools": "Snap Tools",
                  "jointTools": "Joint Tools", "skinTools": "Skin Tools",
                  "controlTools": "Anim Control Tools", "utils": "Utilities"}

    def build(self):

        # Reload shelf button
        self.addButton(label="", icon=ICON_DIR + "/reloadShelf.png",
                      command="from mechRig_toolkit_3.shelves import shelf_mechRig_utils; "
                              "import imp;"
                              "imp.reload(shelf_mechRig_utils);"
                              "shelf_mechRig_utils.load(name='MechRig_utils');" )
        # Separator
        self.addButton(label="", icon=ICON_DIR + "/sep.png", command='')

        # General Tools
        self.addButton(label="", icon=ICON_DIR + "/generalTools.png")
        general_tools_menu = cmds.popupMenu(b=1)

        self.addMenuItemDivider(general_tools_menu, divider=True, dividerLabel='PROJECT...')

        self.addMenuItem(general_tools_menu, "Explore to Project Directory", command="from mechRig_toolkit_3.shelves "
                                                                           "import shelf_mechRig_utils;"
                                                                           "import imp;"
                                                                           "imp.reload(shelf_mechRig_utils);"
                                                                           "shelf_mechRig_utils.explore_maya_project()")

        self.addMenuItemDivider(general_tools_menu, divider=True, dividerLabel='SETUP...')

        self.addMenuItem(general_tools_menu, "Setup Marking Menu", command="from mechRig_toolkit_3.shelves "
                                                                           "import shelf_mechRig_utils;"
                                                                           "import imp;"
                                                                           "imp.reload(shelf_mechRig_utils);"
                                                                           "shelf_mechRig_utils.setup_mech_rig_marking_menu()")

        self.addMenuItemDivider(general_tools_menu, divider=True, dividerLabel='DISPLAY...')

        self.addMenuItem(general_tools_menu, "Toggle anti-alias viewport display", command="from mechRig_toolkit_3.utils import general; "
                                                                                    "import imp;"
                                                                                    "imp.reload(general);"
                                                                                    "general.toggle_antialias_viewport_display()")

        self.addMenuItem(general_tools_menu, "Set near clip plane", command="from mechRig_toolkit_3.utils import general; "
                                                                            "import imp;"
                                                                            "imp.reload(general);"
                                                                            "general.set_near_clip()")

        self.addMenuItemDivider(general_tools_menu, divider=True, dividerLabel='EDIT...')

        cmds.menuItem(p=general_tools_menu, l="Duplicate (Parent Only)", command=lambda *args: cmds.duplicate(parentOnly=True))

        # Snap Tools
        self.addButton(label="", icon=ICON_DIR + "/snapTools.png")
        snap_tools_menu = cmds.popupMenu(b=1)

        self.addMenuItemDivider(snap_tools_menu, divider=True, dividerLabel='OFFSET GROUPS...')

        cmds.menuItem(p=snap_tools_menu, l="Add offset and group transforms above selected control",
                      command=lambda *args: week6.add_transforms_selected())

        self.addMenuItemDivider(snap_tools_menu, divider=True, dividerLabel='CREATE LOCATORS...')

        self.addMenuItem(snap_tools_menu, "Locator at selected position",command="from mechRig_toolkit_3.utils import locator; "
                                                                        "import imp;"
                                                                        "imp.reload(locator);"
                                                                        "locator.selected_points()")

        self.addMenuItem(snap_tools_menu, "Locator at selected position/rotation", command="from mechRig_toolkit_3.utils import locator; "
                                                                                           "import imp;"
                                                                                           "imp.reload(locator);"
                                                                                           "locator.create_locator_snap()")

        self.addMenuItem(snap_tools_menu, "Locator at center of selected", command="from mechRig_toolkit_3.utils "
                                                                                     "import locator;"
                                                                                     "import imp;"
                                                                                     "imp.reload(locator);"
                                                                                     "locator.center_selection()")

        self.addMenuItem(snap_tools_menu, "Locator aimed at selected", command="from mechRig_toolkit_3.utils "
                                                                               "import locator;"
                                                                               "import imp;"
                                                                               "imp.reload(locator);"
                                                                               "locator.aim_selection()")

        self.addMenuItemDivider(snap_tools_menu, divider=True, dividerLabel='MATCHING TRANSFORMS...')

        self.addMenuItem(snap_tools_menu, "Snap first items to last (position + rotation)", command="from mechRig_toolkit_3.utils "
                                                                               "import locator;"
                                                                               "import imp;"
                                                                               "imp.reload(locator);"
                                                                               "locator.snap_object()")

        cmds.menuItem(p=snap_tools_menu, l="Snap first items to last (full matrix, incl. scale)",
                      command=lambda *args: week6.match_selection())

        self.addMenuItem(snap_tools_menu, "Match Transform / Re-pivot to Target...",
                         command="from mechRig_toolkit_3.utils import match_transform; import importlib; importlib.reload(match_transform); match_transform.show()")

        self.addMenuItem(snap_tools_menu, "Orient Pivot Rotation...",
                         command="from mechRig_toolkit_3.utils import orient_pivot; import importlib; importlib.reload(orient_pivot); orient_pivot.show()")


        # Joint Tools
        self.addButton(label="", icon=ICON_DIR + "/jointTools.png")
        joint_tools_menu = cmds.popupMenu(b=1)

        self.addMenuItemDivider(joint_tools_menu, divider=True, dividerLabel='CREATE...')

        self.addMenuItem(joint_tools_menu, "Create follicles/joints on selected surface...",
                         command="from mechRig_toolkit_3.utils "
                                 "import follicles; "
                                 "import imp; "
                                 "imp.reload(follicles); "
                                 "follicles.create_follicles_along_selected_surface()")

        self.addMenuItem(joint_tools_menu, "Create twist joints on selected 2 chain...",
                        command = "from mechRig_toolkit_3.utils import twistjoints; import imp; imp.reload(twistjoints); twistjoints.create_twistjoints();")


        self.addMenuItemDivider(joint_tools_menu, divider=True, dividerLabel='UTILITIES...')

        self.addMenuItem(joint_tools_menu, "Toggle LRA", command="from maya import cmds; cmds.toggle(localAxis=True)")

        self.addMenuItem(joint_tools_menu, "Freeze Joint Rotations", command="from maya import cmds;"
                                                                             "cmds.makeIdentity(apply=True, t=False, r=True, s=False, n=False, pn=False)")

        self.addMenuItem(joint_tools_menu, "Orient To", command="from mechRig_toolkit_3.utils import joints; joints.orientTo();")

        self.addMenuItemDivider(joint_tools_menu, divider=True, dividerLabel='IK...')

        cmds.menuItem(p=joint_tools_menu, l="Create Pole Vector (select PV control then IK handle)",
                      command=lambda *args: week6.create_pole_vector_from_selection())
        cmds.menuItem(p=joint_tools_menu, l="SoftIK (select IK handle + IK control)...",
                      command=lambda *args: softik.run())


        # Skin Tools
        self.addButton(label="", icon=ICON_DIR + "/skinTools.png")
        skin_tools_menu = cmds.popupMenu(b=1)

        self.addMenuItemDivider(skin_tools_menu, divider=True, dividerLabel='UTILITIES...')

        self.addMenuItem(skin_tools_menu, "Skinned Joints to new Selection Set from selected...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.joints_to_selectionset();")

        self.addMenuItem(skin_tools_menu, "Transfer Skin: Source -> Target",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.do_transfer_skin();")

        self.addMenuItem(skin_tools_menu, "Rename Shape Deformed nodes on selected...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.rename_shape_deformed_nodes();")

        self.addMenuItem(skin_tools_menu, "Print skinCluster command from selected...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.return_skin_command();")

        self.addMenuItemDivider(skin_tools_menu, divider=True, dividerLabel='Face Rigging Tools...')

        self.addMenuItem(skin_tools_menu, "Import blendShapes...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.import_shapes();")


        self.addMenuItem(skin_tools_menu, "Split Shapes into left and right along x axis...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.split_shape();")

        self.addMenuItem(skin_tools_menu, "Corrective Blendshape Creator",
                         command="from mechRig_toolkit_3.utils import correctives; import imp; imp.reload(correctives); correctives.correctiveBlendshapeCreator();")

        self.addMenuItem(skin_tools_menu, "Replace/Update BlendShape Geo",
                         command="from mechRig_toolkit_3.utils import replaceblendshape; import imp; imp.reload(replaceblendshape); replaceblendshape.replace_blendshape_geo();")



        self.addMenuItemDivider(skin_tools_menu, divider=True, dividerLabel='IMPORT/EXPORT...')

        self.addMenuItem(skin_tools_menu, "Import skin weight file onto selected (if it exists)...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.import_skin_weights_selected();")

        self.addMenuItem(skin_tools_menu, "Export skin weight file from selected...",
                         command="from mechRig_toolkit_3.utils import skin; import imp; imp.reload(skin); skin.export_skin_weights_selected();")

        self.addMenuItemDivider(skin_tools_menu, divider=True, dividerLabel='DUPLICATE RIG...')

        self.addMenuItem(skin_tools_menu, "Match Vertex Points: Source -> Target...",
                         command="from mechRig_toolkit_3.utils import match_vertex_points; import importlib; importlib.reload(match_vertex_points); match_vertex_points.show()")

        self.addMenuItem(skin_tools_menu, "Remap Weight Map to Duplicate Joints/Geo...",
                         command="from mechRig_toolkit_3.utils import weight_map_remapper; import importlib; importlib.reload(weight_map_remapper); weight_map_remapper.show()")


        # Anim Control Tools
        self.addButton(label="", icon=ICON_DIR + "/controlTools.png")
        ctl_tools_menu = cmds.popupMenu(b=1)

        cmds.menuItem(p=ctl_tools_menu, divider=True, dividerLabel='SHAPE...')
        cmds.menuItem(p=ctl_tools_menu, l="Save Shape...", command=ctl_func.save_ctl_shape_to_lib)

        sub = cmds.menuItem(p=ctl_tools_menu, l="Assign Shape to selected...", subMenu=1)

        for each in ctl_func.get_available_control_shapes():
            self.addMenuItem(sub, each[0], command=each[1])

        cmds.menuItem(p=ctl_tools_menu, l="Open Shape directory...",
                      c=lambda *args: ctl_core.open_control_shape_directory())

        cmds.menuItem(p=ctl_tools_menu, divider=True, dividerLabel='COLOR...')
        cmds.menuItem(p=ctl_tools_menu, l="Color Shapes", command=lambda *args: ctl_color.set_override_color_UI())

        cmds.menuItem(p=ctl_tools_menu, divider=True, dividerLabel='COPY/PASTE...')
        cmds.menuItem(p=ctl_tools_menu, l="Copy Shape", command=lambda *args: ctl_func.copy_ctl_shape())
        cmds.menuItem(p=ctl_tools_menu, l="Paste Shape", command=lambda *args: ctl_func.paste_ctl_shape())
        cmds.menuItem(p=ctl_tools_menu, l="Delete Shapes", command=lambda *args: ctl_func.delete_shapes())

        cmds.menuItem(p=ctl_tools_menu, divider=True, dividerLabel='TRANSFORM...')
        cmds.menuItem(p=ctl_tools_menu, l="Mirror Shape", command=lambda *args: ctl_trans.mirror_ctl_shapes())

        cmds.menuItem(p=ctl_tools_menu, divider=True)

        cmds.menuItem(p=ctl_tools_menu, l="Rotate X 90", command=lambda *args: ctl_trans.rotate_shape([90, 0, 0]))
        cmds.menuItem(p=ctl_tools_menu, l="Rotate Y 90", command=lambda *args: ctl_trans.rotate_shape([0, 90, 0]))
        cmds.menuItem(p=ctl_tools_menu, l="Rotate Z 90", command=lambda *args: ctl_trans.rotate_shape([0, 0, 90]))

        cmds.menuItem(p=ctl_tools_menu, divider=True)

        cmds.menuItem(p=ctl_tools_menu, l="Rotate X -90", command=lambda *args: ctl_trans.rotate_shape([-90, 0, 0]))
        cmds.menuItem(p=ctl_tools_menu, l="Rotate Y -90", command=lambda *args: ctl_trans.rotate_shape([0, -90, 0]))
        cmds.menuItem(p=ctl_tools_menu, l="Rotate Z -90", command=lambda *args: ctl_trans.rotate_shape([0, 0, -90]))

        cmds.menuItem(p=ctl_tools_menu, divider=True)

        cmds.menuItem(p=ctl_tools_menu, l="Scale Up Shape", command=lambda *args: ctl_trans.scale_up_selected())
        cmds.menuItem(p=ctl_tools_menu, l="Scale Down Shape", command=lambda *args: ctl_trans.scale_down_selected())

        cmds.menuItem(p=ctl_tools_menu, divider=True)

        cmds.menuItem(p=ctl_tools_menu, l="Flip Shape", command=lambda *args: ctl_trans.flip_shape_callback())
        cmds.menuItem(p=ctl_tools_menu, l="Flip Shape X", command=lambda *args: ctl_trans.flip_shape_X())
        cmds.menuItem(p=ctl_tools_menu, l="Flip Shape Y", command=lambda *args: ctl_trans.flip_shape_Y())
        cmds.menuItem(p=ctl_tools_menu, l="Flip Shape Z", command=lambda *args: ctl_trans.flip_shape_Z())


        # Utilities
        self.addButton(label="", icon=ICON_DIR + "/utils.png")
        utils_menu = cmds.popupMenu(b=1)
        cmds.menuItem(p=utils_menu, l="Lock All Channels on selected...",
                      command=lambda *args: utility.lock_unlock_channels(lock=True))
        cmds.menuItem(p=utils_menu, l="Unlock All Channels on selected...",
                      command=lambda *args: utility.lock_unlock_channels(lock=False))

        cmds.menuItem(p=utils_menu, l="Fix control shape reference display...",
                      command=lambda *args: utility.connect_controls_to_overrideDisplayType())

        cmds.menuItem(p=utils_menu, l="Create Category Switch (select rig top node)",
                      command=lambda *args: week6.create_category_ui())

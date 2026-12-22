# MECHANICAL RIG TOOLKIT  (mechRig_toolkit_3)

*Original toolkit by Tim Coleman (CGMA Mechanical Rigging) - https://github.com/tccoleman/mechRig_toolkit*
*Extended and maintained by DDintzner - last updated 2026-12-21*

A Maya Python toolkit for rigging: a **utility script library**, a **custom shelf**, a new **MechRig menu in Maya's main menu bar** (with tear-off menus), and a **marking menu**.

Everything on the shelf is also in the **MechRig** menu, so this document describes each tool once. For every tool it says **what to select, and in which order**.

**Legend**

| Mark | Meaning |
|---|---|
| ★ | Added by DDintzner (not in Tim's original toolkit) |
| (blank) | In the original toolkit |

Requires **Maya 2022+** (Python 3, PySide2 or PySide6). The marking menu also needs PyMEL.

> **Python 3 only.** Tim's original toolkit was written for Python 2 and does not run in current versions of Maya. This version has been ported to Python 3, so it is the one to use in Maya 2022 and later.

---

## What DDintzner added

Everything marked ★ in this document was added by DDintzner on top of Tim's original toolkit. It is treated here as one large update.

### ★ Ported to Python 3
The whole code base now runs on Python 3 (Maya 2022+). The original uses Python 2 syntax (`print` statements, `xrange`, `basestring`), which fails on import or at run time in current Maya, so the original can no longer be installed as is. Every module in this version compiles and imports cleanly on Python 3. This includes the Orient To fix and both `spaces.py` files.

### ★ The MechRig menu (inline pulldown with tear-off)
A **MechRig** menu now sits at the end of Maya's main menu bar. It mirrors every shelf popup:

- **Reload Shelf** is the first item. It runs deferred, so it is safe to use from inside the menu.
- Below it is one submenu per shelf icon: General, Snap, Joint, Skin, Anim Control and Utilities.
- **Every submenu has a dotted tear-off bar at the top. Click the bar to float that submenu as a window** and keep it beside the viewport, like Maya's own Display menu.
- You never maintain a second list. The menu is built from the same code as the shelf popups, so anything you add to the shelf appears in the menu after a reload.
- The shelf icons still work as before. Their left-click popups cannot be torn off (a Maya limitation of popup menus), which is why the menu exists.

### ★ Added tools
| Tool | Where |
|---|---|
| Match Transform / Re-pivot to Target | Snap Tools |
| Orient Pivot Rotation | Snap Tools |
| Match Vertex Points: Source -> Target | Skin Tools > DUPLICATE RIG |
| Remap Weight Map to Duplicate Joints/Geo | Skin Tools > DUPLICATE RIG |
| SoftIK (Tim's two-bone soft IK as a selection wrapper with checks) | Joint Tools > IK |
| Fix control shape reference display (from Tim's June 2020 upstream update) | Utilities |
| Snap first items to last (full matrix, incl. scale) | Snap Tools |
| Create twist joints on selected 2 chain | Joint Tools |
| Skinned Joints to new Selection Set | Skin Tools |
| Import blendShapes | Skin Tools |
| Split Shapes into left and right along x axis | Skin Tools |
| Corrective Blendshape Creator | Skin Tools |
| Replace/Update BlendShape Geo | Skin Tools |

### ★ Reorganized layout
The old "Week 6 Tools" group was dissolved and its items moved to where they belong:

| Item | Now in |
|---|---|
| Add offset and group transforms above selected control | **Snap Tools** (top, because it snaps groups onto the control) |
| Snap first object(s) to last | **Snap Tools** |
| Duplicate (Parent Only) | **General Tools** > EDIT |
| Create Pole Vector, SoftIK | **Joint Tools** > IK |
| Create Category Switch | **Utilities** |

### ★ Other changes
Follicle and skin updates, and `ikmaya` (which replaces `ik`).

---

## Installation

1. Put the **`mechRig_toolkit_3`** folder in `<USER>/Documents/maya/scripts/`.
   (Original upstream: clone https://github.com/tccoleman/mechRig_toolkit with GitHub Desktop, or download the zip.)
2. Restart Maya and, in the Script Editor (Python tab), test the install:

```python
import mechRig_toolkit_3
mechRig_toolkit_3.run_test()      # logs "installed successfully" and returns True
```

### Load the shelf (and the MechRig menu)
```python
from mechRig_toolkit_3.shelves import shelf_mechRig_utils
import importlib
importlib.reload(shelf_mechRig_utils)
shelf_mechRig_utils.load(name="MechRig_utils")
```
Loading the shelf also builds the **MechRig** menu. After that, use **MechRig > Reload Shelf** (or the reload icon on the shelf) to pick up code changes.

### Load automatically at Maya startup
Add to `<USER>/Documents/maya/scripts/userSetup.py`:

```python
import maya.utils

def load_mechRig_shelf():
    from mechRig_toolkit_3.shelves import shelf_mechRig_utils
    shelf_mechRig_utils.load(name="MechRig_utils")

maya.utils.executeDeferred(load_mechRig_shelf)
```

---

## How to read the tool reference

- **Select** lists what to select, **in order** where order matters. Maya remembers the order you click in, and the shelf turns on selection-order tracking for you.
- Tools that open a window are marked **(window)**.
- Most tools log what they did in the Script Editor.

---

## General Tools
| | Item | Select | What it does |
|---|---|---|---|
| | Explore to Project Directory | nothing | Opens Windows Explorer at the current Maya project's `scenes` folder. |
| | Setup Marking Menu | nothing | Builds the MechRig marking menu (see Marking Menu below). |
| | Toggle anti-alias viewport display | nothing | Switches viewport multisample and line anti-aliasing on or off together. |
| | Set near clip plane | nothing | Sets the `persp` camera near clip plane to 1.0. |
| | Duplicate (Parent Only) | the object(s) | Duplicates without their children. |

## Snap Tools
| | Item | Select | What it does |
|---|---|---|---|
| | **Add offset and group transforms above selected control** | one or more transforms (controls) | For each one, creates `_grp` and `_off` parent-only duplicates sitting exactly on the control, and parents the control under them: **`xxx_grp` > `xxx_off` > control**. Names come from replacing everything after the control's last `_` (`lf_arm_ctl` gives `lf_arm_grp`, `lf_arm_off`). Joints are skipped (transforms only). |
| | Locator at selected position | objects, joints, vertices, CVs... | A locator at each selected item. Objects use their pivot position. Rotation is not copied. |
| | Locator at selected position/rotation | objects | A locator at each selected object with its world position and rotation. The new locators end up selected. |
| | Locator at center of selected | any objects or components | One locator at the center of the bounding box of everything selected. Joints are handled. Faces are not supported. |
| | Locator aimed at selected | **exactly 3, in this order:** position, aim, up | A locator at the 1st item, its X axis aimed at the 2nd, its Y axis toward the 3rd. Local axes are shown. |
| | Snap first items to last (position + rotation) | the objects to move, then the **target last** | Moves and rotates every item before the last onto the last one. |
| ★ | Snap first items to last (full matrix, incl. scale) | the objects to move, then the **target last** | Same idea, but copies the whole world matrix, including scale. |
| ★ | **Match Transform / Re-pivot to Target...** (window) | see below | Snaps objects to a target, or re-pivots them. Handles skinned meshes. |
| ★ | **Orient Pivot Rotation...** (window) | see below | Reads a pivot's rotation, sets your own values, and tweaks by adding or subtracting. |

### ★ Match Transform / Re-pivot to Target
Terminology follows Maya's docs: the **Target** is what you match **to**, and the **Source** is the object(s) that get changed.

**Select the TARGET first (for example a locator), then the SOURCE object(s)**, then press **Match from Selection**. Tick *"Target is the LAST selected"* to use Maya's Match Transformations order instead. In the pivot modes, a single locator picked in the wrong place is recognized and used as the target automatically. You can also fill the Target and Source lists in the window explicitly.

| Mode | What happens |
|---|---|
| **Snap source to target** | The source (with its geometry and children) moves and rotates to the target. |
| **Move source pivot to target (position only)** | The source does not move. Its pivot goes to the target position. |
| **Match source pivot + rotation to target, keep geometry in place** | The pivot takes the target's position and rotation. The geometry and children stay exactly where they are. |

- Position and Rotation checkboxes pick what is matched.
- Maya cannot store a rotated pivot. The third mode works like Modify > Bake Pivot: it re-orients the transform and bakes the difference into the vertices. This works on meshes **with history**, and **one Ctrl+Z undoes it**.
- **Skinned meshes** (one skinCluster): with *"unbind > match > rebind"* ticked, the tool saves the weights, unbinds, re-pivots, rebinds to the same joints with the same settings, and restores the weights by vertex index. **The joints must be in bind pose.** Other deformers are skipped.
- The log prints pivot and rotation before and after, plus a **geometry drift check** ("geometry check OK").

### ★ Orient Pivot Rotation
Select the object(s), open the window, and it **reads the current rotation** into the X / Y / Z fields. It re-reads when the selection changes, and a **Read current** button does it manually. The geometry and the pivot position stay where they are. Like Match Transform, it works with history and on skinned meshes.

1. **Pivot rotation:** type your own X, Y and Z (degrees) and press **Apply rotation** (or Enter).
   - *World* is the pivot's real orientation in the scene. *Local* is the node's Rotate X/Y/Z channels, relative to its parent.
   - Values use the node's own rotate order, which is shown in the window.
2. **Tweak:** one row of X, Y and Z that is **added to the current rotation**. Positive or negative: type `-15` to go the other way, and `+15` then `-15` returns exactly to where you started.
   - *Local axes* turns the pivot about its own X, Y and Z. *World axes* turns it about the world axes.
   - The fields clear after applying (optional). X, Y and Z are applied together, so **tweak one axis at a time** for a predictable result.
3. **Show axis / Hide axis** toggles the local rotation axes so you can see what you are doing.

Select several objects and the same values are applied to each. Locators are refused (just rotate them).

---

## Joint Tools
| | Item | Select | What it does |
|---|---|---|---|
| | Create follicles/joints on selected surface... (window) | **one NURBS surface** | Asks for the number of follicles and an optional *spaced to ends* setting. Follicles and joints are created along the surface. The U or V direction is picked automatically. |
| ★ | Create twist joints on selected 2 chain... (window) | **exactly 2 joints: the parent joint first, then its child** | Asks for the twist name and the number of twist joints (default 2), then builds the twist joints between them with a twist IK handle and weighted constraints. |
| | Toggle LRA | any objects or joints | Toggles local rotation axis display. |
| | Freeze Joint Rotations | joints | Freezes rotations (rotate only). |
| | Orient To | **the source joint first, then one or more target joints** | Orients each target joint to match the source. Children are unparented temporarily and put back. See Known issues. |
| | Create Pole Vector | **an IK handle and a pole vector control (2 objects, either order)** | Places the control behind the mid joint, aims it, adds a `_grp` above it, and creates the pole vector constraint. |
| ★ | **SoftIK...** (window) | **the IK handle and the IK control (2 objects, either order)** | See below. |

### ★ SoftIK
Tim's soft IK (`ikmaya.add_softIK`), now one click away from the menu. It stops the "pop" as a two-bone chain straightens by adding a soft zone to the IK handle.

- Select the **IK handle** and the **IK control** it is constrained to, in either order. They are told apart by node type.
- The window asks for a **base name**, which only names the new utility nodes (`<base>_softIk_distance`, ...). It starts as the control's name without its `_ctl` suffix.
- It adds `soft_value`, `dist_value` and **`softIk`** (0-20, the one to animate) to the control.
- Before building anything it checks that the handle drives **exactly two joints with an end joint below them**. It refuses if the control already has a `softIk` attribute, and the button stays disabled with the reason shown.
- It runs as a single undo step.

---

## Skin Tools
| | Item | Select | What it does |
|---|---|---|---|
| ★ | Skinned Joints to new Selection Set from selected... (window) | a skinned mesh | Asks for a name, then creates a selection set of the mesh's influence joints. |
| | Transfer Skin: Source -> Target | **the skinned source first, then the target** (exactly 2) | Replaces any skin on the target, binds it to the source's joints, and copies the weights (closest point, one-to-one influences). |
| | Rename Shape Deformed nodes on selected... | geometry transforms | `ShapeDeformed` becomes `Shape`, and the original `Shape` becomes `ShapeOrig`. Keeps names stable for Alembic caching of referenced, deformed geo. |
| | Print skinCluster command from selected... | skinned mesh(es) | Prints a `cmds.skinCluster(...)` command in the Script Editor that recreates the skinning. |
| ★ | Import blendShapes... (window) | nothing | Pick a folder. Every `.obj` in it is imported as a blendshape mesh, named after the file. |
| ★ | Split Shapes into left and right along x axis... | **the neutral source mesh first, then the blendshape mesh** (exactly 2) | Creates left and right variations of the blendshape along X. |
| ★ | Corrective Blendshape Creator (window) | per step, see below | A 1-2-3 window for combination correctives. |
| ★ | Replace/Update BlendShape Geo (window) | **the NEW geo first, then the OLD geo** (exactly 2) | Pick the target blendShape in the window. The new geo is wired in with the same connections, renamed, and placed in the same hierarchy. The old one is deleted. |
| | Import skin weight file onto selected (if it exists)... | skinned mesh(es) | Reads `<Maya project>/data/<meshName>.xml` onto each mesh (by vertex index) and normalizes. Meshes without a file or a skinCluster are skipped with a warning. |
| | Export skin weight file from selected... | skinned mesh(es) | Writes `<Maya project>/data/<meshName>.xml` for each mesh. The `data` folder must exist. |
| ★ | **Match Vertex Points: Source -> Target...** (window) | see below | Copies vertex positions between identical meshes. |
| ★ | **Remap Weight Map to Duplicate Joints/Geo...** (window) | nothing (names are looked up in the scene) | Re-uses a skin weight XML on a duplicated set of joints and geo. |

### Corrective Blendshape Creator, in order
1. **Create Corrective Blendshape.** Select the **master mesh** (it must have a blendShape node), then **blendshape 1**, then **blendshape 2**. The window then tells you to remodel the new corrective.
2. **Transfer Point Position.** Select the BlendShape, then the new corrective blendshape, to transfer point positions.
3. **Connect Blendshape to Master.** Adds the delta shape and an expression that fires the corrective when both shapes are active.

The **Restart** button clears the process.

### ★ Match Vertex Points
Use this to keep two duplicates in sync, for example after reshaping one robot finger.

- **Select the source first, then the targets**, and press **Match from Selection (first -> rest)**. You can also fill the Source and Targets lists explicitly.
- The meshes must have **identical topology** (same vertex count and order). A topology check refuses mismatches.
- Positions are copied **in local (object) space** by vertex index, so the targets keep their own transforms.
- Combos choose whether to read the source before deformers, and whether to write the target before deformers (so skinned targets work).
- This edit is **not undoable with Ctrl+Z**. Use the window's **Undo last match** button.

### ★ Remap Weight Map to Duplicate Joints/Geo
Re-uses an exported skin weight map (the `deformerWeights` XML, for example from *Export skin weight file*) on a duplicated finger, leg or any rig part. It substitutes names inside the map, writes a new map, and can apply it.

1. **Weight maps:** add one or more XML files.
2. **Renames:** a Search/Replace table (for example `finger_1` to `finger_2`). Add as many pairs as you need. They apply top to bottom, and **Apply to table** previews the result.
3. **Names table:** shows every geo and joint in the map, the name it will become, and its status in the scene (green is found, red is missing, orange is a warning). You can edit the new names.
4. **Options:** import method (`index` by default), create the skinCluster if missing, add missing influences, normalize.
   - Give the **new weight map file a name** and choose the **output folder**.
5. **Write new weight map only**, or **Write weight map + Import to Scene**, which also applies the map to the geo and joints it finds.

---

## Anim Control Tools
Controls are nurbs curve transforms. Shapes are stored as `.json` files in `control_shapes/shapes`.

| | Item | Select | What it does |
|---|---|---|---|
| | Save Shape... | one control curve | Asks for a name and saves its shape to the library. |
| | Assign Shape to selected... | control(s) (curve or plain transform). **Nothing selected creates a new control.** | Choose a shape from the submenu. Controls that have no curve get one. |
| | Open Shape directory... | nothing | Opens the shape library folder. |
| | Color Shapes (window) | control(s) | Sets the curve override color, or disables the override. |
| | Copy Shape | **one control** (the first selected) | Copies its shape and color. |
| | Paste Shape | the target control(s) | Applies the copied shape and color. |
| | Delete Shapes | control(s) | Deletes the curve shapes under the selected transforms. |
| | Mirror Shape | a control named with `lf_` or `rt_` | Copies its shape, flipped, onto the matching control on the other side (the `lf_` or `rt_` name swapped), along with its color. |
| | Rotate X / Y / Z  +90 and -90 | control(s) | Rotates the **shape only**, in object space. |
| | Scale Up / Scale Down Shape | control(s) | Scales the shape by 1.1 or 0.9. |
| | Flip Shape, Flip Shape X / Y / Z | control(s) | Mirrors the shape across all axes, or one axis. |

---

## Utilities
| | Item | Select | What it does |
|---|---|---|---|
| | Lock All Channels on selected... | node(s) | Locks and hides translate, rotate, scale and visibility. |
| | Unlock All Channels on selected... | node(s) | Unlocks them and makes them keyable. |
| ★ | Fix control shape reference display... | nothing | From Tim's June 2020 update. Connects `rig.overrideDisplayType` to every nurbs curve under `rig` whose name contains `_ctl`, so the rig vis switch works on controls that have *override enabled*. Needs a top node named `rig`. |
| | Create Category Switch | **the rig top node** | Asks for a category name. Creates a category transform under the top node, plus an `off / on / reference` attribute on the top node that drives its visibility and display type. |

---

## Marking Menu
Hold **RMB + Ctrl + Alt** in the viewport. Set it up from **General Tools > Setup Marking Menu**.
It contains: Script Editor, Node Editor, Connection Editor, Outliner, Paint Weights, Rebuild Marking Menu, a **Locators** radial (locator at selected, at center of selected) and a **Joints** radial (show joint axis, disable segment scale compensate, joint orient tools, Create Joint, Edit Joint Pivot, Rotations: freeze, restore, zero rotations, zero orient and zero axis). See Known issues.

---

## For developers

### Adding a tool
1. Put the code in `utils/` with a function (or a `show()` for windows). For windows, give the dialog an `objectName` and close old copies in `show()` so reloads do not stack windows.
2. Add a menu item in `shelves/shelf_mechRig_utils.py` inside the right popup:

```python
self.addMenuItem(snap_tools_menu, "My Tool...",
                 command="from mechRig_toolkit_3.utils import my_tool; import importlib; "
                         "importlib.reload(my_tool); my_tool.show()")
```
3. Reload with **MechRig > Reload Shelf**. The tool appears in the shelf popup **and** in the MechRig menu automatically.

### The MechRig menu
`shelves/shelf_base.py` records every `cmds.popupMenu` and `cmds.menuItem` created while `build()` runs (callables included) and replays them under `cmds.menu(tearOff=True)`. A shelf opts in with class attributes:

```python
class load(shelf_base._shelf):
    mainMenuTitle = "MechRig"                        # None = no main-menu mirror
    mainMenuTopItems = [("Reload Shelf", RELOAD_MENU_CMD)]
    menuTitles = {"snapTools": "Snap Tools"}         # icon file name -> submenu title
```

### Git
This folder is a git repository. Tim's upstream master was last updated 2020-06-17. Its `utility.py` and shelf change is included here. His CamBot build changes (`builds/Cambot_rig`) were not compared.

---

## Known issues

- **Marking menu:** the Locators radial and the header comment still import `mechRig_toolkit` (the original package name) instead of `mechRig_toolkit_3`, so those entries fail unless the original package is also installed.
- **Skinned re-pivoting** (Match Transform / Orient Pivot) needs the joints in bind pose. The drift check in the log tells you if something moved.
- **Explore to Project Directory** is Windows only.

---

## Change log

**2026-12-21**
- Added the **MechRig main-menu pulldown** with tear-off submenus and Reload Shelf as the first item.
- Added **Match Transform / Re-pivot**, **Orient Pivot Rotation**, **Match Vertex Points**, **Remap Weight Map**, and a **SoftIK** menu item with a small selection window around Tim's `add_softIK`.
- Pulled in Tim's June 2020 update (**Fix control shape reference display**).
- Reorganized the shelf: dissolved "Week 6 Tools"; offset groups, snap items, duplicate, pole vector, category switch and SoftIK moved into their categories.
- Ported the remaining Python 2 code to Python 3: `xrange` in `joints.py` (fixes Orient To), `print` statements and `basestring` in both `spaces.py` files, `print` statements and a missing bracket in `tmp.py`, `is` string comparisons in `correctives.py` and `follicles.py`, and a regex escape in `control_shapes/core.py`.
- Rewrote this README.

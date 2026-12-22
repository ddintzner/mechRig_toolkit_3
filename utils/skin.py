"""
skin.py

Various skinning functions.

    from mechRig_toolkit.utils import skin

"""
import logging

logging.basicConfig()
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)

import os.path
from functools import partial

from maya import cmds, mel


def joints_to_selectionset():
    """Selected bind joints to a new selection set"""

    import maya.cmds as cmds

    def create_window():
        window_name = "my_window"
        if cmds.window(window_name, exists=True):
            cmds.deleteUI(window_name)

        cmds.window(window_name, title="Enter Value", widthHeight=(200, 70))
        cmds.columnLayout(adjustableColumn=True)

        cmds.text(label="Enter a Selection Set name:")
        text_field = cmds.textField()

        cmds.button(label="OK", command=lambda *args: get_value_and_close(text_field, window_name))

        cmds.showWindow(window_name)

    def get_value_and_close(text_field, window_name):
        selectionName = cmds.textField(text_field, query=True, text=True)
        print("Entered Selection Set name:", selectionName)

        sel = cmds.ls(sl=True)
        jnts = cmds.skinCluster(sel, inf=True, q=True)
        cmds.select(jnts)
        cmds.sets(jnts, name=selectionName)

        cmds.deleteUI(window_name)


    create_window()



def do_transfer_skin():
    """Transfer skin of first selected object to second selected object"""

    selection = cmds.ls(selection=True)

    if len(selection) == 2:
        transfer_skin(selection[0], selection[1])
    else:
        LOG.error('Please select source and target object to transfer skin')
        return


def transfer_skin(source, target):
    """Transfer the skinning from source object to target object"""
    src_geom = source
    src_skin = mel.eval('findRelatedSkinCluster("{}")'.format(src_geom))

    if src_skin:
        src_infs = cmds.skinCluster(src_skin, query=True, influence=True)

        tgt_geom = target
        tgt_skin = mel.eval('findRelatedSkinCluster("{}")'.format(tgt_geom))
        if tgt_skin:
            cmds.delete(tgt_skin)
        tgt_skin = cmds.skinCluster(src_infs, tgt_geom, name=tgt_geom + '_skinCluster', toSelectedBones=True)[0]
        cmds.copySkinWeights(sourceSkin=src_skin, destinationSkin=tgt_skin, surfaceAssociation='closestPoint', influenceAssociation='oneToOne', noMirror=True, smooth=False)

        LOG.info('Successfully transferred skinning from {} to {}'.format(source, target))

    else:
        LOG.error('No skinCluster found on {}'.format(source))
        return


def rename_shape_deformed_nodes():
    """Select geo transforms with ShapeDeformed named shapes and run
    ShapeDeformed nodes will be renamed to "Shape" and "Shape" intermediate
    nodes will be suffixed with "Orig"

    Note:  When referenced geometry is deformed, Maya will make the original
    shape node the "intermediate" node, and create a new "ShapeDeformed" node.
    This can be problematic for things like Alembic caching that use node names
    for node matching.  "ShapeDeformed" nodes would cause a mismatch with the original
    model and break that caching workflow.  This script should resolve this issue.
    """
    selection = cmds.ls(selection=True)

    if selection:
        for geo_tfm in selection:
            geo_shps = cmds.listRelatives(geo_tfm, shapes=True)
            if geo_shps:
                # Done in two passes so we're sure to rename the original
                # Shape node FIRST, then rename the ShapeDeformed node

                # Pass 1 - rename Shape node to ShapeOrig
                for geo_shp in geo_shps:
                    if geo_shp.endswith('Shape'):
                        cmds.rename(geo_shp, '{}Orig'.format(geo_shp))
                        LOG.info('Renamed {} to {}'.format(geo_shp, '{}Orig'.format(geo_shp)))

                # Pass 2 - rename ShapeDeformed node to Shape
                for geo_shp in geo_shps:
                    if geo_shp.endswith('ShapeDeformed'):
                        cmds.rename(geo_shp, geo_shp.replace('Deformed', ''))
                        LOG.info('Renamed {} to {}'.format(geo_shp, geo_shp.replace('Deformed', '')))

    else:
        LOG.error('Nothing selected, select geometry transforms and try again')
        return


def return_skin_command():
    """Returns skinCluster command to replicate selected objects skinning"""
    selection = cmds.ls(selection=True)
    if selection:
        for item in selection:
            sc = mel.eval('findRelatedSkinCluster("{}")'.format(item))
            if sc:
                infs = cmds.skinCluster(sc, q=True, inf=True)
                str_infs = " ".join(infs)
                sc_name = '{}_sc'.format(item)
                print("cmds.skinCluster({}, '{}', n='{}', tsb=True)".format(str(infs), item, sc_name))


def import_shapes():


    def select_directory_dialog(*args):
        """
        Opens a file dialog to allow the user to select a directory.
        Returns the selected directory path, or None if the dialog is cancelled.
        """
        # fileMode = 3 displays only directories in the dialog
        # dialogStyle = 2 provides a more modern dialog appearance
        # caption sets the title of the dialog window
        selected_directory = cmds.fileDialog2(
            fileMode=3,
            dialogStyle=2,
            caption="Select Directory"
        )

        if selected_directory:
            # fileDialog2 returns a list, even if only one item is selected in this mode
            print(selected_directory[0])
            return selected_directory[0]
        else:
            return None


    class MR_Window(object):

        # constructor
        def __init__(self):

            self.window = "MR_Window"
            self.title = "Import Shapes"
            self.size = (950, 150)

            # close old window is open
            if cmds.window(self.window, exists=True):
                cmds.deleteUI(self.window, window=True)

            # create new window
            self.window = cmds.window(self.window, title=self.title, widthHeight=self.size)

            cmds.rowColumnLayout(numberOfColumns=1, columnSpacing=(1, 10), rowSpacing=(1, 10))

            cmds.rowLayout(numberOfColumns=1)
            separator_b = cmds.separator(height=5)
            cmds.setParent("..")

            cmds.rowLayout(numberOfColumns=1)
            cmds.text(label="Import entire directory of blend shapes")
            cmds.setParent("..")


            cmds.rowLayout(numberOfColumns=3)
            cmds.text(label="Shapes Directory: ")
            proj_dir = cmds.workspace(rd=True, q=True)
            self.inputDirectory = cmds.textField("inputDirectory", w=550, text=proj_dir)

            self.chosen_path = cmds.button(label="Select", command=self.open_directory_dialog)
            cmds.setParent("..")

            cmds.rowLayout(numberOfColumns=1)
            self.importShapesBtn = cmds.button(label='Import Shapes', command=self.importShapes)
            cmds.setParent("..")


            # display new window
            cmds.showWindow()


        def open_directory_dialog(self, *args):

            inputDirectory = cmds.textField(self.inputDirectory, query=True, text=True)
            selected_directory = cmds.fileDialog2(dir=inputDirectory, fileMode=2, caption="Choose a directory")

            if selected_directory:
                print("Selected directory:", selected_directory[0])
                #self.inputDirectory = selected_directory[0]
                cmds.textField("inputDirectory", edit=True, tx=selected_directory[0])

        def importShapes(self, *args):

            shapesdirectory = cmds.textField(self.inputDirectory, query=True, text=True)
            shapesdirectory = "{0}\\".format(shapesdirectory)

            cmds.deleteUI(self.window)

            files = cmds.getFileList(folder=shapesdirectory, filespec='*.obj')

            if not files:
                LOG.warning('No .obj files found')

            for f in files:
                cmds.file(shapesdirectory + f, i=True)
                meshName = f.replace('.obj', '')
                print(meshName)
                cmds.rename('head_base_source_0', meshName)

    importShapesWindow = MR_Window()



def split_shape():
    """Creates left and ride side variations of a blendshape along the X axis

    Usage: Select your source face, then select the blendshape you created
    """
    selection = cmds.ls(selection=True)

    if len(selection) != 2:
        LOG.warning('Please select 2, source mesh and blendshape mesh.')
        return

    for shape in selection:
        LOG.info(cmds.objectType(shape))
        if not cmds.objectType(shape, isType="transform"):
            LOG.warning('Please select mesh only.')
            return

    LOG.info('split shapes complete')

    def createSplitShape(percentRange):

        def getValue(x, range, max):
            value = (1 - x / (range * max)) / 2
            return clamp(value, 0, 1)

        def clamp(value, low, high):
            if value < low:
                return low
            if (value > high):
                return high
            return value

        def getShapeNode(transform):
            return cmds.listRelatives(transform, shapes=True)[0]

        (sourceObj, targetObj) = cmds.ls(sl=1)
        sourceShape = getShapeNode(sourceObj)

        # look at number of verticies
        cmds.select(sourceObj)
        numVerts = cmds.polyEvaluate(v=1)

        # figure out width of face (assume X axis)
        rgtX = 0
        lftX = 0
        for i in range(0, numVerts):
            testX = cmds.pointPosition(targetObj + ".vtx[" + str(i) + "]", l=1)[0]
            if testX < rgtX:
                rgtX = testX
            if testX > lftX:
                lftX = testX

        # duplicate face twice (one left, one right)
        cmds.select(targetObj)
        targetObj_Lft = cmds.duplicate(n='lf_' + targetObj)[0]
        cmds.move(rgtX * -2.1, 0, 0, r=1)
        cmds.select(targetObj)
        targetObj_Rgt = cmds.duplicate(n='rt_' + targetObj)[0]
        cmds.move(rgtX * 2.1, 0, 0, r=1)

        side = 1
        # on each object
        for target in ([targetObj_Lft, targetObj_Rgt]):
            side *= -1
            # for each vert
            for i in range(0, numVerts):
                # get vert positions
                # sourcePos = cmds.getAttr(sourceShape + '.pnts[' + str(i) + ']')[0]
                # targetPos = cmds.getAttr(target + '.pnts[' + str(i) + ']')[0]
                sourcePos = cmds.pointPosition(sourceObj + ".vtx[" + str(i) + "]", l=1)
                targetPos = cmds.pointPosition(target + ".vtx[" + str(i) + "]", l=1)

                # find difference
                differencePos = (sourcePos[0] - targetPos[0], sourcePos[1] - targetPos[1], sourcePos[2] - targetPos[2])

                # get falloff amount from side of object
                testX = cmds.pointPosition(sourceObj + ".vtx[" + str(i) + "]", l=1)[0]
                falloff = getValue(testX, percentRange, rgtX * side)

                # move vert difference * falloff amount
                cmds.xform(target + '.vtx[' + str(i) + ']',
                           rt=(differencePos[0] * falloff, differencePos[1] * falloff, differencePos[2] * falloff))

        cmds.select(cl=True)


    class MR_Window(object):

        # constructor
        def __init__(self):

            self.window = "MR_Window"
            self.title = "Shape Split"
            self.size = (400, 150)

            parentJntName = ".1";


            # close old window is open
            if cmds.window(self.window, exists=True):
                cmds.deleteUI(self.window, window=True)

            # create new window
            self.window = cmds.window(self.window, title=self.title, widthHeight=self.size)

            cmds.columnLayout(adjustableColumn=True)

            cmds.text(self.title)
            cmds.separator(height=20)

            # Create a text control with left alignment
            cmds.text(label="   .1 = 10% falloff  | .3 = 30% falloff  |  1 = 100% falloff (probably looks bad) ", align='center')
            cmds.separator(height=20)

            cmds.text(label="   .2 = mouth area  | .05 = lips area  |  .085 = eye area ",
                      align='center')
            cmds.separator(height=20)


            self.PercentageRange = cmds.textFieldGrp(label='Percentage Range:', text=0.1)

            cmds.separator(height=20)
            self.twistCreateBtn = cmds.button(label='Create Split Shapes', command=self.createSplit)


            # display new window
            cmds.showWindow()

        def createSplit(self, *args):

            percentRange = cmds.textFieldGrp(self.PercentageRange, query=True, text=True)
            cmds.deleteUI(self.window)

            createSplitShape(float(percentRange))

    createTwistWindow = MR_Window()

def import_skin_weights_selected():
    """Imports skin weights on selected meshes from Maya Project's "data" directory
    using Maya's deformerWeights command.

    Skin weights should be exported using the meshes name, for instance, the skin weight
    file for the mesh "cn_head_mesh" should be exported as "cn_head_mesh.xml'

    If a skin weight file is not found, the process is skipped without error
    """
    PROJ_PATH = cmds.workspace(query=True, rd=True)
    DATA_PATH = PROJ_PATH + 'data/'

    selection = cmds.ls(selection=True)
    if selection:
        for mesh in selection:
            # Check if there's a skin cluster on mesh
            sc = mel.eval('findRelatedSkinCluster("{}")'.format(mesh))
            if sc:
                # Check if the skin weight xml file exist
                if os.path.exists(DATA_PATH+"{}.xml".format(mesh)):
                    cmds.deformerWeights("{}.xml".format(mesh), im=True, method='index', deformer=sc, path=DATA_PATH)
                    cmds.skinCluster(sc, edit=True, forceNormalizeWeights=True)
                    LOG.info('Imported skin weight file {}'.format((DATA_PATH+"{}.xml".format(mesh))))
                else:
                    LOG.warning('No skin weight XML file found for {}'.format(mesh))
            else:
                LOG.warning('No skin cluster found on {}'.format(mesh))


def export_skin_weights_selected():
    """Exports skin weights on selected meshes to Maya Project's "data" directory
    using Maya's deformerWeights command.

    Skin weights are exported using the meshes name, for instance, the skin weight
    file for the mesh "cn_head_mesh" would be exported as "cn_head_mesh.xml'

    If a skin cluster is not found on a mesh, the process is skipped without error
    """
    PROJ_PATH = cmds.workspace(query=True, rd=True)
    DATA_PATH = PROJ_PATH + 'data/'

    selection = cmds.ls(selection=True)
    if selection:
        for mesh in selection:
            # Check if there's a skin cluster on mesh
            sc = mel.eval('findRelatedSkinCluster("{}")'.format(mesh))
            if sc:
                # Check if the skin weight xml file exist
                if os.path.exists(DATA_PATH):
                    cmds.deformerWeights("{}.xml".format(mesh), export=True, method='index', deformer=sc, path=DATA_PATH)
                    LOG.info('Exported skin weight data to {}'.format((DATA_PATH+"{}.xml".format(mesh))))
                else:
                    LOG.warning('No data directory found under {} to save skin weight file to'.format(PROJ_PATH))
            else:
                LOG.warning('No skin cluster found on {}'.format(mesh))


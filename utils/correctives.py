"""
correctives.py

Various correctives functions.

    from mechRig_toolkit.utils import correctives

"""
import logging

logging.basicConfig()
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)

import os.path
from functools import partial

from maya import cmds, mel

# UI Elements
bsWin = "correctiveBSWin"
bsLayout = "correctiveBSLayout"
btnCreateCorrectiveBS = "btnCreateCorrectiveBS"
btnConnectCorrectiveBS = "btnConnectCorrectiveBS"
btnTransferPointBS = "btntransferPointBS"
btnRestart = "btnRestart"
lblMsgBS = "lblMsgBS"
# End UI Elements

# BS variables
master = ""
blendshape1 = ""
blendshape2 = ""
corrective_blendshape = ""  # name of the corrective blendshape
delta_blendshape = ""  # name of the delta blendshape who have the combination of the two original blendshapes and the corrective blendshape






def correctiveBlendshapeCreator():

    """Eases the creation of corrective blendshapes and their connection to the original mesh."""

    import maya.cmds as cmds


    # End BS variables

    def showSuccessMsg(msg):
        global lblMsgBS
        cmds.text(lblMsgBS, e=True, l=msg, bgc=(0, 0.54, 0))

    def showFailMsg(msg):
        global lblMsgBS
        cmds.text(lblMsgBS, e=True, l=msg, bgc=(0.92, 0.08, 0.19))

    def showInfoMsg(msg):
        global lblMsgBS
        cmds.text(lblMsgBS, e=True, l=msg, bgc=(0.8, 0.8, 0.6))

    def correctiveBlendshapeExists(obj, blendshape1, blendshape2):
        """
        Checks to see if a corrective blendshape for the given bs1 and bs2 exists on the master mesh
        """
        blendshape_node = getBlendshapesFromMaster(obj)[0]
        # Now we need to check if the two possible name combinations exists in the blendshape node.
        corrective_blendshape_name1 = "%s_%s_delta" % (blendshape1, blendshape2)
        corrective_blendshape_name2 = "%s_%s_delta" % (blendshape2, blendshape1)
        return (cmds.attributeQuery(corrective_blendshape_name1, node=blendshape_node, ex=True) or cmds.attributeQuery(
            corrective_blendshape_name2, node=blendshape_node, ex=True))

    def clearHistory(obj):
        """
        Clears the construction history of specified obj.
        """
        cmds.delete(obj, ch=True)

    def getSkinClusterNode(obj):
        """
        Gets the skin cluster nodes of an object. If there isn't any
        return None.
        """
        shape_node = cmds.listRelatives(obj, shapes=True)
        skincluster_node = cmds.listConnections(shape_node[0], d=False, s=True, type="skinCluster")
        return skincluster_node

    def hasSkinCluster(obj):
        """
        Checks if the object is binded to a skin cluster.
        """
        skincluster_node = getSkinClusterNode(obj)
        if skincluster_node is not None:
            return True
        else:
            return False

    def getShapeNode(obj):
        """
        Returns the shape node of an object.
        """
        return cmds.listRelatives(obj, shapes=True)

    def getBlendshapesFromMaster(obj):
        """
        Returns the blendshape nodes of target obj.
        """
        # Blendshape nodes are connected to the shape node, not the transform!
        if hasSkinCluster(obj):
            skin_cluster = getSkinClusterNode(obj)
            blendshape_nodes = getBlendshapeNodes(skin_cluster[0])
        else:
            shape_node = cmds.listRelatives(obj, shapes=True)
            blendshape_nodes = getBlendshapeNodes(shape_node[0])
        return blendshape_nodes

    def getBlendshapeNodes(node):
        return cmds.listConnections(node, d=False, s=True, type="blendShape")

    def getBlendshapeWeightCount(obj):
        """
        Returns the total number of weights in a blendshape node.
        """
        return cmds.blendShape(obj, q=True, wc=True)

    def setBlendshapeWeight(obj, weight, value):
        """
        Turn on blenshape of a object
        """
        blendshape_node = getBlendshapesFromMaster(obj)[0]
        cmds.setAttr(blendshape_node + "." + weight, value)

    def getBlendshapeWeight(obj, weight):
        """
        Get the weight value of blendshape
        """
        blendshape_node = getBlendshapesFromMaster(obj)[0]
        return cmds.getAttr(blendshape_node + "." + weight)

    def getVertices(obj):
        vertices = list()
        for v in cmds.getAttr(obj + ".vrts", multiIndices=True):
            vertices.append(cmds.pointPosition(obj + ".vtx[" + str(v) + "]", w=True))
        return vertices

    def getObjWidth(obj):
        vertices = getVertices(obj)
        return max([v[0] for v in vertices]) - min([v[0] for v in vertices])

    def getBlendshapePosFromMaster(master):
        """
        Returns the blendshape position in X based on the master's X position.
        """
        master_pos = cmds.getAttr(master + ".tx")
        return master_pos + getObjWidth(master)

    def createCorrectiveBlendshape(master, blendshape1, blendshape2):
        """
        Creates the corrective blendshape to be reshaped,  using the master as template.
        """
        corrective_blendshape_pos = getBlendshapePosFromMaster(master)
        corrective_blendshape = "%s_%s_corrective" % (blendshape1, blendshape2)
        cmds.duplicate(master, name=corrective_blendshape)
        if (getBlendshapeWeight(master, blendshape1) == 0) and (getBlendshapeWeight(master, blendshape2) == 0):
            cmds.blendShape(blendshape1, blendshape2, corrective_blendshape)
            setBlendshapeWeight(corrective_blendshape, blendshape1, 1)
            setBlendshapeWeight(corrective_blendshape, blendshape2, 1)
            clearHistory(corrective_blendshape)
        cmds.move(corrective_blendshape_pos, 0, 0, corrective_blendshape)
        return corrective_blendshape

    def applyBlendshapesToDelta(master, blendshape1, blendshape2, corrective_blendshape):
        """
        Applies the bs1, bs2 and corrective_bs to a copy of the master,
        in order to create the final substraction of the bs1 and bs2 against
        corrective bs.
        """
        delta_blendshape = corrective_blendshape.replace("corrective", "delta")
        delta_blendshape_pos = getBlendshapePosFromMaster(corrective_blendshape)
        blendshape_node = getBlendshapesFromMaster(master)[0]
        cmds.setAttr(blendshape_node + ".envelope", 0)
        cmds.duplicate(master, name=delta_blendshape)
        cmds.setAttr(blendshape_node + ".envelope", 1)
        cmds.move(delta_blendshape_pos, 0, 0, delta_blendshape)
        blendshape_node = cmds.blendShape(blendshape1, blendshape2, corrective_blendshape, delta_blendshape)[0]

        print("blendshape_node: {0}".format(blendshape_node))
        blendShapeNameCounter = 1
        blendShapeName = "{0}_{1}{2}".format(master, "corrective_bls", blendShapeNameCounter)

        # keep name of the blendshape unique and incremental
        while cmds.objExists(blendShapeName):
            blendShapeNameCounter += 1
            blendShapeName = "{0}_{1}{2}".format(master, "corrective_bls", blendShapeNameCounter)

        blendshape_node = cmds.rename(blendshape_node, blendShapeName)
        cmds.setAttr(blendshape_node + "." + blendshape1, -1)
        cmds.setAttr(blendshape_node + "." + blendshape2, -1)
        cmds.setAttr(blendshape_node + "." + corrective_blendshape, 1)
        return delta_blendshape

    def addDeltaToMasterBlendshape(master, delta):
        """
        Adds the template blendshape with the corrective substraction
        to the master blendshape.
        """
        blendshape_node = getBlendshapesFromMaster(master)[0]
        weight_count = getBlendshapeWeightCount(master)
        blendShapeDeltatoMaster = cmds.blendShape(master, e=True, t=[master, weight_count + 1, delta, 1])

    def addCorrectiveExpressionToMaster(master, blendshape_delta, blendshape1, blendshape2):
        """
        Add expression to turn on corrective expression when
        bs1 and bs2 are active.
        """
        master_blendshape = getBlendshapesFromMaster(master)[0]
        expression_name = "exp_" + blendshape_delta
        expression_string = master_blendshape + "." + blendshape_delta + "=" + master_blendshape + "." + blendshape1 + " * " + master_blendshape + "." + blendshape2 + ";"
        cmds.expression(s=expression_string, n=expression_name)

    def createCopy(*args):
        global master, blendshape1, blendshape2, corrective_blendshape
        blendshapes = cmds.ls(sl=True)
        if (len(blendshapes) == 3):
            if (corrective_blendshape is ""):
                master = blendshapes[0]
                if (getBlendshapesFromMaster(master) is not None):
                    blendshape1 = blendshapes[1]
                    blendshape2 = blendshapes[2]
                    if (not correctiveBlendshapeExists(master, blendshape1, blendshape2)):
                        corrective_blendshape = createCorrectiveBlendshape(master, blendshape1, blendshape2)
                        showSuccessMsg("Corrective blendshape created successfully. Remodel it!")
                    else:
                        showFailMsg("Corrective blendshape already exists.")
                else:
                    showFailMsg("The master mesh doesn't has any blendshape node.")
            else:
                showFailMsg(
                    "A corrective blendshape is already on creation process. Hit the restart button if you want to start all over again.")
        else:
            showFailMsg(
                "Incorrect number of blendshapes objs selected! Please select the master, blenshape1 and blendshape2.")

    def transferAttributesToCorrective(*args):

        transferObjects = cmds.ls(selection=True)

        # transferAttributes -transferPositions 1 -transferNormals 1 -transferUVs 0 -transferColors 0 -sampleSpace 4 -sourceUvSpace "map1" -targetUvSpace "map1" -searchMethod 3-flipUVs 0 -colorBorders 1 ;
        transferAttr = cmds.transferAttributes(transferObjects[0], transferObjects[1], transferPositions=1,
                                               transferNormals=1, sampleSpace=4, transferUVs=0, transferColors=0,
                                               searchMethod=3)
        cmds.rename(transferAttr, "{0}_{1}.transferAttr".format(transferObjects[0], transferObjects[1]))

        print("transfer Attributes {0} to {1}".format(transferObjects[0], transferObjects[1]))

    def connectoToMaster(*args):
        global master, blendshape1, blendshape2, corrective_blendshape
        if ((master is not "") and (blendshape1 is not "") and (blendshape2 is not "") and (
                corrective_blendshape is not "")):
            delta_blendshape = applyBlendshapesToDelta(master, blendshape1, blendshape2, corrective_blendshape)
            addDeltaToMasterBlendshape(master, delta_blendshape)
            addCorrectiveExpressionToMaster(master, delta_blendshape, blendshape1, blendshape2)
            master = blendshape1 = blendshape2 = corrective_blendshape = deltablendshape = ""
            showSuccessMsg("Corrective blendshape has been connected successfully.")
        else:
            showFailMsg("The corrective blendshape hasn't been created.")

    def restart(*args):
        """
        Restart the whole corrective blendshape creation process.
        """
        global master, blendshape1, blendshape2, corrective_blendshape, delta_blendshape
        master = blendshape1 = blendshape2 = corrective_blendshape = delta_blendshape = ""
        showInfoMsg("Creation process restarted.")

    def showCorrectiveBlendshapeWindow():
        """
        Shows the GUI for the corrective blendshape creator.
        """

        global bsWin, bsLayout, btnCreateCorrectiveBS, btnConnectCorrectiveBS, btnRestart, lblMsgBS
        print('bsWin: {0}'.format(bsWin))

        if (cmds.window(bsWin, q=True, exists=True)):
            cmds.deleteUI(bsWin, window=True)
        cmds.window(bsWin, width=350, title="Corrective BS Creator")
        cmds.columnLayout(bsLayout, adjustableColumn=True, p=bsWin, co=("both", 10), rs=10)
        cmds.separator(p=bsLayout, vis=True)
        cmds.button(btnCreateCorrectiveBS, p=bsLayout,
                    l="1. Create Corrective Blendshape \nSelect the master, blendshape1 and blendshape2 to create the corrective BS.",
                    h=80, command=createCopy)
        cmds.separator(p=bsLayout)

        cmds.button(btnTransferPointBS, p=bsLayout,
                    l="2. Transfer Point Position\nSelect BlendShape then new Corrective Blendshape to transfer point positions.",
                    h=80, command=transferAttributesToCorrective)
        cmds.separator(p=bsLayout)
        cmds.button(btnConnectCorrectiveBS, p=bsLayout, l="3. Connect Blendshape to Master", h=80,
                    command=connectoToMaster)
        cmds.separator(p=bsLayout)

        cmds.separator(p=bsLayout, vis=False)
        cmds.button(btnRestart, p=bsLayout, l="Restart", h=80, command=restart)
        cmds.separator(p=bsLayout)
        cmds.text(lblMsgBS, p=bsLayout, l="Do it 1 - 2 - 3", ww=True)
        cmds.separator(p=bsLayout, vis=True)
        cmds.showWindow()

    showCorrectiveBlendshapeWindow()



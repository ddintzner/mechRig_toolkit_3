"""
    twistjoints.py

    Various twist joints creation functions

    from mechRig_toolkit.utils import twistjoints

    # User prompted twist joint creation on selected joints
    twistjoints.create_twistjoints()

"""

import logging
import sys

logging.basicConfig()
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)

import re

from maya import cmds


def create_twistjoints():
    """User-prompted twist joints

    Usage:
        Select joint chain, first parent then child
    """

    selection = cmds.ls(sl=True)

    if len(selection) != 2:
        LOG.warning('Please select 2 joints.')
        return

    for jnt in selection:
        if not cmds.objectType(jnt, isType="joint"):
            LOG.warning('Please select joints only.')
            return

    parentJnt = selection[0]
    childJnt = selection[1]

    grandParentJnt = cmds.listRelatives(parentJnt, parent=True)

    if grandParentJnt:
        grandParentJnt = grandParentJnt[0]
    else:
        grandParentJnt = None

    twistName = "placeholder"

    print("selection[0] : {0}| selection[1] : {1} ".format(parentJnt, childJnt))

    def set_parent_constraint_weights(constrained_object, target_weights):
        """
        Sets the weights of target objects in a parent constraint.

        Args:
            constrained_object (str): The name of the object with the parent constraint.
            target_weights (dict): A dictionary where keys are target object names
                                 and values are their corresponding weights.
        """
        constraint_nodes = cmds.listConnections(constrained_object, type='parentConstraint')

        if not constraint_nodes:
            print(f"Error: No parent constraint found on '{constrained_object}'.")
            return

        constraint_node = constraint_nodes[0]
        target_objects = cmds.parentConstraint(constraint_node, query=True, targetList=True)

        for target in target_objects:
            if target in target_weights:
                weight_attr = f"{constraint_node}.{target}W{target_objects.index(target)}"
                cmds.setAttr(weight_attr, target_weights[target])
                print(f"Weight for '{target}' set to {target_weights[target]}")
            else:
                print(f"Warning: Weight for '{target}' not found in input, skipping.")

    def twistJoints(twistName, twistJointsTotal):

        # clear the active list
        cmds.select(clear=True)

        # get the first joint properties
        pos = cmds.xform(parentJnt, q=True, ws=True, t=True)
        rot = cmds.xform(parentJnt, q=True, ws=True, ro=True)
        rotationOrder = cmds.xform(parentJnt, q=True, ws=True, roo=True)

        twistJntParentName = '{0}_1_jnt'.format(twistName)
        twistJntParent = cmds.joint(n=twistJntParentName, p=pos, roo=rotationOrder)
        twistOrientConstraint = cmds.orientConstraint(parentJnt, twistJntParent, mo=False)
        cmds.delete(twistOrientConstraint)

        # Freeze the rotation
        cmds.makeIdentity(twistJntParent, apply=True, rotate=True)

        twistJntChildName = '{0}_end_jnt'.format(twistName)
        twistJntChild = cmds.duplicate(twistJntParent, n=twistJntChildName, po=True)

        twistPointConstraint = cmds.pointConstraint(childJnt, twistJntChild)
        cmds.delete(twistPointConstraint)

        # now create the twist joints in between the parent and child

        for index in range(2, twistJointsTotal + 2):
            twistJntName = '{0}_{1}_jnt'.format(twistName, index)
            twistJntNewChild = cmds.duplicate(twistJntParent, n=twistJntName, po=True)
            cmds.select(twistJntName, twistJntParentName)
            cmds.parent()

            # clear the active list
            cmds.select(clear=True)
            twistParentConstraint = cmds.parentConstraint(twistJntParentName, twistJntChildName, twistJntName)

            weightValue = (index - 1) / (twistJointsTotal + 1)
            print("weightValue: {0}".format(weightValue))

            target_weights_dict = {
                twistJntParentName: 1 - weightValue,
                twistJntChildName: weightValue,
            }

            set_parent_constraint_weights(twistJntName, target_weights_dict)
            print(twistJntName)

        # parent the End Twist
        cmds.parent(twistJntChildName, twistJntParentName)

        # create the IK solver
        twistIKName = '{0}_twist_ikh'.format(twistName)
        twistIK = cmds.ikHandle(n=twistIKName, sj=twistJntParentName, ee=twistJntChildName, sol='ikSCsolver')

        # twist effector - rename
        twistIKEffector = cmds.ikHandle(twistIKName, query=True, endEffector=True)
        twistIKEffectorName = '{0}_twist_eff'.format(twistName)
        cmds.rename(twistIKEffector, twistIKEffectorName)
        cmds.select(clear=True)

        # parent twist joints and ikh
        if (grandParentJnt != None):
            cmds.parent(twistJntParent, grandParentJnt)
            cmds.parent(twistIKName, grandParentJnt)

        # point constraint IkHandle to elbow/knee
        cmds.select(clear=True)
        twistIKPointConstraint = cmds.pointConstraint(childJnt, twistIKName, mo=False)

        # orient constraint twistEnd to parentJnt and point constraint twistEnd to childJnt
        cmds.select(clear=True)
        twistEndOrientConstraint = cmds.orientConstraint(parentJnt, twistJntChildName, mo=False)


    class MR_Window(object):

        # constructor
        def __init__(self):

            self.window = "MR_Window"
            self.title = "Twist Joint Creator"
            self.size = (400, 150)

            parentJntName = "";

            try:
                parentJntSplit = parentJnt.split("_")
                print("parentJntSplit: {0}".format(parentJntSplit[1]))

                parentJntName = "{0}_{1}_twist".format(parentJntSplit[0], parentJntSplit[1])

                print(parentJntName)

            except:
                print("An exception occurred")

            # close old window is open
            if cmds.window(self.window, exists=True):
                cmds.deleteUI(self.window, window=True)

            # create new window
            self.window = cmds.window(self.window, title=self.title, widthHeight=self.size)

            cmds.columnLayout(adjustableColumn=True)

            cmds.text(self.title)
            cmds.separator(height=20)

            self.twistName = cmds.textFieldGrp(label='Twist Joint Name:', text=parentJntName)
            self.twistJntsAmount = cmds.textFieldGrp(label='Amount of Twist Joints:', text=2)
            cmds.separator(height=20)

            self.twistCreateBtn = cmds.button(label='Create Twist Joints', command=self.createTwist)

            cmds.separator(height=20)

            # display new window
            cmds.showWindow()

        def createTwist(self, *args):

            twistName = cmds.textFieldGrp(self.twistName, query=True, text=True)
            twistJntsAmount = cmds.textFieldGrp(self.twistJntsAmount, query=True, text=True)
            cmds.deleteUI(self.window)

            twistJoints(twistName, int(twistJntsAmount.strip()))

    createTwistWindow = MR_Window()

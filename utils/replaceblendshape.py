"""
    replaceblendshape.py

    Swap in a new blendshape geo - delete the old one
    The new blendshape will be wired into, be renamed, moved and placed in the same hierarchy.

    from mechRig_toolkit.utils import replaceblendshape

    # User prompted twist joint creation on selected joints
    replaceblendshape.replace_blendshape_geo()

"""

import maya.cmds as cmds
from functools import partial
import logging

logging.basicConfig()
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)


def replace_blendshape_geo():



    # pass in the old shape, blendshape, new shape
    def get_connected_attributes(new_shape, old_shape, blend_shape):
        """
        Retrieves the attributes that connect two specified Maya nodes.

        Args:
            new_shape (str): The name of the shape we want to use.
            old_shape (str): The name of the shape we want to replace.
            blend_shape (str): The name of the blendshape.

        Returns:
            list: A list of tuples, where each tuple contains the source attribute
                  and the destination attribute involved in a connection between
                  the two nodes. Returns an empty list if no direct connections
                  are found.
        """
        connections = []


        # Get all connections from node1, including plugs (attributes)
        old_shape_connections = cmds.listConnections(old_shape, s=True, d=True, p=True)

        if old_shape_connections:

            for conn_plug in old_shape_connections:
                # Check if the connected plug belongs to node2

                if blend_shape in conn_plug:

                    # Use listConnections with the 'connections' flag to get both ends of the connection
                    full_connection = cmds.listConnections(conn_plug, s=True, d=True, p=True, c=True)

                    # break connection
                    cmds.disconnectAttr(full_connection[1], full_connection[0])

                    # connect new attr
                    cmds.connectAttr('{0}.worldMesh'.format(new_shape), full_connection[0])

                    if full_connection and len(full_connection) == 2:
                        # The first element is the destination, the second is the source
                        dest_attr = full_connection[0]
                        source_attr = full_connection[1]

                        # Ensure the attributes belong to the correct nodes
                        if source_attr.startswith(old_shape) and dest_attr.startswith(blend_shape):
                            connections.append((source_attr, dest_attr))
                        elif source_attr.startswith(blend_shape) and dest_attr.startswith(old_shape):
                            connections.append((source_attr, dest_attr))
        return connections





    def list_blendshape_connections_for_selection(obj):
        """
            Lists the blendshape nodes and their target connections for the selected objects.
        """

        blendshapenodes = []

        shape_nodes = cmds.listRelatives(obj, shapes=True, fullPath=True)
        print("shape_nodes: {0}".format(shape_nodes))
        connections = cmds.listConnections(shape_nodes)

        for connection in connections:
            node_type = cmds.nodeType(connection)
            print("connection: {0} is a {1}".format(connection, node_type))

            if node_type == "blendShape":
                blendshapenodes.append(connection)

        return blendshapenodes

    selection = cmds.ls(selection=True)

    if len(selection) != 2:
        LOG.warning('Please select 2 geos. 1st the new and 2nd the one to replace')
        return

    for mesh in selection:

        print("objectType {0} : {1}".format(mesh, cmds.objectType(mesh)))

        if not cmds.objectType(mesh, isType="transform"):
            LOG.warning('Please select geo only.')
            return

    # get the blendshapes found in the selection
    blendshapes = list_blendshape_connections_for_selection(selection[1])
    print("blendshapes found: {0}".format(blendshapes))


    if len(blendshapes) == 0:
        LOG.warning('No blendshape connections are found in selection.')
        return

    class MR_Window(object):

        # constructor
        def __init__(self):

            self.window = "Replace_BlendShape_Geo"
            self.selected_blendshape = blendshapes[0]

            # close old window is open
            if cmds.window(self.window, exists=True):
                cmds.deleteUI(self.window, window=True)

            # create new window
            window = cmds.window(self.window, title="Replace BlendShape Geo", widthHeight=(600, 250))
            form = cmds.formLayout(numberOfDivisions=100)  # Define 100 divisions for percentage-based positioning

            main_title = cmds.text(label="Replace Out Blendshape Geo", font="boldLabelFont")

            label_newblendshapeGeo = cmds.text(label="New Blendshape Geo: ")
            self.field_newblendshapeGeo = cmds.textField(text=selection[0], w=300, editable=False)

            label_oldblendshapeGeo = cmds.text(label="Old Blendshape Geo: ")
            self.field_oldblendshapeGeo = cmds.textField(text=selection[1], w=300, editable=False)

            self.menu_blendshapes = cmds.optionMenu(label="", changeCommand=self.menu_blendshapes_ui)
            label_blendshapes = cmds.text(label="Targeted BlendShape: ")

            self.submit_button = cmds.button(label="Replace BlendShape Geo and Delete", command=self.change_shape)

            for shape in blendshapes:
                cmds.menuItem(label=shape)

            form_layout = cmds.formLayout(form, edit=True,
                                          attachForm=[(main_title, 'top', 10), (main_title, 'left', 10),
                                                      (label_newblendshapeGeo, 'top', 50),
                                                      (label_newblendshapeGeo, 'left', 10),
                                                      (self.field_newblendshapeGeo, 'top', 47),
                                                      (self.field_newblendshapeGeo, 'left', 60),

                                                      (label_oldblendshapeGeo, 'top', 80),
                                                      (label_oldblendshapeGeo, 'left', 10),
                                                      (self.field_oldblendshapeGeo, 'top', 77),
                                                      (self.field_oldblendshapeGeo, 'left', 60),

                                                      (label_blendshapes, 'top', 110),
                                                      (label_blendshapes, 'left', 10),
                                                      (self.menu_blendshapes, 'top', 110),
                                                      (self.menu_blendshapes, 'left', 60),

                                                      (self.submit_button, 'bottom', 10),
                                                      (self.submit_button, 'right', 10)
                                                      ],

                                          attachPosition=[(main_title, 'left', 10, 0),
                                                          (label_newblendshapeGeo, 'right', 5, 20),
                                                          (self.field_newblendshapeGeo, 'left', 5, 24),
                                                          (label_oldblendshapeGeo, 'right', 5, 20),
                                                          (self.field_oldblendshapeGeo, 'left', 5, 24),
                                                          (label_blendshapes, 'right', 5, 20),
                                                          (self.menu_blendshapes, 'left', 5, 24),
                                                          (self.submit_button, 'left', 10, 0)

                                                          ])

            # display new window
            cmds.showWindow()

        def menu_blendshapes_ui(self, *args):

            #args[0] is the active item in the memu
            self.selected_blendshape = args[0]

            LOG.info("selected_blendshape: {0}".format( self.selected_blendshape))


        def change_shape(self, *args):

            updated_name = "{0}".format(selection[0])
            replace_name = "{0}".format(selection[1])

            shapeNodeUpdated = cmds.listRelatives(selection[0], shapes=True, fullPath=True)[0]
            shapeNodeReplace = cmds.listRelatives(selection[1], shapes=True, fullPath=True)[0]

            cmds.select(clear=True)
            cmds.select(shapeNodeUpdated, shapeNodeReplace,  self.selected_blendshape, add=True)  # Adds multiple objects

            LOG.info('Selected Blendshape on Change: {0}'.format( self.selected_blendshape))

            selected_objects = cmds.ls(selection=True)

            # get the shape object from new blendshape, 2nd blendshape shape to replace, and blendshape
            connected_attributes = get_connected_attributes(selected_objects[0], selected_objects[1],
                                                            selected_objects[2])

            # after we have connected the new shape to the bs we want to delete the old one
            cmds.select(clear=True)
            parent = cmds.listRelatives(replace_name, parent=True, fullPath=True)

            if parent:
                # parent the new blendshape
                cmds.parent(updated_name, parent)
                temp_constraint = cmds.parentConstraint(replace_name, updated_name, maintainOffset=False)
                cmds.delete(temp_constraint)

                # move and delete old geo
                cmds.delete(replace_name)
                cmds.rename(updated_name, replace_name)
                LOG.info('Blendshapes have been updated.')

            cmds.deleteUI(self.window)

    replace_blendshape_window = MR_Window()


replace_blendshape_geo()

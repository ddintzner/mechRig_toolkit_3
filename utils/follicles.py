"""
    follicles.py

    Various follicle creation functions

    from mechRig_toolkit.utils import follicles

    # User prompted follicle creation on selected NURBS surface
    follicles.create_follicles_along_selected_surface()

"""

import logging

logging.basicConfig()
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)

import re

from maya import cmds


def create_follicles_along_selected_surface():
    """User-prompted follicle creation along surface

    Usage:
        Select a NURBS surface and run, specify number of follicles create and hit OK
    """
    selection = cmds.ls(selection=True)

    print("create_follicles_along_selected_surface called: ")

    if selection:
        try:
            # Check that selection is a nurbs surface
            surf_shp = cmds.listRelatives(selection[0], shapes=True)[0]
            surf_name = selection[0]

            if 'nurbsSurface' in cmds.nodeType(surf_shp):

                # Auto-determine direction
                direction = 'u'
                spans_u = cmds.getAttr('{}.spansU'.format(surf_shp))
                spans_v = cmds.getAttr('{}.spansV'.format(surf_shp))

                if spans_v > spans_u:
                    direction = 'v'

                default_follicles = spans_v if spans_v > spans_u else spans_u

                class ButtonWin(object):

                    def __init__(self):
                        self.product = ""
                        # check to see if window exists
                        if cmds.window("OpenFileUI", exists=True):
                            cmds.deleteUI("OpenFileUI")

                        # create our window
                        self.win = cmds.window("Number of follicles", title="Number of follicles", w=200, h=200, mnb=False, mxb=False,
                                               sizeable=True)
                        self.layout = cmds.columnLayout(parent=self.win, columnAttach=('both', 20), columnWidth=250)

                        # create projects option menu
                        cmds.separator(h=15)
                        cmds.text(label='Enter number of follicles', align='left')

                        cmds.separator(h=15)
                        self.xAmount = cmds.textField(w=150, text=default_follicles)

                        cmds.rowColumnLayout(numberOfRows=2, rowHeight=[(1, 50), (3, 30)])

                        # cmds.checkBox( label='follicles spaced to ends' )
                        self.xAxis = cmds.checkBox(label='follicles spaced to ends')

                        cmds.button(label="OK", width=25, command=self.openFile)
                        cmds.separator(w=25)
                        cmds.button(label='Cancel', width=90,
                                    command=('cmds.deleteUI(\"' + self.win + '\", window=True)'))

                        cmds.showWindow()

                    def openFile(self, *args):
                        spacedFolliclesToEnds = cmds.checkBox(self.xAxis, q=True, v=True)
                        num_follicles = cmds.textField(self.xAmount, q=True, text=True)

                        print("follicles with {1} follicles that are spaced to the ends: {0} ".format(
                            spacedFolliclesToEnds, num_follicles))

                        create_follicles_along_surface(selection[0], int(num_follicles), direction=direction,
                                                       create_joints=True, spaced_to_end=spacedFolliclesToEnds)
                        LOG.info('Successfully created {} follicles on {} in {} direction.'.format(selection[0],
                                                                                                   num_follicles,
                                                                                                   direction))

                        cmds.deleteUI(self.win, window=True)

                f = ButtonWin()




        except:
            LOG.error('Unable to create follicles along surface')
            raise


def create_follicle_at_surface_points():
    """Select surface point on NURBS surface, a follicle node will be created at that location

    Usage:
        RMB click over NURBS surface and select "Surface Point".  Select point on surface and run
        create_follicle_at_surface_points()
    """
    selection = cmds.ls(selection=True, flatten=True)
    if selection:
        fol_return = list()
        for sp in selection:
            if '.uv' in sp:
                LOG.info('Working on {}'.format(sp))
                # Get surface and uv values
                surf = sp.split('.')[0]
                surf_shp = cmds.listRelatives(surf, shapes=True)[0]
                uv_val = re.findall(r"\[[^\]]*\]", sp)
                u_val = float(uv_val[0][1:-1])
                v_val = float(uv_val[1][1:-1])

                # Create follicle node
                fol = cmds.createNode('follicle')
                fol_tfm = cmds.listRelatives(fol, parent=True)[0]

                # Make connections
                cmds.connectAttr('{}.worldMatrix[0]'.format(surf_shp), '{}.inputWorldMatrix'.format(fol))
                cmds.connectAttr('{}.local'.format(surf_shp), '{}.inputSurface'.format(fol))

                # Set paramU/V value on follicle shape
                cmds.setAttr('{}.parameterU'.format(fol), u_val)
                cmds.setAttr('{}.parameterV'.format(fol), v_val)

                # Connect follicle output to follicle transform
                cmds.connectAttr('{}.outTranslate'.format(fol), '{}.translate'.format(fol_tfm))
                cmds.connectAttr('{}.outRotate'.format(fol), '{}.rotate'.format(fol_tfm))

                fol_return.append(fol_tfm)

            else:
                LOG.error('{} is not a surface point'.format(sp))
                return
        return fol_return


def create_follicles_along_surface(surface_name, number_of_follicles, direction="u", create_joints=True, spaced_to_end=False):
    """Utility to create specified number follicles evenly spaced along one direction of surface

    create_follicles_along_surface('cn_cable_srf1', 35, direction="u", create_joints=True)
    """
    if cmds.objExists(surface_name):
        surf_shp = cmds.listRelatives(surface_name, shapes=True)[0]

        counter = 0.0

        param_val = 0.0
        spacing_val = 1.0 / float(number_of_follicles - 1)

        if not spaced_to_end:
            spacing_val = 1.0 / float(number_of_follicles )
            param_val = spacing_val / 2.0

        fol_tfms = list()

        while counter < number_of_follicles:

            # Create follicles
            fol = cmds.createNode('follicle')
            fol_tfm = cmds.listRelatives(fol, parent=True)[0]
            fol_tfms.append(fol_tfm)

            print(surface_name)

            suffix_index = surface_name.rfind('_')

            x = 'rt_coatElbowRibbonBase_geo'


            if surface_name[len(surface_name) - 4] == '_':
                surface_name = surface_name.split("_", 1)[0]

            if create_joints:
                joint_name = '{0}_follicle{1}_jnt'.format( surface_name, int(counter))
                fol_jnt = cmds.joint(rad=0.5, n=joint_name)

            # Connect surface and follicle
            cmds.connectAttr('{}.worldMatrix[0]'.format(surf_shp), '{}.inputWorldMatrix'.format(fol))
            cmds.connectAttr('{}.local'.format(surf_shp), '{}.inputSurface'.format(fol))

            # Connect follicle output to follicle transform
            cmds.connectAttr('{}.outTranslate'.format(fol), '{}.translate'.format(fol_tfm))
            cmds.connectAttr('{}.outRotate'.format(fol), '{}.rotate'.format(fol_tfm))

            # Set paramU/V value on follicle shape
            if direction is 'u':
                cmds.setAttr('{}.parameterU'.format(fol), param_val)
                cmds.setAttr('{}.parameterV'.format(fol), .5)
            else:
                cmds.setAttr('{}.parameterU'.format(fol), .5)
                cmds.setAttr('{}.parameterV'.format(fol), param_val)

            # Increment values for next follicle
            param_val = param_val + spacing_val
            counter += 1

        fol_grp = cmds.createNode('transform', name='{}_follicle_grp'.format(surface_name))
        cmds.parent(fol_tfms, fol_grp)

        return True
    else:
        LOG.error('{} does not exist, cannot create follicles')
        return


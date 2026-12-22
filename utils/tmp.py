

[u'rt_frontFoot_IK_jnt',
 u'effector15',
 u'rt_frontAnkleLower_IK_jnt',
 u'rt_frontAnkle_IK_jnt',
 u'effector14',
 u'rt_frontLegLowerExtender_IK_jnt',
 u'rt_frontLegLowerExtender_IK_grp',
 u'rt_frontLegLower_IK_jnt',
 u'rt_frontLegUpperExtender_IK_jnt',
 u'rt_frontLegUpperExtender_IK_grp']


[
    u'rt_frontLegUpper_IK_jnt',  #0
    u'rt_frontLegUpperExtender_IK_grp', #1   -- 1st Set
    u'rt_frontLegUpperExtender_IK_jnt',  #2
    u'rt_frontLegLower_IK_jnt',  #3
    u'rt_frontLegLowerExtender_IK_grp', #4  -- 2nd Set
    u'rt_frontLegLowerExtender_IK_jnt', #5
    u'rt_frontAnkle_IK_jnt', #6
    u'rt_frontAnkleLower_IK_jnt',  #7
    u'rt_frontFoot_IK_jnt'  #8
]

def add_softIK_Orbit(ik_handle, ik_ctl, base_name, prefix):
    """Adds softIK to ikHandle to help avoid "popping" behavior as
    joint chain straightens.

    Note:  This method effectively moves the IK end effector's pivot
    as the length between the first ik joint and the anim control increases
    towards fully straightened

    Args:
        ik_handle:  IK handle that the soft ik effect will be added
        ik_ctl:  The anim control the ik_handle is constrained to
        base_name:  Base naming convention that will be used for newly created nodes
        prefix: start name of joints and groups used in the rig

    Example:
        add_softIK( 'ikHandle2', 'ik_ctl', 'lf_arm', 'lf_front')
    """
    LOG.debug('add_softIK_Orbit')

    if cmds.objExists(ik_handle):
        # Get end effector node from ik_handle
        end_effector = cmds.listConnections('{}.endEffector'.format(ik_handle))[0]

        # Get list of joints controlled by ik_handle
        ik_joints = cmds.ikHandle(ik_handle, q=True, jointList=True)
        ik_joints = ['joint1A', 'joint1B', 'joint2', 'joint3']

        ik_joints = [
            '{0}LegUpper_IK_jnt'.format(prefix),  # 0
            '{0}LegUpperExtender_IK_grp'.format(prefix),  # 1   -- 1st Set
            '{0}LegUpperExtender_IK_jnt'.format(prefix),  # 2
            '{0}LegLower_IK_jnt'.format(prefix),  # 3
            '{0}LegLowerExtender_IK_grp'.format(prefix),  # 4  -- 2nd Set
            '{0}LegLowerExtender_IK_jnt'.format(prefix),  # 5
            '{0}Ankle_IK_jnt'.format(prefix),  # 6
            '{0}AnkleLower_IK_jnt'.format(prefix),  # 7
            '{0}Foot_IK_jnt'.format(prefix),  # 8
        ]

        ## add: lf_frontLegLowerExtender_IK_grp, lf_frontLegLowerExtender_IK_jnt, lf_frontAnkle_IK_jnt

        LOG.debug('ik_joints len : {0}'.format(ik_joints))

        counter = 0
        for jnt in ik_joints:
            LOG.debug('ik_joints {0} : {1}'.format(counter, jnt))
            counter += 1

        ''' 

        if len(ik_joints) != number_of_joints:
            LOG.error('IK handle does not control enough joints, make sure this is a two bone IK setup')
        else:
            ik_joints.append(cmds.listRelatives(ik_joints[1], children=True, type='joint')[0])
        LOG.debug('IK joint list: {}'.format(ik_joints))
        '''

        # Find the first joints aim axis (primary axis), handle if axis is negative as well
        aim_axis = get_aim_axis(ik_joints[0])
        aim_axis = aim_axis.capitalize()
        LOG.debug('IK joint aim axis: {}'.format(aim_axis))

        neg_axis = False
        if '-' in aim_axis:
            neg_axis = True
            aim_axis = aim_axis.replace('-', '')
            aim_axis = aim_axis.capitalize()

        # Get abs ik mid and tip joints translate values to find that bones length
        mid_trans_axis_val = abs(cmds.getAttr('{}.translate{}'.format(ik_joints[1], aim_axis))) + abs(cmds.getAttr('{}.translate{}'.format(ik_joints[2], aim_axis))) + abs(cmds.getAttr('{}.translate{}'.format(ik_joints[3], aim_axis)))
        tip_trans_axis_val = 0.0


        for i in range(4, 7, 1):
            tip_trans_axis_val += abs(cmds.getAttr('{}.translate{}'.format(ik_joints[i], aim_axis)))

        # tip_trans_axis_val = abs(cmds.getAttr('{}.translate{}'.format(ik_joints[6], aim_axis)))

        print('tip_trans_axis_val: {}'.format(tip_trans_axis_val))
        print('lf_frontAnkle_IK_jnt: {}'.format(abs(cmds.getAttr('{}.translate{}'.format(ik_joints[6], aim_axis)))))

        chain_length = mid_trans_axis_val + tip_trans_axis_val

        LOG.debug('UPDATE chain_length: {}'.format(chain_length))


        # Create distance setup to track distance from start joint to controller
        start_pos_tfm = cmds.createNode('transform', name='{}_startPos_tfm'.format(base_name))
        end_pos_tfm = cmds.createNode('transform', name='{}_endPos_tfm'.format(base_name))
        cmds.pointConstraint(ik_joints[0], start_pos_tfm)
        cmds.pointConstraint(ik_ctl, end_pos_tfm)
        dist_node = cmds.createNode('distanceBetween', name='{}_softIk_distance'.format(base_name))
        cmds.connectAttr('{}.translate'.format(start_pos_tfm), '{}.point1'.format(dist_node))
        cmds.connectAttr('{}.translate'.format(end_pos_tfm), '{}.point2'.format(dist_node))


        # Add softIK attrs to control - do attr names make sense here?
        add_attribute_separator(ik_ctl, '___')
        cmds.addAttr(ik_ctl, ln='soft_value', at="double", min=0.001, max=2, dv=0.001, k=True, hidden=False)
        cmds.addAttr(ik_ctl, ln='dist_value', at="double", dv=0, k=True, hidden=False)
        cmds.addAttr(ik_ctl, ln='softIk', at="double", min=0, max=20, dv=0, k=True)
        cmds.connectAttr('{}.distance'.format(dist_node), '{}.dist_value'.format(ik_ctl))

        soft_remap = cmds.createNode('remapValue', n='{}_soft_remapValue'.format(base_name))
        cmds.setAttr('{}.inputMin'.format(soft_remap), 0)
        cmds.setAttr('{}.inputMax'.format(soft_remap), 20)
        cmds.setAttr('{}.outputMin'.format(soft_remap), 0.001)
        cmds.setAttr('{}.outputMax'.format(soft_remap), 2)
        cmds.connectAttr('{}.softIk'.format(ik_ctl), '{}.inputValue'.format(soft_remap))
        cmds.connectAttr('{}.outValue'.format(soft_remap), '{}.soft_value'.format(ik_ctl))

        # ==========
        # Add Utility nodes

        # Plus Minus Average nodes
        len_minus_soft_pma = cmds.createNode('plusMinusAverage', n='{}_len_minus_soft_pma'.format(base_name))  # lspma
        chaindist_minus_lenminussoft_pma = cmds.createNode('plusMinusAverage',
                                                           n='{}_chaindist_minus_lenminussoft_pma'.format(
                                                               base_name))  # dslspma
        one_minus_pow = cmds.createNode('plusMinusAverage', n='{}_one_minus_pow_pma'.format(base_name))  # opwpma
        plus_len_minus_soft_pma = cmds.createNode('plusMinusAverage',
                                                  n='{}_plus_len_minus_soft_pma'.format(base_name))  # plpma
        chain_dist_diff_pma = cmds.createNode('plusMinusAverage', n='{}_chain_dist_diff_pma'.format(base_name))  # ddpma
        default_position_pma = cmds.createNode('plusMinusAverage', n='{}_default_pos_pma'.format(base_name))  # dppma

        # Multiply Divide nodes
        nxm_mdn = cmds.createNode('multiplyDivide', n='{}_negate_x_minus_mdn'.format(base_name))
        ds_mdn = cmds.createNode('multiplyDivide', n='{}_divBy_soft_mdn'.format(base_name))
        pow_mdn = cmds.createNode('multiplyDivide', n='{}_pow_mdn'.format(base_name))
        ts_mdn = cmds.createNode('multiplyDivide', n='{}_times_soft_mdn'.format(base_name))

        # Add Double Linear nodes
        ee_adl = cmds.createNode('addDoubleLinear', n='{}_endeffector_adl'.format(base_name))

        # Orbit's additional nodes
        ## add: lf_frontLegLowerExtender_IK_grp, lf_frontLegLowerExtender_IK_jnt, lf_frontAnkle_IK_jnt
        lower_leg_length_pma = cmds.createNode('plusMinusAverage', n='{}Leg_len_plus'.format(base_name))

        ## subtract: lower_leg_length_pma - lf_frontAnkle_IK_jnt
        lower_leg_length_minus_foot_pma = cmds.createNode('plusMinusAverage', n='{}_nofoot_len_minus'.format(base_name))

        ## subtract:  ee_adl - lower_leg_length_minus_foot_pma
        lower_leg_length_minus_footOffset_pma = cmds.createNode('plusMinusAverage', n='{}_footOffset_len_minus'.format(base_name))

        # Condition node
        len_minus_soft_cond = cmds.createNode('condition', n='{}_len_minus_soft_cdn'.format(base_name))

        if neg_axis:
            neg_mdl = cmds.createNode('multDoubleLinear', n='{}_negative_mdl'.format(base_name))
            cmds.setAttr('{}.input2'.format(neg_mdl), -1.0)

        # ==========
        # Set Utility node values
        cmds.setAttr('{}.operation'.format(len_minus_soft_pma), 2)
        cmds.setAttr('{}.operation'.format(chaindist_minus_lenminussoft_pma), 2)
        cmds.setAttr('{}.operation'.format(nxm_mdn), 1)
        cmds.setAttr('{}.operation'.format(ds_mdn), 2)
        cmds.setAttr('{}.operation'.format(pow_mdn), 3)
        cmds.setAttr('{}.operation'.format(one_minus_pow), 2)
        cmds.setAttr('{}.operation'.format(ts_mdn), 1)
        cmds.setAttr('{}.operation'.format(plus_len_minus_soft_pma), 1)
        cmds.setAttr('{}.operation'.format(len_minus_soft_cond), 5)
        cmds.setAttr('{}.operation'.format(chain_dist_diff_pma), 2)
        cmds.setAttr('{}.operation'.format(default_position_pma), 2)

        # ==========
        # Connect Utility nodes
        cmds.setAttr('{}.input1D[0]'.format(len_minus_soft_pma), chain_length)
        cmds.connectAttr('{}.soft_value'.format(ik_ctl), '{}.input1D[1]'.format(len_minus_soft_pma))
        cmds.connectAttr('{}.distance'.format(dist_node), '{}.input1D[0]'.format(chaindist_minus_lenminussoft_pma))
        cmds.connectAttr('{}.output1D'.format(len_minus_soft_pma),
                         '{}.input1D[1]'.format(chaindist_minus_lenminussoft_pma))
        cmds.connectAttr('{}.output1D'.format(chaindist_minus_lenminussoft_pma), '{}.input1X'.format(nxm_mdn))
        cmds.setAttr('{}.input2X'.format(nxm_mdn), -1)
        cmds.connectAttr('{}.outputX'.format(nxm_mdn), '{}.input1X'.format(ds_mdn))
        cmds.connectAttr('{}.soft_value'.format(ik_ctl), '{}.input2X'.format(ds_mdn))
        cmds.setAttr('{}.input1X'.format(pow_mdn), 2.718281828)
        cmds.connectAttr('{}.outputX'.format(ds_mdn), '{}.input2X'.format(pow_mdn))
        cmds.setAttr('{}.input1D[0]'.format(one_minus_pow), 1)
        cmds.connectAttr('{}.outputX'.format(pow_mdn), '{}.input1D[1]'.format(one_minus_pow))
        cmds.connectAttr('{}.output1D'.format(one_minus_pow), '{}.input1X'.format(ts_mdn))
        cmds.connectAttr('{}.soft_value'.format(ik_ctl), '{}.input2X'.format(ts_mdn))
        cmds.connectAttr('{}.outputX'.format(ts_mdn), '{}.input1D[0]'.format(plus_len_minus_soft_pma))
        cmds.connectAttr('{}.output1D'.format(len_minus_soft_pma), '{}.input1D[1]'.format(plus_len_minus_soft_pma))
        cmds.connectAttr('{}.output1D'.format(len_minus_soft_pma), '{}.firstTerm'.format(len_minus_soft_cond))
        cmds.connectAttr('{}.distance'.format(dist_node), '{}.secondTerm'.format(len_minus_soft_cond))
        cmds.connectAttr('{}.distance'.format(dist_node), '{}.colorIfFalseR'.format(len_minus_soft_cond))
        cmds.connectAttr('{}.output1D'.format(plus_len_minus_soft_pma), '{}.colorIfTrueR'.format(len_minus_soft_cond))
        cmds.connectAttr('{}.outColorR'.format(len_minus_soft_cond), '{}.input1D[0]'.format(chain_dist_diff_pma))
        cmds.connectAttr('{}.distance'.format(dist_node), '{}.input1D[1]'.format(chain_dist_diff_pma))

        cmds.setAttr('{}.input1D[0]'.format(default_position_pma), 0)
        cmds.connectAttr('{}.output1D'.format(chain_dist_diff_pma), '{}.input1D[1]'.format(default_position_pma))
        cmds.connectAttr('{}.output1D'.format(default_position_pma), '{}.input1'.format(ee_adl))

        # Connect final result to end effector's aim_axis

        cmds.connectAttr('{0}.translateY'.format(ik_joints[4]), '{}.input2D[0].input2Dx'.format(lower_leg_length_pma))
        cmds.connectAttr('{0}.translateY'.format(ik_joints[5]), '{}.input2D[1].input2Dx'.format(lower_leg_length_pma))
        cmds.connectAttr('{0}.translateY'.format(ik_joints[6]), '{}.input2D[2].input2Dx'.format(lower_leg_length_pma))



        cmds.setAttr('{0}.operation'.format(lower_leg_length_minus_foot_pma), 2)  # set to subtract
        cmds.connectAttr('{0}.output2Dx'.format(lower_leg_length_pma),
                         '{0}.input2D[0].input2Dx'.format(lower_leg_length_minus_foot_pma))
        cmds.connectAttr('{0}.translateY'.format(ik_joints[6]),
                         '{0}.input2D[1].input2Dx'.format(lower_leg_length_minus_foot_pma))

        cmds.setAttr('{0}.operation'.format(lower_leg_length_minus_footOffset_pma), 2)  # set to subtract
        cmds.connectAttr('{}.input2'.format(ee_adl), '{0}.output2Dx'.format(lower_leg_length_pma ))



        cmds.connectAttr('{}.output'.format(ee_adl),
                         '{0}.input2D[0].input2Dx'.format(lower_leg_length_minus_footOffset_pma))
        cmds.connectAttr('{0}.output2Dx'.format(lower_leg_length_minus_foot_pma),
                         '{0}.input2D[1].input2Dx'.format(lower_leg_length_minus_footOffset_pma))


        ee_connected = cmds.listConnections('{}.translate{}'.format(end_effector, aim_axis), source=True, destination=False, plugs=True)

        print('ee_connected: {0}'.format(ee_connected))

        if ee_connected:
            cmds.disconnectAttr(ee_connected[0], '{}.translate{}'.format(end_effector, aim_axis))

        if neg_axis:

            print('neg_axis')
            neg_mdn = cmds.createNode('multiplyDivide', n='{}_neg_mdn'.format(base_name))
            cmds.connectAttr('{}.output2Dx'.format(lower_leg_length_minus_footOffset_pma), '{}.input1X'.format(neg_mdn))
            cmds.setAttr('{}.input2X'.format(neg_mdn), -1)
            cmds.connectAttr('{}.outputX'.format(neg_mdn), '{}.translate{}'.format(end_effector, aim_axis))

        else:
            print('not neg_axis')
            print('{}.output'.format(ee_adl))
            print('{}.translate{}'.format(end_effector, aim_axis))

            cmds.connectAttr('{}.output2Dx'.format(lower_leg_length_minus_footOffset_pma), '{}.translate{}'.format(end_effector, aim_axis))

        cmds.parent(start_pos_tfm, end_pos_tfm, ik_ctl)
        cmds.select(ik_ctl)

        return ik_ctl

    else:
        LOG.error('IK handle {} does not exist in scene'.format(ik_handle))

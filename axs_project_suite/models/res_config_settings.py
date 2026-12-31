from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    group_axps_checklist = fields.Boolean('Checklists', implied_group='axs_project_suite.group_axps_checklist')
    group_axps_timer = fields.Boolean('Task Timer', implied_group='axs_project_suite.group_axps_timer')
    group_axps_document = fields.Boolean('Documents', implied_group='axs_project_suite.group_axps_document')
    group_axps_team = fields.Boolean('Project Teams', implied_group='axs_project_suite.group_axps_team')
    group_axps_category = fields.Boolean('Project Categories', implied_group='axs_project_suite.group_axps_category')
    group_axps_priority = fields.Boolean('Project Priority', implied_group='axs_project_suite.group_axps_priority')
    group_axps_custom_fields = fields.Boolean('Custom Task Fields',
                                              implied_group='axs_project_suite.group_axps_custom_fields')

    axps_overdue_days = fields.Integer(related='company_id.axps_overdue_days', readonly=False)
    axps_overdue_digest = fields.Boolean(related='company_id.axps_overdue_digest', readonly=False)
    axps_start_notice_days = fields.Integer(related='company_id.axps_start_notice_days', readonly=False)
    axps_doc_notice_days = fields.Integer(related='company_id.axps_doc_notice_days', readonly=False)
    axps_block_parent_close = fields.Boolean(related='company_id.axps_block_parent_close', readonly=False)
    axps_close_subtasks = fields.Boolean(related='company_id.axps_close_subtasks', readonly=False)
    axps_auto_assign_mode = fields.Selection(related='company_id.axps_auto_assign_mode', readonly=False)
    axps_timer_rounding = fields.Integer(related='company_id.axps_timer_rounding', readonly=False)
    axps_timer_minimum = fields.Integer(related='company_id.axps_timer_minimum', readonly=False)

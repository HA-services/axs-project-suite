from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    axps_overdue_days = fields.Integer('Overdue After (days)', default=0,
                                       help='Days after the deadline before a task counts as overdue.')
    axps_overdue_digest = fields.Boolean('One Overdue Email per User', default=True)
    axps_start_notice_days = fields.Integer('Start Reminder (days before)', default=1)
    axps_doc_notice_days = fields.Integer('Document Reminder (days before expiry)', default=7)
    axps_block_parent_close = fields.Boolean('Block Closing With Open Subtasks', default=True)
    axps_close_subtasks = fields.Boolean('Cancel Subtasks With Their Task', default=True)
    axps_auto_assign_mode = fields.Selection([('add', 'Add to the assignees'), ('replace', 'Replace the assignees')],
                                             'Auto Assignment', default='add')
    axps_timer_rounding = fields.Integer('Round Timer To (minutes)', default=0)
    axps_timer_minimum = fields.Integer('Minimum Timer Duration (minutes)', default=1)

    @api.constrains('axps_overdue_days', 'axps_start_notice_days', 'axps_doc_notice_days', 'axps_timer_rounding',
                    'axps_timer_minimum')
    def _check_axps_values(self):
        for company in self:
            values = [company.axps_overdue_days, company.axps_start_notice_days, company.axps_doc_notice_days,
                      company.axps_timer_rounding, company.axps_timer_minimum]
            if any(v < 0 for v in values):
                raise ValidationError(_('Project Suite settings cannot be negative.'))
            if company.axps_timer_rounding > 240:
                raise ValidationError(_('Timer rounding is at most 240 minutes.'))

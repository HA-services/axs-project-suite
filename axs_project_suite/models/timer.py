import math

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class TaskTimer(models.Model):
    _name = 'axps.task.timer'
    _description = 'Task Timer'
    _order = 'start desc, id desc'

    user_id = fields.Many2one('res.users', 'User', required=True, default=lambda self: self.env.user, index=True)
    task_id = fields.Many2one('project.task', 'Task', required=True, ondelete='cascade', index=True)
    project_id = fields.Many2one(related='task_id.project_id', store=True, string='Project')
    company_id = fields.Many2one(related='task_id.company_id', store=True)
    start = fields.Datetime('Started', required=True, default=fields.Datetime.now)
    stop = fields.Datetime('Stopped')
    running = fields.Boolean(compute='_compute_duration', store=True)
    duration = fields.Float('Duration (hours)', compute='_compute_duration', store=True)
    description = fields.Char()
    timesheet_id = fields.Many2one('account.analytic.line', 'Timesheet', readonly=True, ondelete='set null')

    _sql_constraints = [('stop_after_start', 'CHECK(stop IS NULL OR stop >= start)',
                         'A timer cannot stop before it starts.')]

    @api.depends('start', 'stop')
    def _compute_duration(self):
        for timer in self:
            timer.running = not timer.stop
            timer.duration = (timer.stop - timer.start).total_seconds() / 3600 if timer.stop else 0.0

    def _is_manager(self):
        user = self.env.user
        return user.has_group('project.group_project_manager') or user.has_group(
            'hr_timesheet.group_hr_timesheet_approver')

    def write(self, vals):
        if {'start', 'stop', 'user_id'} & set(vals) and not self.env.su and not self._is_manager() \
                and not self.env.context.get('axps_timer_stop'):
            raise AccessError(_('Only project managers and timesheet approvers can change timer times.'))
        return super().write(vals)

    @api.model
    def _running_for(self, user=None):
        return self.search([('user_id', '=', (user or self.env.user).id), ('stop', '=', False)], limit=1)

    @api.model
    def get_running(self):
        """State of the current user's timer, for the systray."""
        enabled = self.env.user.has_group('axs_project_suite.group_axps_timer') and self.env.user.has_group(
            'hr_timesheet.group_hr_timesheet_user')
        timer = self._running_for() if enabled else self.browse()
        if not timer:
            return {'running': False, 'enabled': enabled}
        return {
            'running': True, 'enabled': enabled, 'timer_id': timer.id, 'task_id': timer.task_id.id, 'task': timer.task_id.display_name,
            'project': timer.project_id.display_name or '', 'start': fields.Datetime.to_string(timer.start),
            'now': fields.Datetime.to_string(fields.Datetime.now()),
        }

    def _rounded_hours(self, hours):
        company = self.company_id or self.env.company
        minutes = hours * 60
        if company.axps_timer_rounding:
            minutes = math.ceil(minutes / company.axps_timer_rounding - 1e-9) * company.axps_timer_rounding
        return max(minutes, company.axps_timer_minimum) / 60

    def _stop_and_log(self, description):
        """Stop the timer and record a timesheet line with the (rounded) duration."""
        self.ensure_one()
        if self.stop:
            raise UserError(_('This timer is already stopped.'))
        now = fields.Datetime.now()
        self.with_context(axps_timer_stop=True).write({'stop': now, 'description': description})
        task = self.task_id
        if not task.project_id:
            raise UserError(_('The task needs a project to record time.'))
        employee = self.env['hr.employee'].search([('user_id', '=', self.user_id.id),
                                                   ('company_id', '=', task.company_id.id)], limit=1) or \
            self.env['hr.employee'].search([('user_id', '=', self.user_id.id)], limit=1)
        if not employee:
            raise UserError(_('Link the user to an employee to record timesheets.'))
        line = self.env['account.analytic.line'].create({
            'name': description or task.name, 'project_id': task.project_id.id, 'task_id': task.id,
            'employee_id': employee.id, 'date': fields.Date.context_today(self, now),
            'unit_amount': self._rounded_hours((now - self.start).total_seconds() / 3600),
        })
        self.with_context(axps_timer_stop=True).timesheet_id = line
        return line

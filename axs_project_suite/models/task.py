import base64
import io
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .project import PRIORITIES
from .tools import CLOSED_STATES, count_by, deadline_date, has_state, hours_field, is_closed, open_domain


class ProjectTaskType(models.Model):
    _inherit = 'project.task.type'

    axps_user_ids = fields.Many2many('res.users', 'axps_stage_assign_user_rel', 'stage_id', 'user_id',
                                     'Assign To', domain=[('share', '=', False)],
                                     help='Tasks moved to this stage are assigned to these users.')


class ProjectTask(models.Model):
    _name = 'project.task'
    _inherit = ['project.task', 'axps.checklist.mixin']

    axps_category_id = fields.Many2one(related='project_id.axps_category_id', store=True, string='Category')
    axps_team_id = fields.Many2one(related='project_id.axps_team_id', store=True, string='Team')
    axps_priority = fields.Selection(PRIORITIES, 'Task Priority', default='1', tracking=True, index=True)
    axps_start_date = fields.Date('Start Date', tracking=True)
    axps_start_notified = fields.Boolean('Start Reminder Sent', copy=False)
    axps_is_overdue = fields.Boolean('Overdue', compute='_compute_axps_is_overdue', search='_search_axps_is_overdue')
    axps_overdue_days = fields.Integer('Days Overdue', compute='_compute_axps_is_overdue')
    axps_checklist_ids = fields.One2many('axps.checklist.line', 'task_id', 'Checklist')
    axps_checklist_progress = fields.Float('Checklist Progress', compute='_compute_axps_checklist_progress',
                                           store=True)
    axps_checklist_count = fields.Integer('Checklist Items', compute='_compute_axps_checklist_progress', store=True)
    axps_document_ids = fields.One2many('axps.document', 'task_id', 'Documents')
    axps_document_count = fields.Integer('Document Count', compute='_compute_axps_document_count')
    axps_timer_ids = fields.One2many('axps.task.timer', 'task_id', 'Timers')
    axps_timer_running = fields.Boolean('My Timer Is Running', compute='_compute_axps_timer')
    axps_timer_start = fields.Datetime('My Timer Start', compute='_compute_axps_timer')
    axps_template_line_id = fields.Many2one('axps.task.template.line', 'From Template', readonly=True,
                                            ondelete='set null', copy=False)

    # ------------------------------------------------------------------ computes

    @api.depends('axps_checklist_ids.state')
    def _compute_axps_checklist_progress(self):
        for task in self:
            task.axps_checklist_progress, task.axps_checklist_count = task._axps_progress(task.axps_checklist_ids)

    def _compute_axps_document_count(self):
        counts = count_by(self.env['axps.document'], [('task_id', 'in', self.ids)], 'task_id')
        for task in self:
            task.axps_document_count = counts.get(task.id, 0)

    @api.depends_context('uid')
    def _compute_axps_timer(self):
        timers = self.env['axps.task.timer'].search([('task_id', 'in', self.ids), ('user_id', '=', self.env.uid),
                                                     ('stop', '=', False)])
        running = {t.task_id.id: t for t in timers}
        for task in self:
            timer = running.get(task.id)
            task.axps_timer_running = bool(timer)
            task.axps_timer_start = timer.start if timer else False

    def _axps_overdue_limit(self, company=None):
        company = company or self.env.company
        days = self.env.context.get('axps_overdue_days', company.axps_overdue_days)
        return fields.Date.context_today(self) - timedelta(days=days)

    @api.depends('date_deadline', 'stage_id')
    def _compute_axps_is_overdue(self):
        today = fields.Date.context_today(self)
        for task in self:
            deadline = deadline_date(task)
            limit = task._axps_overdue_limit(task.company_id or self.env.company)
            overdue = bool(deadline) and deadline < limit and not is_closed(task)
            task.axps_is_overdue = overdue
            task.axps_overdue_days = (today - deadline).days if overdue else 0

    def _search_axps_is_overdue(self, operator, value):
        limit = self._axps_overdue_limit()
        deadline_limit = limit if 'state' not in self._fields else fields.Datetime.to_datetime(limit)
        domain = [('date_deadline', '!=', False), ('date_deadline', '<', deadline_limit)] + open_domain(self.env)
        if operator in ('in', 'not in'):
            # Odoo 19 and later pass ('field', 'in', [True])
            truth = any(bool(v) for v in value)
            positive = truth if operator == 'in' else not truth
        else:
            positive = (operator == '=' and value) or (operator == '!=' and not value)
        ids = self.search(domain).ids
        return [('id', 'in' if positive else 'not in', ids)]

    # ------------------------------------------------------------------ create and write

    @api.model_create_multi
    def create(self, vals_list):
        projects = self.env['project.project'].browse(
            [v['project_id'] for v in vals_list if v.get('project_id')]).exists()
        by_id = {p.id: p for p in projects}
        for vals in vals_list:
            project = by_id.get(vals.get('project_id'))
            if project and project.axps_priority_to_tasks and 'axps_priority' not in vals:
                vals['axps_priority'] = project.axps_priority
        tasks = super().create(vals_list)
        for task in tasks.filtered(lambda t: t.stage_id.axps_user_ids):
            task._axps_auto_assign(task.stage_id)
        return tasks

    def write(self, vals):
        if not self.env.context.get('axps_skip_rules'):
            self._axps_check_closing(vals)
        if 'axps_start_date' in vals:
            vals = dict(vals, axps_start_notified=False)
        res = super().write(vals)
        if vals.get('stage_id') and not self.env.context.get('axps_skip_rules'):
            stage = self.env['project.task.type'].browse(vals['stage_id'])
            if stage.axps_user_ids:
                for task in self:
                    task._axps_auto_assign(stage)
        if not self.env.context.get('axps_skip_rules'):
            self._axps_cascade_cancel(vals)
        return res

    def _axps_auto_assign(self, stage):
        mode = (self.company_id or self.env.company).axps_auto_assign_mode
        command = [(6, 0, stage.axps_user_ids.ids)] if mode == 'replace' else [
            (4, uid) for uid in stage.axps_user_ids.ids]
        self.with_context(axps_skip_rules=True).write({'user_ids': command})

    def _axps_closing_kind(self, vals):
        """'done', 'cancel' or None for the change ``vals`` makes."""
        if has_state(self.env):
            state = vals.get('state')
            return {'1_done': 'done', '1_canceled': 'cancel'}.get(state)
        if vals.get('stage_id'):
            stage = self.env['project.task.type'].browse(vals['stage_id'])
            if stage.fold:
                return 'done'
        return None

    def _axps_check_closing(self, vals):
        if self._axps_closing_kind(vals) != 'done':
            return
        for task in self:
            company = task.company_id or self.env.company
            if not company.axps_block_parent_close:
                continue
            open_children = task.child_ids.filtered(lambda c: not is_closed(c))
            if open_children:
                raise UserError(_('The task "%(task)s" still has open subtasks: %(subtasks)s. Close them first.',
                                  task=task.name, subtasks=', '.join(open_children.mapped('name'))))

    def _axps_cascade_cancel(self, vals):
        kind = self._axps_closing_kind(vals)
        if kind != 'cancel' and not (kind == 'done' and not has_state(self.env)):
            return
        for task in self:
            company = task.company_id or self.env.company
            if not company.axps_close_subtasks:
                continue
            children = task.child_ids.filtered(lambda c: not is_closed(c))
            if not children:
                continue
            if has_state(self.env):
                children.with_context(axps_skip_rules=True).write({'state': '1_canceled'})
            else:
                # Odoo 16: subtasks move to the same closing stage when their project uses it
                for child in children:
                    if task.stage_id in child.project_id.type_ids or not child.project_id:
                        child.with_context(axps_skip_rules=True).write({'stage_id': task.stage_id.id})

    # ------------------------------------------------------------------ timer

    def action_axps_timer_start(self):
        self.ensure_one()
        if not self.env.user.has_group('hr_timesheet.group_hr_timesheet_user'):
            raise UserError(_('You need timesheet access to use the timer.'))
        if not self.project_id:
            raise UserError(_('Set a project on the task to record time.'))
        Timer = self.env['axps.task.timer']
        running = Timer._running_for()
        if running and running.task_id == self:
            return True
        if running:
            raise UserError(_('Your timer is running on "%s". Stop it first.', running.task_id.display_name))
        Timer.create({'task_id': self.id})
        return True

    def action_axps_timer_stop(self):
        self.ensure_one()
        timer = self.env['axps.task.timer']._running_for()
        if not timer or timer.task_id != self:
            raise UserError(_('Your timer is not running on this task.'))
        return {
            'type': 'ir.actions.act_window', 'name': _('Stop Timer'), 'res_model': 'axps.timer.stop',
            'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_timer_id': timer.id},
        }

    # ------------------------------------------------------------------ other actions

    def action_axps_documents(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('axs_project_suite.action_axps_document')
        action.update(domain=[('task_id', '=', self.id)],
                      context={'default_task_id': self.id, 'default_project_id': self.project_id.id})
        return action

    def action_axps_send_email(self):
        """Mail composer with the task template and the task's attachments and documents."""
        self.ensure_one()
        template = self.env.ref('axs_project_suite.mail_template_task_send')
        attachments = self.env['ir.attachment'].search([('res_model', '=', 'project.task'), ('res_id', '=', self.id)])
        for document in self.axps_document_ids:
            attachments |= self.env['ir.attachment'].search([
                ('res_model', '=', 'axps.document'), ('res_id', '=', document.id), ('res_field', '=', 'file')])
        partners = self.partner_id
        record_key = 'default_res_id' if 'res_id' in self.env['mail.compose.message']._fields else 'default_res_ids'
        ctx = {
            'default_model': 'project.task', record_key: self.id if record_key == 'default_res_id' else self.ids,
            'default_template_id': template.id, 'default_composition_mode': 'comment',
            'default_partner_ids': partners.ids, 'default_attachment_ids': [(6, 0, attachments.ids)],
            'axps_attachment_ids': attachments.ids, 'force_email': True,
        }
        return {
            'type': 'ir.actions.act_window', 'name': _('Send Task by Email'), 'res_model': 'mail.compose.message',
            'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': ctx,
        }

    def action_axps_export_excel(self):
        import xlsxwriter
        tasks = self
        hours = hours_field(self.env)
        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True})
        head = book.add_format({'bold': True, 'bg_color': '#E6F0F7', 'border': 1, 'text_wrap': True})
        cell = book.add_format({'border': 1})
        date = book.add_format({'border': 1, 'num_format': 'yyyy-mm-dd'})
        num = book.add_format({'border': 1, 'num_format': '0.00'})
        sheet = book.add_worksheet(_('Tasks'))
        columns = [_('Task'), _('Project'), _('Stage'), _('Assignees'), _('Tags'), _('Priority'), _('Category'),
                   _('Team'), _('Start Date'), _('Deadline'), _('Allocated Hours'), _('Logged Hours'),
                   _('Checklist %'), _('Subtasks'), _('Overdue Days')]
        widths = [32, 22, 16, 24, 18, 10, 16, 16, 12, 12, 10, 10, 10, 9, 9]
        for col, (label, width) in enumerate(zip(columns, widths)):
            sheet.write(0, col, label, head)
            sheet.set_column(col, col, width)
        logged = {}
        for line in self.env['account.analytic.line'].search_read([('task_id', 'in', tasks.ids)],
                                                                   ['task_id', 'unit_amount']):
            logged[line['task_id'][0]] = logged.get(line['task_id'][0], 0.0) + line['unit_amount']
        priorities = dict(PRIORITIES)
        for row, task in enumerate(tasks, start=1):
            values = [task.name, task.project_id.name or '', task.stage_id.name or '',
                      ', '.join(task.user_ids.mapped('name')), ', '.join(task.tag_ids.mapped('name')),
                      priorities.get(task.axps_priority, ''), task.axps_category_id.name or '',
                      task.axps_team_id.name or '']
            for col, value in enumerate(values):
                sheet.write(row, col, value, cell)
            for col, value in ((8, task.axps_start_date), (9, deadline_date(task))):
                if value:
                    sheet.write_datetime(row, col, fields.Datetime.to_datetime(value), date)
                else:
                    sheet.write(row, col, '', cell)
            sheet.write(row, 10, task[hours] or 0.0, num)
            sheet.write(row, 11, logged.get(task.id, 0.0), num)
            sheet.write(row, 12, task.axps_checklist_progress if task.axps_checklist_count else '', num)
            sheet.write(row, 13, len(task.child_ids), cell)
            sheet.write(row, 14, task.axps_overdue_days or '', cell)
        sheet.freeze_panes(1, 1)
        sheet.autofilter(0, 0, max(len(tasks), 1), len(columns) - 1)
        book.close()
        attachment = self.env['ir.attachment'].create({
            'name': 'tasks.xlsx', 'raw': output.getvalue(),
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s?download=true' % attachment.id}

    # ------------------------------------------------------------------ reminders

    @api.model
    def _axps_by_company(self, records):
        groups = {}
        for record in records:
            company = record.company_id or self.env.company
            groups[company] = groups.get(company, records.browse()) | record
        return groups.items()

    @api.model
    def _cron_start_reminders(self):
        today = fields.Date.context_today(self)
        template = self.env.ref('axs_project_suite.mail_template_task_start')
        longest = max(self.env['res.company'].search([]).mapped('axps_start_notice_days') or [0])
        candidates = self.search([('axps_start_date', '!=', False), ('axps_start_date', '>=', today),
                                  ('axps_start_date', '<=', today + timedelta(days=longest)),
                                  ('axps_start_notified', '=', False), ('user_ids', '!=', False)] + open_domain(self.env))
        for company, tasks in self._axps_by_company(candidates):
            limit = today + timedelta(days=company.axps_start_notice_days)
            tasks = tasks.filtered(lambda t: t.axps_start_date <= limit)
            for task in tasks:
                task._axps_post(template, task.user_ids.partner_id)
            tasks.with_context(axps_skip_rules=True).write({'axps_start_notified': True})

    @api.model
    def _cron_overdue_reminders(self):
        template = self.env.ref('axs_project_suite.mail_template_task_overdue')
        shortest = min(self.env['res.company'].search([]).mapped('axps_overdue_days') or [0])
        candidates = self.with_context(axps_overdue_days=shortest).search([
            ('axps_is_overdue', '=', True), ('user_ids', '!=', False)])
        for company, tasks in self._axps_by_company(candidates):
            tasks = tasks.with_company(company).filtered(lambda t: t.axps_is_overdue)
            if not tasks:
                continue
            if company.axps_overdue_digest:
                for user in tasks.user_ids.filtered('email'):
                    user_tasks = tasks.filtered(lambda t: user in t.user_ids)
                    body = self.env['ir.qweb']._render('axs_project_suite.overdue_digest_body', {
                        'user': user, 'tasks': user_tasks, 'deadline': deadline_date, 'company': company})
                    self.env['mail.mail'].sudo().create({
                        'subject': _('%(count)s overdue tasks', count=len(user_tasks)),
                        'body_html': body, 'email_to': user.email_formatted,
                        'email_from': company.email_formatted or self.env.user.email_formatted or False,
                        'auto_delete': True,
                    })
            else:
                for task in tasks:
                    task._axps_post(template, task.user_ids.partner_id)

    def _axps_post(self, template, partners):
        self.ensure_one()
        if not partners:
            return
        if hasattr(self, 'message_post_with_source'):
            self.message_post_with_source(template, subtype_xmlid='mail.mt_note', partner_ids=partners.ids)
        else:
            self.message_post_with_template(template.id, composition_mode='comment', partner_ids=partners.ids,
                                            subtype_id=self.env.ref('mail.mt_note').id)

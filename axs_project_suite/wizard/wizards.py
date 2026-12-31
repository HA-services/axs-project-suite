import csv
import io

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from ..models.project import PRIORITIES
from ..models.tools import binary_bytes, has_state


class MassTaskUpdate(models.TransientModel):
    _name = 'axps.mass.task.update'
    _description = 'Mass Update Tasks'

    task_ids = fields.Many2many('project.task', string='Tasks', required=True)
    task_count = fields.Integer(compute='_compute_task_count', string='Number of Tasks')
    update_users = fields.Boolean('Assignees')
    user_mode = fields.Selection([('add', 'Add'), ('replace', 'Replace'), ('remove', 'Remove')], default='add')
    user_ids = fields.Many2many('res.users', string='Users', domain=[('share', '=', False)])
    update_tags = fields.Boolean('Tags')
    tag_mode = fields.Selection([('add', 'Add'), ('replace', 'Replace'), ('remove', 'Remove')], default='add')
    tag_ids = fields.Many2many('project.tags', string='Tag List')
    update_deadline = fields.Boolean('Deadline')
    date_deadline = fields.Date('New Deadline')
    update_stage = fields.Boolean('Stage')
    stage_id = fields.Many2one('project.task.type', 'New Stage')
    update_project = fields.Boolean('Project')
    project_id = fields.Many2one('project.project', 'New Project')
    update_priority = fields.Boolean('Priority')
    axps_priority = fields.Selection(PRIORITIES, 'New Priority', default='1')
    update_start = fields.Boolean('Start Date')
    start_date = fields.Date('New Start Date')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get('active_model') == 'project.task' and self.env.context.get('active_ids'):
            res['task_ids'] = [(6, 0, self.env.context['active_ids'])]
        return res

    @api.depends('task_ids')
    def _compute_task_count(self):
        for wizard in self:
            wizard.task_count = len(wizard.task_ids)

    @staticmethod
    def _m2m(mode, ids):
        if mode == 'replace':
            return [(6, 0, ids)]
        if mode == 'remove':
            return [(3, i) for i in ids]
        return [(4, i) for i in ids]

    def action_apply(self):
        self.ensure_one()
        if not any([self.update_users, self.update_tags, self.update_deadline, self.update_stage, self.update_project,
                    self.update_priority, self.update_start]):
            raise UserError(_('Choose at least one thing to update.'))
        vals = {}
        if self.update_users:
            vals['user_ids'] = self._m2m(self.user_mode, self.user_ids.ids)
        if self.update_tags:
            vals['tag_ids'] = self._m2m(self.tag_mode, self.tag_ids.ids)
        if self.update_deadline:
            vals['date_deadline'] = self.date_deadline
        if self.update_project:
            if not self.project_id:
                raise UserError(_('Choose the new project.'))
            vals['project_id'] = self.project_id.id
        if self.update_stage:
            if not self.stage_id:
                raise UserError(_('Choose the new stage.'))
            vals['stage_id'] = self.stage_id.id
        if self.update_priority:
            vals['axps_priority'] = self.axps_priority
        if self.update_start:
            vals['axps_start_date'] = self.start_date
        # with the user's own rights: the task rules and the subtask rules apply
        self.task_ids.write(vals)
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'message': _('%(count)s tasks updated.', count=len(self.task_ids)), 'type': 'success',
                       'sticky': False, 'next': {'type': 'ir.actions.act_window_close'}},
        }


class MassProjectStages(models.TransientModel):
    _name = 'axps.mass.project.stages'
    _description = 'Mass Update Project Stages'

    project_ids = fields.Many2many('project.project', string='Projects', required=True)
    mode = fields.Selection([('add', 'Add the stages'), ('replace', 'Replace the stages')], default='add',
                            required=True)
    stage_ids = fields.Many2many('project.task.type', string='Stages')
    stage_template_id = fields.Many2one('axps.stage.template', 'Stage Template')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get('active_model') == 'project.project' and self.env.context.get('active_ids'):
            res['project_ids'] = [(6, 0, self.env.context['active_ids'])]
        return res

    @api.onchange('stage_template_id')
    def _onchange_template(self):
        if self.stage_template_id:
            self.stage_ids = self.stage_template_id.stage_ids

    def action_apply(self):
        self.ensure_one()
        stages = self.stage_ids | self.stage_template_id.stage_ids
        if not stages:
            raise UserError(_('Choose at least one stage.'))
        for project in self.project_ids:
            if self.mode == 'replace':
                used = self.env['project.task'].search([('project_id', '=', project.id),
                                                        ('stage_id', 'not in', stages.ids)]).stage_id
                if used:
                    raise UserError(_('Tasks of "%(project)s" are in stages that would be removed: %(stages)s.',
                                      project=project.name, stages=', '.join(used.mapped('name'))))
                for stage in project.type_ids - stages:
                    stage.project_ids = [(3, project.id)]
            for stage in stages:
                stage.project_ids = [(4, project.id)]
        return {'type': 'ir.actions.act_window_close'}


class GenerateTasks(models.TransientModel):
    _name = 'axps.generate.tasks'
    _description = 'Generate Tasks from a Template'

    project_id = fields.Many2one('project.project', required=True)
    template_id = fields.Many2one('axps.task.template', 'Task Template', required=True)
    start_date = fields.Date('Start Date', default=fields.Date.context_today, required=True,
                             help='Deadlines of the template are counted from this date.')
    line_count = fields.Integer(related='template_id.task_count')

    def action_generate(self):
        self.ensure_one()
        if not self.env.user.has_group('project.group_project_manager'):
            raise UserError(_('Only project managers can generate tasks from templates.'))
        tasks = self.template_id._generate(self.project_id, self.start_date)
        action = self.env['ir.actions.act_window']._for_xml_id('project.action_view_task')
        action.update(name=_('Generated Tasks'), domain=[('id', 'in', tasks.ids)],
                      context={'default_project_id': self.project_id.id})
        return action


class ChecklistApply(models.TransientModel):
    _name = 'axps.checklist.apply'
    _description = 'Add a Checklist'

    res_model = fields.Selection([('project.project', 'Project'), ('project.task', 'Task')], required=True)
    res_id = fields.Integer(required=True)
    template_id = fields.Many2one('axps.checklist.template', 'Checklist Template', required=True)

    def action_apply(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id).exists()
        if not record:
            raise UserError(_('The record no longer exists.'))
        if hasattr(record, 'check_access'):
            record.check_access('write')
        else:
            record.check_access_rights('write')
            record.check_access_rule('write')
        record.action_axps_apply_checklist(self.template_id)
        return {'type': 'ir.actions.act_window_close'}


class ChecklistImport(models.TransientModel):
    _name = 'axps.checklist.import'
    _description = 'Import a Checklist'

    res_model = fields.Selection([('project.project', 'Project'), ('project.task', 'Task')])
    res_id = fields.Integer()
    file = fields.Binary('File', required=True)
    filename = fields.Char()
    save_template = fields.Char('Save as Template', help='Also save the items as a checklist template with this name.')

    @api.model
    def _read_rows(self, content, filename):
        name = (filename or '').lower()
        if name.endswith('.csv'):
            text = content.decode('utf-8-sig', errors='replace')
            try:
                dialect = csv.Sniffer().sniff(text[:2048], delimiters=',;\t')
            except csv.Error:
                dialect = csv.excel
            return [list(row) for row in csv.reader(io.StringIO(text), dialect)]
        if name.endswith(('.xlsx', '.xls')):
            try:
                import openpyxl
                if name.endswith('.xlsx'):
                    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                    return [['' if c is None else str(c) for c in row] for row in book.active.iter_rows(values_only=True)]
            except ImportError:
                pass
            import xlrd
            book = xlrd.open_workbook(file_contents=content)
            sheet = book.sheet_by_index(0)
            return [[str(v) for v in sheet.row_values(i)] for i in range(sheet.nrows)]
        raise UserError(_('Upload a CSV, XLSX or XLS file.'))

    @api.model
    def _parse(self, rows):
        """Items from rows of Item and Description columns; a header row is skipped."""
        items = []
        for index, row in enumerate(rows):
            cells = [c.strip() for c in row] + ['', '']
            if not cells[0]:
                continue
            if index == 0 and cells[0].lower() in ('item', 'name', 'checklist', _('Item').lower()):
                continue
            items.append({'name': cells[0][:250], 'description': cells[1] or False, 'sequence': (len(items) + 1) * 10})
        if not items:
            raise UserError(_('The file has no checklist item.'))
        return items

    def action_import(self):
        self.ensure_one()
        items = self._parse(self._read_rows(binary_bytes(self.file), self.filename))
        if self.save_template:
            self.env['axps.checklist.template'].create({
                'name': self.save_template, 'apply_to': 'both', 'line_ids': [(0, 0, item) for item in items]})
        if self.res_model and self.res_id:
            record = self.env[self.res_model].browse(self.res_id).exists()
            field = record._axps_owner_field()
            self.env['axps.checklist.line'].create([dict(item, **{field: record.id}) for item in items])
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'message': _('%(count)s checklist items imported.', count=len(items)), 'type': 'success',
                       'sticky': False, 'next': {'type': 'ir.actions.act_window_close'}},
        }

    def action_sample(self):
        content = 'Item,Description\nKick-off meeting,Agenda shared with the customer\nRequirements signed off,\n'
        attachment = self.env['ir.attachment'].create({'name': 'checklist_sample.csv', 'raw': content.encode(),
                                                       'mimetype': 'text/csv'})
        return {'type': 'ir.actions.act_url', 'target': 'self',
                'url': '/web/content/%s?download=true' % attachment.id}


class TimerStop(models.TransientModel):
    _name = 'axps.timer.stop'
    _description = 'Stop the Task Timer'

    timer_id = fields.Many2one('axps.task.timer', required=True)
    task_id = fields.Many2one(related='timer_id.task_id')
    project_id = fields.Many2one(related='timer_id.project_id')
    start = fields.Datetime(related='timer_id.start')
    description = fields.Char('What did you do?')

    def action_stop(self):
        self.ensure_one()
        if self.timer_id.user_id != self.env.user:
            raise UserError(_('You can only stop your own timer.'))
        line = self.timer_id._stop_and_log(self.description)
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'message': _('%(hours)s recorded on the timesheet.', hours='%02d:%02d' % divmod(
                round(line.unit_amount * 60), 60)), 'type': 'success', 'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'}},
        }

    def action_discard(self):
        self.ensure_one()
        if self.timer_id.user_id != self.env.user:
            raise UserError(_('You can only discard your own timer.'))
        self.timer_id.with_context(axps_timer_stop=True).unlink()
        return {'type': 'ir.actions.act_window_close'}

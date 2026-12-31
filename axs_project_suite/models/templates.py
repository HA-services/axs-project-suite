from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

from .tools import hours_field


class TaskTemplate(models.Model):
    _name = 'axps.task.template'
    _description = 'Task Template'
    _order = 'sequence, name'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    description = fields.Text()
    line_ids = fields.One2many('axps.task.template.line', 'template_id', 'Tasks', copy=True)
    task_count = fields.Integer(compute='_compute_task_count', string='Number of Tasks')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.depends('line_ids')
    def _compute_task_count(self):
        for template in self:
            template.task_count = len(template.line_ids)

    def _generate(self, project, start_date=None):
        """Create the tasks of this template in ``project``; subtask lines go under their parent line's task."""
        self.ensure_one()
        if not self.active:
            raise UserError(_('Only active task templates can be used.'))
        if not self.line_ids:
            raise UserError(_('The template "%s" has no task.', self.name))
        start_date = start_date or fields.Date.context_today(self)
        Task = self.env['project.task']
        hours = hours_field(self.env)
        created = {}
        for line in self.line_ids.sorted(lambda l: (bool(l.parent_line_id), l.sequence, l.id)):
            values = {
                'name': line.name, 'project_id': project.id, 'description': line.description or False,
                'user_ids': [(6, 0, line.user_ids.ids)], 'tag_ids': [(6, 0, line.tag_ids.ids)],
                'sequence': line.sequence, 'axps_template_line_id': line.id,
            }
            if line.priority:
                values['priority'] = line.priority
            if line.allocated_hours:
                values[hours] = line.allocated_hours
            if line.deadline_days:
                values['date_deadline'] = start_date + timedelta(days=line.deadline_days)
            if line.parent_line_id and line.parent_line_id.id in created:
                values['parent_id'] = created[line.parent_line_id.id].id
            task = Task.create(values)
            if line.checklist_template_id:
                task.action_axps_apply_checklist(line.checklist_template_id)
            created[line.id] = task
        return Task.browse([t.id for t in created.values()])


class TaskTemplateLine(models.Model):
    _name = 'axps.task.template.line'
    _description = 'Task Template Line'
    _order = 'sequence, id'

    template_id = fields.Many2one('axps.task.template', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Task', required=True)
    description = fields.Html()
    user_ids = fields.Many2many('res.users', 'axps_task_template_line_user_rel', 'line_id', 'user_id', 'Assignees',
                                domain=[('share', '=', False)])
    tag_ids = fields.Many2many('project.tags', 'axps_task_template_line_tag_rel', 'line_id', 'tag_id', 'Tags')
    priority = fields.Selection([('0', 'Normal'), ('1', 'High')], default='0')
    allocated_hours = fields.Float('Allocated Hours')
    deadline_days = fields.Integer('Deadline (days after start)',
                                   help='Days after the generation date; 0 leaves the deadline empty.')
    parent_line_id = fields.Many2one('axps.task.template.line', 'Subtask Of', ondelete='set null',
                                     domain="[('template_id', '=', template_id), ('id', '!=', id)]")
    checklist_template_id = fields.Many2one('axps.checklist.template', 'Checklist',
                                            domain=[('apply_to', 'in', ('task', 'both'))])

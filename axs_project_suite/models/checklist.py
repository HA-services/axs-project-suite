from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

STATES = [('new', 'To Do'), ('done', 'Done'), ('cancel', 'Cancelled')]


class ChecklistTemplate(models.Model):
    _name = 'axps.checklist.template'
    _description = 'Checklist Template'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    apply_to = fields.Selection([('task', 'Tasks'), ('project', 'Projects'), ('both', 'Projects and Tasks')],
                                'Used For', default='task', required=True)
    line_ids = fields.One2many('axps.checklist.template.line', 'template_id', 'Items', copy=True)
    item_count = fields.Integer(compute='_compute_item_count', string='Item Count')

    @api.depends('line_ids')
    def _compute_item_count(self):
        for template in self:
            template.item_count = len(template.line_ids)

    def _line_values(self):
        return [{'name': line.name, 'description': line.description, 'sequence': line.sequence,
                 'template_id': line.template_id.id} for line in self.line_ids]


class ChecklistTemplateLine(models.Model):
    _name = 'axps.checklist.template.line'
    _description = 'Checklist Template Item'
    _order = 'sequence, id'

    template_id = fields.Many2one('axps.checklist.template', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    name = fields.Char('Item', required=True, translate=True)
    description = fields.Text()


class ChecklistLine(models.Model):
    _name = 'axps.checklist.line'
    _description = 'Checklist Item'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    name = fields.Char('Item', required=True)
    description = fields.Text()
    state = fields.Selection(STATES, default='new', required=True)
    project_id = fields.Many2one('project.project', index=True, ondelete='cascade')
    task_id = fields.Many2one('project.task', index=True, ondelete='cascade')
    template_id = fields.Many2one('axps.checklist.template', 'From Template', ondelete='set null')
    company_id = fields.Many2one('res.company', compute='_compute_company', store=True)
    scope_project_id = fields.Many2one('project.project', 'Of Project', compute='_compute_company', store=True,
                                       index=True)
    done_by_id = fields.Many2one('res.users', 'Done By', readonly=True)
    done_date = fields.Datetime('Done On', readonly=True)

    @api.depends('project_id.company_id', 'task_id.company_id', 'task_id.project_id')
    def _compute_company(self):
        for line in self:
            line.company_id = line.task_id.company_id or line.project_id.company_id
            line.scope_project_id = line.project_id or line.task_id.project_id

    @api.constrains('project_id', 'task_id')
    def _check_owner(self):
        for line in self:
            if bool(line.project_id) == bool(line.task_id):
                raise ValidationError(_('A checklist item belongs to one project or one task.'))

    def _stamp(self, vals):
        if vals.get('state') == 'done':
            vals.update(done_by_id=self.env.uid, done_date=fields.Datetime.now())
        elif 'state' in vals:
            vals.update(done_by_id=False, done_date=False)
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._stamp(dict(vals)) for vals in vals_list])

    def write(self, vals):
        return super().write(self._stamp(dict(vals)))

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_reset(self):
        self.write({'state': 'new'})


class ChecklistMixin(models.AbstractModel):
    """Checklist items and their progress on projects and tasks."""
    _name = 'axps.checklist.mixin'
    _description = 'Checklist Owner'

    def _axps_owner_field(self):
        return 'task_id' if self._name == 'project.task' else 'project_id'

    def _axps_progress(self, lines):
        active = lines.filtered(lambda l: l.state != 'cancel')
        done = active.filtered(lambda l: l.state == 'done')
        return (round(100.0 * len(done) / len(active), 1) if active else 0.0), len(active)

    def action_axps_apply_checklist(self, template):
        """Append the items of ``template`` (an axps.checklist.template record)."""
        field = self._axps_owner_field()
        other = 'task_id' if field == 'project_id' else 'project_id'
        values = []
        for record in self:
            for line in template._line_values():
                values.append(dict(line, **{field: record.id, other: False}))
        lines = self.env['axps.checklist.line']
        # Keep default_* keys of the caller (for example default_project_id) away from the items.
        clean = {key: value for key, value in self.env.context.items() if not key.startswith('default_')}
        return lines.with_context(clean).create(values)

    def action_axps_add_checklist(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Add Checklist'), 'res_model': 'axps.checklist.apply',
            'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
            'context': {'default_res_model': self._name, 'default_res_id': self.id},
        }

    def action_axps_import_checklist(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Import Checklist'), 'res_model': 'axps.checklist.import',
            'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
            'context': {'default_res_model': self._name, 'default_res_id': self.id},
        }

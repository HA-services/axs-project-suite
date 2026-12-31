from odoo import api, fields, models, _

from .tools import count_by, deadline_date, hours_field, is_closed, open_domain

PRIORITIES = [('0', 'Low'), ('1', 'Normal'), ('2', 'High'), ('3', 'Urgent')]


class ProjectProject(models.Model):
    _name = 'project.project'
    _inherit = ['project.project', 'axps.checklist.mixin']

    axps_category_id = fields.Many2one('axps.project.category', 'Category', tracking=True, index=True)
    axps_team_id = fields.Many2one('axps.project.team', 'Team', tracking=True, index=True)
    axps_team_member_ids = fields.Many2many(related='axps_team_id.member_ids', string='Project Team Members')
    axps_priority = fields.Selection(PRIORITIES, 'Project Priority', default='1', tracking=True, index=True)
    axps_priority_to_tasks = fields.Boolean('Apply Priority to New Tasks',
                                            help='New tasks of the project get the project priority.')
    axps_stage_template_id = fields.Many2one('axps.stage.template', 'Stage Template',
                                             help='Adds the stages of the template to the project.')
    axps_checklist_ids = fields.One2many('axps.checklist.line', 'project_id', 'Checklist')
    axps_checklist_progress = fields.Float('Checklist Progress', compute='_compute_axps_checklist_progress',
                                           store=True)
    axps_checklist_count = fields.Integer('Checklist Items', compute='_compute_axps_checklist_progress', store=True)
    axps_document_ids = fields.One2many('axps.document', 'project_id', 'Documents')
    axps_document_count = fields.Integer('Document Count', compute='_compute_axps_counts')
    axps_overdue_count = fields.Integer('Overdue Tasks', compute='_compute_axps_counts')
    axps_open_task_count = fields.Integer('Open Tasks', compute='_compute_axps_counts')
    axps_logged_hours = fields.Float('Logged Hours', compute='_compute_axps_counts')
    axps_allocated_hours = fields.Float('Allocated Hours of Tasks', compute='_compute_axps_counts')
    axps_milestone_progress = fields.Float('Reached Milestones (%)', compute='_compute_axps_counts')

    @api.depends('axps_checklist_ids.state')
    def _compute_axps_checklist_progress(self):
        for project in self:
            project.axps_checklist_progress, project.axps_checklist_count = project._axps_progress(
                project.axps_checklist_ids)

    def _compute_axps_counts(self):
        Task = self.env['project.task']
        documents = count_by(self.env['axps.document'], [('project_id', 'in', self.ids)], 'project_id')
        open_tasks = count_by(Task, [('project_id', 'in', self.ids)] + open_domain(self.env), 'project_id')
        overdue = count_by(Task, [('project_id', 'in', self.ids), ('axps_is_overdue', '=', True)], 'project_id')
        hours = hours_field(self.env)
        allocated = {}
        for task in Task.search_read([('project_id', 'in', self.ids), ('parent_id', '=', False)],
                                     ['project_id', hours]):
            allocated[task['project_id'][0]] = allocated.get(task['project_id'][0], 0.0) + (task[hours] or 0.0)
        logged = {}
        for line in self.env['account.analytic.line'].search_read([('project_id', 'in', self.ids)],
                                                                   ['project_id', 'unit_amount']):
            logged[line['project_id'][0]] = logged.get(line['project_id'][0], 0.0) + line['unit_amount']
        milestones = {}
        for milestone in self.env['project.milestone'].search_read([('project_id', 'in', self.ids)],
                                                                    ['project_id', 'is_reached']):
            entry = milestones.setdefault(milestone['project_id'][0], [0, 0])
            entry[0] += 1
            entry[1] += 1 if milestone['is_reached'] else 0
        for project in self:
            project.axps_document_count = documents.get(project.id, 0)
            project.axps_open_task_count = open_tasks.get(project.id, 0)
            project.axps_overdue_count = overdue.get(project.id, 0)
            project.axps_logged_hours = round(logged.get(project.id, 0.0), 2)
            project.axps_allocated_hours = round(allocated.get(project.id, 0.0), 2)
            total, reached = milestones.get(project.id, [0, 0])
            project.axps_milestone_progress = round(100.0 * reached / total, 1) if total else 0.0

    def _axps_apply_stage_template(self, template):
        for project in self:
            project.type_ids = [(4, stage.id) for stage in template.stage_ids]

    @api.model_create_multi
    def create(self, vals_list):
        projects = super().create(vals_list)
        default = self.env['axps.stage.template'].search([('is_default', '=', True)], limit=1)
        for project in projects:
            template = project.axps_stage_template_id or default
            if template:
                project._axps_apply_stage_template(template)
        return projects

    def write(self, vals):
        res = super().write(vals)
        if vals.get('axps_stage_template_id'):
            self._axps_apply_stage_template(self.env['axps.stage.template'].browse(vals['axps_stage_template_id']))
        return res

    # ------------------------------------------------------------------ actions

    def action_axps_documents(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('axs_project_suite.action_axps_document')
        action.update(domain=['|', ('project_id', '=', self.id), ('task_id.project_id', '=', self.id)],
                      context={'default_project_id': self.id})
        return action

    def action_axps_overdue_tasks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('project.action_view_task')
        action.update(name=_('Overdue Tasks'), domain=[('project_id', '=', self.id), ('axps_is_overdue', '=', True)],
                      context={'default_project_id': self.id})
        return action

    def action_axps_generate_tasks(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Generate Tasks'), 'res_model': 'axps.generate.tasks',
            'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_project_id': self.id},
        }

    def _axps_report_tasks(self):
        self.ensure_one()
        return self.env['project.task'].search([('project_id', '=', self.id)], order='stage_id, priority desc, id')

    def _axps_task_summary(self):
        """Values for the project PDF report."""
        self.ensure_one()
        tasks = self._axps_report_tasks()
        today = fields.Date.context_today(self)
        return {
            'tasks': tasks, 'open': len(tasks.filtered(lambda t: not is_closed(t))),
            'closed': len(tasks.filtered(is_closed)),
            'overdue': len(tasks.filtered(lambda t: t.axps_is_overdue)),
            'deadline': {t.id: deadline_date(t) for t in tasks}, 'today': today,
            'hours_field': hours_field(self.env),
        }

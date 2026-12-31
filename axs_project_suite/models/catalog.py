from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .tools import count_by


class ProjectCategory(models.Model):
    _name = 'axps.project.category'
    _description = 'Project Category'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer()
    active = fields.Boolean(default=True)
    description = fields.Text()
    project_ids = fields.One2many('project.project', 'axps_category_id', 'Projects')
    project_count = fields.Integer(compute='_compute_project_count', string='Project Count')

    _name_uniq = models.Constraint(
        'unique(name)',
        'A project category with this name already exists.',
    )

    @api.depends('project_ids')
    def _compute_project_count(self):
        counts = count_by(self.env['project.project'], [('axps_category_id', 'in', self.ids)], 'axps_category_id')
        for category in self:
            category.project_count = counts.get(category.id, 0)


class ProjectTeam(models.Model):
    _name = 'axps.project.team'
    _description = 'Project Team'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, name'

    name = fields.Char(required=True, tracking=True)
    sequence = fields.Integer(default=10)
    color = fields.Integer()
    active = fields.Boolean(default=True)
    leader_id = fields.Many2one('res.users', 'Team Leader', tracking=True, domain=[('share', '=', False)])
    member_ids = fields.Many2many('res.users', 'axps_project_team_user_rel', 'team_id', 'user_id', 'Members',
                                  domain=[('share', '=', False)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    project_ids = fields.One2many('project.project', 'axps_team_id', 'Projects')
    project_count = fields.Integer(compute='_compute_counts', string='Project Count')
    member_count = fields.Integer(compute='_compute_counts', string='Member Count')
    description = fields.Text()

    @api.depends('project_ids', 'member_ids', 'leader_id')
    def _compute_counts(self):
        counts = count_by(self.env['project.project'], [('axps_team_id', 'in', self.ids)], 'axps_team_id')
        for team in self:
            team.project_count = counts.get(team.id, 0)
            team.member_count = len(team.member_ids | team.leader_id)

    def action_open_projects(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('project.open_view_project_all')
        action.update(domain=[('axps_team_id', '=', self.id)], context={'default_axps_team_id': self.id})
        return action


class StageTemplate(models.Model):
    _name = 'axps.stage.template'
    _description = 'Task Stage Template'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    stage_ids = fields.Many2many('project.task.type', 'axps_stage_template_rel', 'template_id', 'stage_id', 'Stages',
                                 required=True)
    is_default = fields.Boolean('Default for New Projects',
                                help='New projects without a template get the stages of this template.')

    @api.constrains('is_default')
    def _check_single_default(self):
        if self.search_count([('is_default', '=', True)]) > 1:
            raise ValidationError(_('Only one stage template can be the default.'))

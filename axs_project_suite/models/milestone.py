from odoo import api, fields, models


class ProjectMilestone(models.Model):
    _inherit = 'project.milestone'

    axps_state = fields.Selection([('new', 'New'), ('progress', 'In Progress'), ('done', 'Complete')], 'Stage',
                                  default='new', index=True, group_expand='_axps_expand_states')
    axps_expiry = fields.Selection([('expired', 'Expired'), ('today', 'Due Today'), ('later', 'Later'),
                                    ('none', 'No Deadline'), ('reached', 'Reached')],
                                   compute='_compute_axps_expiry', search='_search_axps_expiry', string='Deadline Status')

    @api.model
    def _axps_expand_states(self, states, *args, **kwargs):
        return [key for key, _label in self._fields['axps_state'].selection]

    @api.depends('deadline', 'is_reached')
    def _compute_axps_expiry(self):
        today = fields.Date.context_today(self)
        for milestone in self:
            if milestone.is_reached:
                milestone.axps_expiry = 'reached'
            elif not milestone.deadline:
                milestone.axps_expiry = 'none'
            elif milestone.deadline < today:
                milestone.axps_expiry = 'expired'
            elif milestone.deadline == today:
                milestone.axps_expiry = 'today'
            else:
                milestone.axps_expiry = 'later'

    def _search_axps_expiry(self, operator, value):
        today = fields.Date.context_today(self)
        domains = {
            'expired': [('is_reached', '=', False), ('deadline', '<', today)],
            'today': [('is_reached', '=', False), ('deadline', '=', today)],
            'later': [('is_reached', '=', False), ('deadline', '>', today)],
            'none': [('is_reached', '=', False), ('deadline', '=', False)],
            'reached': [('is_reached', '=', True)],
        }
        values = [value] if isinstance(value, str) else list(value or [])
        ids = set()
        for item in values:
            ids |= set(self.search(domains.get(item, [('id', '=', 0)])).ids)
        return [('id', 'not in' if operator in ('!=', 'not in') else 'in', list(ids))]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('is_reached'):
                vals.setdefault('axps_state', 'done')
            elif vals.get('axps_state') == 'done':
                vals['is_reached'] = True
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if 'axps_state' in vals and 'is_reached' not in vals:
            vals['is_reached'] = vals['axps_state'] == 'done'
        elif 'is_reached' in vals and 'axps_state' not in vals:
            vals['axps_state'] = 'done' if vals['is_reached'] else 'progress'
        return super().write(vals)

    def action_axps_tasks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('project.action_view_task')
        action.update(domain=[('milestone_id', '=', self.id)],
                      context={'default_milestone_id': self.id, 'default_project_id': self.project_id.id})
        return action

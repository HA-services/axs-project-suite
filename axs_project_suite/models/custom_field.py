import re

from markupsafe import escape

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.safe_eval import safe_eval

TYPES = [
    ('char', 'Text'), ('email', 'Email'), ('phone', 'Phone'), ('url', 'Website Link'), ('text', 'Long Text'),
    ('html', 'Formatted Text'), ('integer', 'Whole Number'), ('float', 'Decimal Number'),
    ('float_time', 'Duration (hh:mm)'), ('date', 'Date'), ('datetime', 'Date and Time'), ('boolean', 'Checkbox'),
    ('selection', 'Selection'), ('priority', 'Stars'), ('color', 'Color'), ('many2one', 'Link to a Record'),
    ('many2many', 'Links to Records'), ('attachments', 'Files'), ('signature', 'Signature'),
]
# custom type: (ir.model.fields ttype, widget)
STORAGE = {
    'char': ('char', None), 'email': ('char', 'email'), 'phone': ('char', 'phone'), 'url': ('char', 'url'),
    'text': ('text', None), 'html': ('html', None), 'integer': ('integer', None), 'float': ('float', None),
    'float_time': ('float', 'float_time'), 'date': ('date', None), 'datetime': ('datetime', None),
    'boolean': ('boolean', None), 'selection': ('selection', None), 'priority': ('selection', 'priority'),
    'color': ('integer', 'color_picker'), 'many2one': ('many2one', None), 'many2many': ('many2many', None),
    'attachments': ('many2many', 'many2many_binary'), 'signature': ('binary', 'signature'),
}
FORM_VIEW = 'axs_project_suite.view_task_form_custom_fields'
LIST_VIEW = 'axs_project_suite.view_task_list_custom_fields'


class CustomTab(models.Model):
    _name = 'axps.custom.tab'
    _description = 'Custom Task Tab'
    _order = 'sequence, id'

    name = fields.Char('Tab Label', required=True, translate=True)
    sequence = fields.Integer(default=10)
    group_ids = fields.Many2many('res.groups', 'axps_custom_tab_group_rel', 'tab_id', 'group_id', 'Visible To',
                                 help='Only these groups see the tab. Empty: everyone who sees the task.')
    field_ids = fields.One2many('axps.custom.field', 'tab_id', 'Fields')

    @api.model_create_multi
    def create(self, vals_list):
        tabs = super().create(vals_list)
        self.env['axps.custom.field']._regenerate_views()
        return tabs

    def write(self, vals):
        res = super().write(vals)
        self.env['axps.custom.field']._regenerate_views()
        return res

    def unlink(self):
        if self.field_ids:
            raise UserError(_('Remove the fields of the tab first.'))
        res = super().unlink()
        self.env['axps.custom.field']._regenerate_views()
        return res


class CustomField(models.Model):
    _name = 'axps.custom.field'
    _description = 'Custom Task Field'
    _order = 'tab_id, sequence, id'

    label = fields.Char('Label', required=True, translate=True)
    name = fields.Char('Technical Name', readonly=True, copy=False)
    field_type = fields.Selection(TYPES, 'Type', required=True, default='char')
    tab_id = fields.Many2one('axps.custom.tab', 'Tab', required=True, ondelete='restrict')
    sequence = fields.Integer(default=10)
    help = fields.Char('Tooltip')
    required = fields.Boolean()
    tracking = fields.Boolean('Track Changes', help='Log changes of the field in the task chatter.')
    show_in_list = fields.Boolean('Show in Task List')
    selection_values = fields.Text('Options', help='One option per line.')
    radio = fields.Boolean('Show as Radio Buttons')
    model_id = fields.Many2one('ir.model', 'Linked Model', ondelete='cascade',
                               domain=[('transient', '=', False), ('model', 'not like', 'ir.%')])
    model_domain = fields.Char('Filter', default='[]', help='Domain on the linked model, for example [("active", "=", True)].')
    checkboxes = fields.Boolean('Show as Checkboxes')
    field_id = fields.Many2one('ir.model.fields', 'Field', readonly=True, ondelete='set null', copy=False)

    _name_uniq = models.Constraint(
        'unique(name)',
        'A custom field with this technical name already exists.',
    )

    # ------------------------------------------------------------------ checks

    def _check_manager(self):
        if not (self.env.su or self.env.user.has_group('axs_project_suite.group_axps_custom_fields')):
            raise AccessError(_('Only custom field managers can change custom task fields.'))

    @api.constrains('field_type', 'model_id', 'selection_values', 'model_domain')
    def _check_definition(self):
        for record in self:
            if record.field_type in ('many2one', 'many2many') and not record.model_id:
                raise ValidationError(_('Choose the model to link for "%s".', record.label))
            if record.field_type == 'selection' and not record._options():
                raise ValidationError(_('Enter at least one option for "%s".', record.label))
            if record.model_domain:
                try:
                    domain = safe_eval(record.model_domain)
                    if not isinstance(domain, list):
                        raise ValueError
                except Exception:
                    raise ValidationError(_('The filter of "%s" is not a valid domain.', record.label))

    def _options(self):
        lines = [l.strip() for l in (self.selection_values or '').splitlines() if l.strip()]
        seen, options = set(), []
        for line in lines:
            if line.lower() not in seen:
                seen.add(line.lower())
                options.append(line)
        return options

    @api.model
    def _make_name(self, label):
        slug = re.sub(r'[^a-z0-9]+', '_', (label or '').lower()).strip('_')[:40] or 'field'
        name = 'x_axps_%s' % slug
        Fields = self.env['ir.model.fields'].sudo()
        base, index = name, 2
        while Fields.search_count([('model', '=', 'project.task'), ('name', '=', name)]) or self.search_count(
                [('name', '=', name)]):
            name = '%s_%s' % (base, index)
            index += 1
        return name

    # ------------------------------------------------------------------ field definition

    def _field_values(self):
        self.ensure_one()
        ttype, _widget = STORAGE[self.field_type]
        values = {
            'field_description': self.label, 'ttype': ttype, 'required': self.required, 'help': self.help or False,
        }
        if 'tracking' in self.env['ir.model.fields']._fields:
            values['tracking'] = 100 if self.tracking and ttype not in ('binary', 'many2many', 'html') else 0
        if self.field_type in ('many2one', 'many2many'):
            values['relation'] = self.model_id.model
        if self.field_type == 'attachments':
            values['relation'] = 'ir.attachment'
        if ttype == 'many2one':
            values['on_delete'] = 'set null'
            values['domain'] = self.model_domain or '[]'
        if ttype == 'many2many':
            values.update(relation_table='%s_rel' % self.name[:50], column1='task_id', column2='record_id')
            if self.field_type == 'many2many':
                values['domain'] = self.model_domain or '[]'
        return values

    def _selection_commands(self):
        if self.field_type == 'priority':
            options = [('0', _('Normal')), ('1', _('Good')), ('2', _('Very Good')), ('3', _('Excellent'))]
        else:
            options = [('opt_%s' % index, option) for index, option in enumerate(self._options(), 1)]
        return [(0, 0, {'value': value, 'name': name, 'sequence': index}) for index, (value, name) in
                enumerate(options)]

    @api.model_create_multi
    def create(self, vals_list):
        self._check_manager()
        for vals in vals_list:
            vals['name'] = self._make_name(vals.get('label'))
        records = super().create(vals_list)
        Fields = self.env['ir.model.fields'].sudo()
        model = self.env['ir.model'].sudo()._get('project.task')
        for record in records:
            values = dict(record._field_values(), name=record.name, model_id=model.id, model='project.task',
                          state='manual')
            if values['ttype'] == 'selection':
                values['selection_ids'] = record._selection_commands()
            record.field_id = Fields.create(values)
        self._regenerate_views()
        return records

    def write(self, vals):
        self._check_manager()
        if 'field_type' in vals and any(STORAGE[r.field_type][0] != STORAGE[vals['field_type']][0] for r in self):
            raise UserError(_('The storage type of a field cannot change. Create a new field instead.'))
        if 'model_id' in vals and any(r.model_id.id != vals['model_id'] for r in self if r.model_id):
            raise UserError(_('The linked model cannot change. Create a new field instead.'))
        res = super().write(vals)
        for record in self.filtered('field_id'):
            values = record._field_values()
            for key in ('ttype', 'relation', 'relation_table', 'column1', 'column2'):
                values.pop(key, None)
            record.field_id.sudo().write(values)
            if record.field_id.ttype == 'selection' and {'selection_values', 'field_type'} & set(vals):
                record._sync_selection()
        self._regenerate_views()
        return res

    def _sync_selection(self):
        """Add new options and rename existing ones; options in use are kept."""
        field = self.field_id.sudo()
        existing = {s.value: s for s in field.selection_ids}
        commands = self._selection_commands()
        for index, (_op, _id, values) in enumerate(commands):
            if values['value'] in existing:
                existing[values['value']].write({'name': values['name'], 'sequence': index})
            else:
                field.write({'selection_ids': [(0, 0, values)]})

    def unlink(self):
        self._check_manager()
        fields_to_remove = self.mapped('field_id').sudo()
        res = super().unlink()
        self._regenerate_views()
        if fields_to_remove:
            fields_to_remove.with_context(_force_unlink=True).unlink()
            self._clear_caches()
        return res

    def _clear_caches(self):
        transaction = getattr(self.env, 'transaction', None)
        if transaction is not None and hasattr(transaction, 'invalidate_ormcache'):
            transaction.invalidate_ormcache('stable')  # Odoo 20
            return
        registry = self.env.registry
        if hasattr(registry, 'clear_cache'):
            try:
                registry.clear_cache('stable')
            except Exception:
                registry.clear_cache()
        else:
            registry.clear_caches()

    # ------------------------------------------------------------------ views

    def _field_node(self, for_list=False):
        attrs = {'name': self.name}
        _ttype, widget = STORAGE[self.field_type]
        if self.field_type in ('selection', 'many2one') and self.radio:
            widget = 'radio'
        if self.field_type == 'many2many':
            widget = 'many2many_checkboxes' if self.checkboxes else 'many2many_tags'
        if widget:
            attrs['widget'] = widget
        if for_list:
            attrs['optional'] = 'show'
            if self.field_type in ('html', 'attachments', 'signature', 'text'):
                return ''
        return '<field %s/>' % ' '.join('%s="%s"' % (k, escape(v)) for k, v in attrs.items())

    @api.model
    def _regenerate_views(self):
        """One inherited form view with a page per tab, one inherited list view for list fields."""
        View = self.env['ir.ui.view'].sudo()
        tabs = self.env['axps.custom.tab'].sudo().search([])
        pages = []
        for tab in tabs:
            nodes = [f._field_node() for f in tab.field_ids.sorted(lambda f: (f.sequence, f.id)) if f.field_id]
            xmlids = tab.group_ids.get_external_id()
            groups = ','.join(xmlids[g.id] for g in tab.group_ids if xmlids.get(g.id))
            body = '<group name="axps_tab_%s_fields">%s</group>' % (tab.id, ''.join(nodes)) if nodes else \
                '<p class="text-muted">%s</p>' % escape(_('No field yet.'))
            pages.append('<page string="%s" name="axps_tab_%s"%s>%s</page>' % (
                escape(tab.name), tab.id, ' groups="%s"' % groups if groups else '', body))
        form = View.env.ref(FORM_VIEW, raise_if_not_found=False)
        if form:
            form.write({
                'arch_db': '<data><xpath expr="//notebook" position="inside">%s</xpath></data>' % ''.join(pages),
                'active': bool(pages),
            })
        list_fields = self.sudo().search([('show_in_list', '=', True), ('field_id', '!=', False)])
        nodes = ''.join(f._field_node(for_list=True) for f in list_fields)
        tree = View.env.ref(LIST_VIEW, raise_if_not_found=False)
        if tree:
            tree.write({
                'arch_db': '<data><xpath expr="//field[@name=\'name\']" position="after">%s</xpath></data>' % nodes,
                'active': bool(nodes),
            })

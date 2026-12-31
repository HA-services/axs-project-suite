from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class ProjectDocument(models.Model):
    _name = 'axps.document'
    _description = 'Project Document'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'expiry_date, id desc'

    name = fields.Char(required=True, tracking=True)
    file = fields.Binary('File', attachment=True, required=True)
    filename = fields.Char('File Name')
    mimetype = fields.Char(compute='_compute_mimetype')
    project_id = fields.Many2one('project.project', 'Project', index=True, ondelete='cascade', tracking=True)
    task_id = fields.Many2one('project.task', 'Task', index=True, ondelete='cascade', tracking=True)
    partner_id = fields.Many2one('res.partner', 'Customer', compute='_compute_partner', store=True)
    company_id = fields.Many2one('res.company', compute='_compute_partner', store=True)
    description = fields.Text()
    expiry_date = fields.Date('Expiry Date', tracking=True)
    notify = fields.Boolean('Expiry Reminder', tracking=True,
                            help='Send a reminder before the expiry date (days set in the settings).')
    notify_on_expiry = fields.Boolean('Notify on Expiry Date', default=True)
    notify_customer = fields.Boolean('Customer Only', help='Send the reminders to the customer only.')
    notify_partner_ids = fields.Many2many('res.partner', 'axps_document_partner_rel', 'document_id', 'partner_id',
                                          'Notify')
    reminder_sent = fields.Boolean('Reminder Sent', copy=False, readonly=True)
    expiry_sent = fields.Boolean('Expiry Notice Sent', copy=False, readonly=True)
    state = fields.Selection([('valid', 'Valid'), ('expiring', 'Expiring Soon'), ('expired', 'Expired'),
                              ('none', 'No Expiry')], compute='_compute_state', string='Validity',
                             search='_search_state')
    days_left = fields.Integer(compute='_compute_state')

    @api.depends('filename')
    def _compute_mimetype(self):
        for document in self:
            name = (document.filename or '').lower()
            document.mimetype = 'application/pdf' if name.endswith('.pdf') else (
                'image' if name.rsplit('.', 1)[-1] in ('png', 'jpg', 'jpeg', 'gif', 'webp') else 'other')

    @api.depends('project_id.partner_id', 'task_id.partner_id', 'project_id.company_id', 'task_id.company_id')
    def _compute_partner(self):
        for document in self:
            document.partner_id = document.task_id.partner_id or document.task_id.project_id.partner_id \
                or document.project_id.partner_id
            document.company_id = document.task_id.company_id or document.project_id.company_id

    @api.depends('expiry_date')
    def _compute_state(self):
        today = fields.Date.context_today(self)
        for document in self:
            company = document.company_id or self.env.company
            if not document.expiry_date:
                document.state, document.days_left = 'none', 0
                continue
            document.days_left = (document.expiry_date - today).days
            if document.days_left < 0:
                document.state = 'expired'
            elif document.days_left <= company.axps_doc_notice_days:
                document.state = 'expiring'
            else:
                document.state = 'valid'

    def _search_state(self, operator, value):
        today = fields.Date.context_today(self)
        soon = today + timedelta(days=self.env.company.axps_doc_notice_days)
        domains = {
            'none': [('expiry_date', '=', False)],
            'expired': [('expiry_date', '<', today)],
            'expiring': [('expiry_date', '>=', today), ('expiry_date', '<=', soon)],
            'valid': [('expiry_date', '>', soon)],
        }
        if operator not in ('=', 'in', '!=', 'not in'):
            raise UserError(_('Unsupported search on validity.'))
        values = [value] if isinstance(value, str) else list(value or [])
        parts = [domains[v] for v in values if v in domains]
        if not parts:
            return [('id', '=', 0)] if operator in ('=', 'in') else []
        combined = ['|'] * (len(parts) - 1)
        for part in parts:
            combined += ['&'] * (len(part) - 1) + part
        ids = self.search(combined).ids
        return [('id', 'not in' if operator in ('!=', 'not in') else 'in', ids)]

    @api.constrains('project_id', 'task_id')
    def _check_owner(self):
        for document in self:
            if not document.project_id and not document.task_id:
                raise ValidationError(_('A document belongs to a project or a task.'))

    @api.onchange('task_id')
    def _onchange_task(self):
        if self.task_id and not self.project_id:
            self.project_id = self.task_id.project_id

    def _recipients(self):
        self.ensure_one()
        if self.notify_customer:
            return self.partner_id
        return self.notify_partner_ids | self.partner_id

    def action_send_notice(self, kind='reminder'):
        template = self.env.ref('axs_project_suite.mail_template_document_expiry')
        sent = self.browse()
        for document in self:
            partners = document._recipients()
            if not partners:
                continue
            record = document.with_context(axps_kind=kind)
            if hasattr(record, 'message_post_with_source'):
                record.message_post_with_source(template, subtype_xmlid='mail.mt_comment', partner_ids=partners.ids)
            else:
                record.message_post_with_template(template.id, composition_mode='comment', partner_ids=partners.ids,
                                                  subtype_id=self.env.ref('mail.mt_comment').id)
            sent |= document
        return sent

    def action_send_now(self):
        sent = self.action_send_notice('manual')
        if not sent:
            raise UserError(_('Add the people to notify, or a customer on the project, first.'))
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'message': _('Expiry notice sent.'), 'type': 'success', 'sticky': False},
        }

    def action_open_file(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'target': 'new',
                'url': '/web/content/%s/%s/file/%s' % (self._name, self.id, self.filename or 'file')}

    @api.model
    def _cron_expiry_notices(self):
        today = fields.Date.context_today(self)
        longest = max(self.env['res.company'].search([]).mapped('axps_doc_notice_days') or [0])
        candidates = self.search([('expiry_date', '!=', False), ('expiry_date', '<=', today + timedelta(days=longest)),
                                  '|', ('reminder_sent', '=', False), ('expiry_sent', '=', False)])
        groups = {}
        for document in candidates:
            company = document.company_id or self.env.company
            groups[company] = groups.get(company, self.browse()) | document
        for company, documents in groups.items():
            soon = today + timedelta(days=company.axps_doc_notice_days)
            reminders = documents.filtered(lambda d: d.notify and not d.reminder_sent and today < d.expiry_date <= soon)
            reminders.action_send_notice('reminder').write({'reminder_sent': True})
            expired = documents.filtered(lambda d: d.notify_on_expiry and not d.expiry_sent and d.expiry_date <= today)
            expired.action_send_notice('expired').write({'expiry_sent': True})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('project_id') and vals.get('task_id'):
                vals['project_id'] = self.env['project.task'].browse(vals['task_id']).project_id.id
            if not vals.get('project_id') and not vals.get('task_id'):
                raise ValidationError(_('A document belongs to a project or a task.'))
        records = super().create(vals_list)
        records._axps_name_attachments()
        return records

    def write(self, vals):
        if 'expiry_date' in vals:
            vals = dict(vals, reminder_sent=False, expiry_sent=False)
        res = super().write(vals)
        if 'file' in vals or 'filename' in vals:
            self._axps_name_attachments()
        return res

    def _axps_name_attachments(self):
        """Give the stored file its real file name, so it reads well in emails and downloads."""
        attachments = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', self._name), ('res_id', 'in', self.ids), ('res_field', '=', 'file')])
        for attachment in attachments:
            document = self.browse(attachment.res_id)
            name = document.filename or document.name
            if name and attachment.name != name:
                attachment.name = name

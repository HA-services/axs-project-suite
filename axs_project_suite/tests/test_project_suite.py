import base64
import io
import time as clock
import zipfile
from datetime import date, datetime, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user

from odoo.addons.axs_project_suite.models.tools import has_state


def file_bytes(value):
    return value.content if hasattr(value, 'content') else base64.b64decode(value)


@tagged('post_install', '-at_install', 'axs_project_suite')
class SuiteCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'UTC'
        cls.company = cls.env.company
        cls.Project = cls.env['project.project']
        cls.Task = cls.env['project.task']
        Stage = cls.env['project.task.type']
        cls.stage_new = Stage.create({'name': 'AXPS New', 'sequence': 1})
        cls.stage_review = Stage.create({'name': 'AXPS Review', 'sequence': 2})
        cls.stage_done = Stage.create({'name': 'AXPS Done', 'sequence': 3, 'fold': True})
        cls.stages = cls.stage_new | cls.stage_review | cls.stage_done
        cls.customer = cls.env['res.partner'].create({'name': 'AXPS Customer', 'email': 'customer@example.com'})
        cls.project = cls.Project.create({'name': 'AXPS Website', 'partner_id': cls.customer.id,
                                          'type_ids': [(6, 0, cls.stages.ids)]})
        cls.manager = new_test_user(cls.env, login='axps_manager', name='AXPS Manager', email='manager@example.com',
                                    groups='project.group_project_manager,hr_timesheet.group_hr_timesheet_approver')
        cls.worker = new_test_user(cls.env, login='axps_worker', name='AXPS Worker', email='worker@example.com',
                                   groups='project.group_project_user,hr_timesheet.group_hr_timesheet_user')
        cls.other = new_test_user(cls.env, login='axps_other', name='AXPS Other', email='other@example.com',
                                  groups='project.group_project_user,hr_timesheet.group_hr_timesheet_user')
        Employee = cls.env['hr.employee']
        Employee.create({'name': 'AXPS Worker', 'user_id': cls.worker.id})
        Employee.create({'name': 'AXPS Other', 'user_id': cls.other.id})
        Employee.create({'name': 'AXPS Manager', 'user_id': cls.manager.id})
        cls.project.message_subscribe(partner_ids=(cls.worker | cls.other | cls.manager).partner_id.ids)

    def task(self, name='AXPS Task', **values):
        values.setdefault('project_id', self.project.id)
        values.setdefault('stage_id', self.stage_new.id)
        return self.Task.create(dict(values, name=name))

    def close(self, task):
        if has_state(self.env):
            task.write({'state': '1_done'})
        else:
            task.write({'stage_id': self.stage_done.id})

    def cancel(self, task):
        if has_state(self.env):
            task.write({'state': '1_canceled'})
        else:
            task.write({'stage_id': self.stage_done.id})

    def deadline(self, days):
        value = fields.Date.context_today(self.Task) + timedelta(days=days)
        return value if not has_state(self.env) else datetime.combine(value, datetime.min.time())


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestProjects(SuiteCase):

    def test_priority_category_team(self):
        category = self.env['axps.project.category'].create({'name': 'AXPS Implementation'})
        team = self.env['axps.project.team'].create({'name': 'AXPS Team', 'leader_id': self.manager.id,
                                                     'member_ids': [(6, 0, self.worker.ids)]})
        self.project.write({'axps_priority': '3', 'axps_priority_to_tasks': True, 'axps_category_id': category.id,
                            'axps_team_id': team.id})
        task = self.task()
        self.assertEqual(task.axps_priority, '3')
        self.assertEqual(self.task(axps_priority='0').axps_priority, '0')
        self.assertEqual((task.axps_category_id, task.axps_team_id), (category, team))
        self.assertEqual((category.project_count, team.project_count, team.member_count), (1, 1, 2))
        self.assertEqual(self.Task.search_count([('axps_team_id', '=', team.id)]), 2)
        self.assertEqual(team.action_open_projects()['domain'], [('axps_team_id', '=', team.id)])
        self.project.axps_priority_to_tasks = False
        self.assertEqual(self.task().axps_priority, '1')

    def test_stage_templates_and_mass_stages(self):
        extra = self.env['project.task.type'].create({'name': 'AXPS QA'})
        template = self.env['axps.stage.template'].create({'name': 'AXPS Delivery', 'stage_ids': [(6, 0, (self.stage_new | extra).ids)]})
        project = self.Project.create({'name': 'AXPS Templated', 'axps_stage_template_id': template.id})
        self.assertTrue(set((self.stage_new | extra).ids) <= set(project.type_ids.ids))
        template.is_default = True
        self.assertIn(extra, self.Project.create({'name': 'AXPS Default'}).type_ids)
        with self.assertRaises(ValidationError):
            self.env['axps.stage.template'].create({'name': 'AXPS Second', 'stage_ids': [(6, 0, extra.ids)],
                                                     'is_default': True})
        wizard = self.env['axps.mass.project.stages'].with_context(
            active_model='project.project', active_ids=project.ids).create({'mode': 'add', 'stage_ids': [(6, 0, self.stage_done.ids)]})
        wizard.action_apply()
        self.assertIn(self.stage_done, project.type_ids)
        self.task('In QA', project_id=project.id, stage_id=extra.id)
        wizard = self.env['axps.mass.project.stages'].create({'project_ids': [(6, 0, project.ids)], 'mode': 'replace',
                                                               'stage_ids': [(6, 0, self.stage_done.ids)]})
        with self.assertRaises(UserError):
            wizard.action_apply()
        wizard.stage_ids = extra | self.stage_done
        wizard.action_apply()
        self.assertEqual(set(project.type_ids.ids), set((extra | self.stage_done).ids))

    def test_overview_counts(self):
        open_task = self.task(date_deadline=self.deadline(-3))
        done = self.task('Done')
        self.close(done)
        self.env['account.analytic.line'].create({'name': 'Work', 'project_id': self.project.id, 'task_id': open_task.id,
                                                   'employee_id': self.env['hr.employee'].search([('user_id', '=', self.worker.id)]).id,
                                                   'unit_amount': 2.5})
        hours = 'allocated_hours' if 'allocated_hours' in self.Task._fields else 'planned_hours'
        open_task[hours] = 6
        milestones = self.env['project.milestone'].create([{'name': 'M1', 'project_id': self.project.id},
                                                           {'name': 'M2', 'project_id': self.project.id}])
        milestones[0].axps_state = 'done'
        self.env['axps.document'].create({'name': 'Contract', 'file': base64.b64encode(b'x').decode(), 'filename': 'c.pdf',
                                          'project_id': self.project.id})
        self.project.invalidate_recordset() if hasattr(self.project, 'invalidate_recordset') else None
        project = self.project
        self.assertEqual(project.axps_open_task_count, 1)
        self.assertEqual(project.axps_overdue_count, 1)
        self.assertEqual(project.axps_logged_hours, 2.5)
        self.assertEqual(project.axps_allocated_hours, 6.0)
        self.assertEqual(project.axps_milestone_progress, 50.0)
        self.assertEqual(project.axps_document_count, 1)
        self.assertEqual(project.action_axps_overdue_tasks()['domain'][1], ('axps_is_overdue', '=', True))


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestChecklists(SuiteCase):

    def test_checklist_progress(self):
        template = self.env['axps.checklist.template'].create({'name': 'AXPS Launch', 'apply_to': 'both', 'line_ids': [
            (0, 0, {'name': 'DNS'}), (0, 0, {'name': 'SSL'}), (0, 0, {'name': 'Backups'}), (0, 0, {'name': 'Analytics'})]})
        task = self.task()
        lines = task.action_axps_apply_checklist(template)
        self.assertEqual((task.axps_checklist_count, task.axps_checklist_progress), (4, 0.0))
        lines[0].with_user(self.worker).action_done()
        self.assertEqual(lines[0].done_by_id, self.worker)
        lines[1].action_cancel()
        self.assertEqual((task.axps_checklist_count, task.axps_checklist_progress), (3, 33.3))
        lines[0].action_reset()
        self.assertFalse(lines[0].done_by_id)
        self.project.action_axps_apply_checklist(template)
        self.assertEqual(self.project.axps_checklist_count, 4)
        self.assertEqual(lines[0].scope_project_id, self.project)
        with self.assertRaises(ValidationError):
            self.env['axps.checklist.line'].create({'name': 'Both', 'task_id': task.id, 'project_id': self.project.id})
        wizard = self.env['axps.checklist.apply'].with_user(self.worker).create({
            'res_model': 'project.task', 'res_id': task.id, 'template_id': template.id})
        wizard.action_apply()
        self.assertEqual(len(task.axps_checklist_ids), 8)

    def test_checklist_import(self):
        task = self.task()
        csv = 'Item;Description\nKick-off;With the customer\nSign-off;\n\n'
        wizard = self.env['axps.checklist.import'].create({
            'res_model': 'project.task', 'res_id': task.id, 'filename': 'list.csv',
            'file': base64.b64encode(csv.encode()).decode(), 'save_template': 'AXPS Imported'})
        wizard.action_import()
        self.assertEqual(task.axps_checklist_ids.mapped('name'), ['Kick-off', 'Sign-off'])
        self.assertEqual(task.axps_checklist_ids[0].description, 'With the customer')
        template = self.env['axps.checklist.template'].search([('name', '=', 'AXPS Imported')])
        self.assertEqual(template.item_count, 2)
        import xlsxwriter
        output = io.BytesIO()
        book = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = book.add_worksheet()
        for row, values in enumerate([['Item', 'Description'], ['Deploy', 'Production'], ['Train', '']]):
            sheet.write_row(row, 0, values)
        book.close()
        wizard = self.env['axps.checklist.import'].create({
            'res_model': 'project.project', 'res_id': self.project.id, 'filename': 'list.xlsx',
            'file': base64.b64encode(output.getvalue()).decode()})
        wizard.action_import()
        self.assertEqual(self.project.axps_checklist_ids.mapped('name'), ['Deploy', 'Train'])
        with self.assertRaises(UserError):
            self.env['axps.checklist.import'].create({'filename': 'list.txt', 'file': base64.b64encode(b'x').decode()}).action_import()
        with self.assertRaises(UserError):
            self.env['axps.checklist.import'].create({'filename': 'e.csv', 'file': base64.b64encode(b'Item\n').decode()}).action_import()
        self.assertIn('/web/content/', self.env['axps.checklist.import'].create(
            {'filename': 'x.csv', 'file': base64.b64encode(b'a').decode()}).action_sample()['url'])

    def test_task_templates(self):
        checklist = self.env['axps.checklist.template'].create({'name': 'AXPS QA list', 'line_ids': [(0, 0, {'name': 'Test'})]})
        tag = self.env['project.tags'].create({'name': 'AXPS Onboarding'})
        template = self.env['axps.task.template'].create({'name': 'AXPS Onboarding', 'line_ids': [
            (0, 0, {'name': 'Kick-off', 'sequence': 1, 'user_ids': [(6, 0, self.worker.ids)], 'tag_ids': [(6, 0, tag.ids)],
                    'deadline_days': 5, 'allocated_hours': 3, 'priority': '1', 'checklist_template_id': checklist.id}),
            (0, 0, {'name': 'Setup', 'sequence': 2}),
        ]})
        template.line_ids[1].parent_line_id = template.line_ids[0]
        # Opened from the project form, the wizard carries default_project_id in its context.
        wizard = self.env['axps.generate.tasks'].with_user(self.manager).with_context(
            default_project_id=self.project.id).create({
            'project_id': self.project.id, 'template_id': template.id, 'start_date': date(2025, 6, 2)})
        action = wizard.action_generate()
        tasks = self.Task.search(action['domain'])
        kickoff = tasks.filtered(lambda t: t.name == 'Kick-off')
        setup = tasks.filtered(lambda t: t.name == 'Setup')
        self.assertEqual(len(tasks), 2)
        self.assertEqual(setup.parent_id, kickoff)
        self.assertEqual((kickoff.user_ids, kickoff.tag_ids, kickoff.priority), (self.worker, tag, '1'))
        deadline = kickoff.date_deadline.date() if isinstance(kickoff.date_deadline, datetime) else kickoff.date_deadline
        self.assertEqual(deadline, date(2025, 6, 7))
        self.assertEqual(kickoff.axps_checklist_ids.mapped('name'), ['Test'])
        hours = 'allocated_hours' if 'allocated_hours' in self.Task._fields else 'planned_hours'
        self.assertEqual(kickoff[hours], 3)
        with self.assertRaises(UserError):
            self.env['axps.generate.tasks'].with_user(self.worker).create({
                'project_id': self.project.id, 'template_id': template.id}).action_generate()
        template.active = False
        with self.assertRaises(UserError):
            template._generate(self.project)


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestTimer(SuiteCase):

    def test_timer_flow(self):
        task = self.task().with_user(self.worker)
        task.action_axps_timer_start()
        self.assertTrue(task.axps_timer_running)
        self.assertTrue(task.action_axps_timer_start())
        other = self.task('Other').with_user(self.worker)
        with self.assertRaises(UserError):
            other.action_axps_timer_start()
        state = self.env['axps.task.timer'].with_user(self.worker).get_running()
        self.assertEqual((state['running'], state['task_id'], state['enabled']), (True, task.id, True))
        timer = self.env['axps.task.timer'].with_user(self.worker)._running_for()
        with self.assertRaises(AccessError):
            timer.write({'start': timer.start - timedelta(hours=5)})
        timer.with_user(self.manager).write({'start': fields.Datetime.now() - timedelta(minutes=50)})
        self.company.write({'axps_timer_rounding': 15, 'axps_timer_minimum': 1})
        action = task.action_axps_timer_stop()
        wizard = self.env['axps.timer.stop'].with_user(self.worker).with_context(action['context']).create(
            {'description': 'Wireframes'})
        wizard.action_stop()
        line = timer.timesheet_id
        self.assertEqual((line.unit_amount, line.name, line.task_id), (1.0, 'Wireframes', task))
        self.assertFalse(task.axps_timer_running)
        self.assertFalse(self.env['axps.task.timer'].with_user(self.worker).get_running()['running'])
        with self.assertRaises(UserError):
            task.action_axps_timer_stop()

    def test_timer_rules(self):
        task = self.task()
        task.with_user(self.worker).action_axps_timer_start()
        timer = self.env['axps.task.timer'].search([('task_id', '=', task.id)])
        stop = self.env['axps.timer.stop'].with_user(self.other).create({'timer_id': timer.id})
        with self.assertRaises(Exception):
            stop.action_stop()
        self.assertFalse(self.env['axps.task.timer'].with_user(self.other).search([('id', '=', timer.id)]))
        self.company.write({'axps_timer_rounding': 0, 'axps_timer_minimum': 10})
        self.assertAlmostEqual(timer._rounded_hours(0.01), 10 / 60)
        self.assertAlmostEqual(timer._rounded_hours(0.5), 0.5)
        self.env['axps.timer.stop'].with_user(self.worker).create({'timer_id': timer.id}).action_discard()
        self.assertFalse(timer.exists())
        plain = new_test_user(self.env, login='axps_plain', groups='project.group_project_user')
        with self.assertRaises(Exception):
            task.with_user(plain).action_axps_timer_start()
        self.assertFalse(self.env['axps.task.timer'].with_user(plain).get_running()['enabled'])
        with self.assertRaises(UserError):
            self.Task.create({'name': 'No project'}).with_user(self.worker).action_axps_timer_start()


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestTaskRules(SuiteCase):

    def test_auto_assignment(self):
        self.stage_review.axps_user_ids = self.other
        task = self.task(user_ids=[(6, 0, self.worker.ids)])
        task.stage_id = self.stage_review
        self.assertEqual(task.user_ids, self.worker | self.other)
        self.company.axps_auto_assign_mode = 'replace'
        task2 = self.task(user_ids=[(6, 0, self.worker.ids)])
        task2.stage_id = self.stage_review
        self.assertEqual(task2.user_ids, self.other)
        created = self.task('Created in review', stage_id=self.stage_review.id)
        self.assertEqual(created.user_ids, self.other)

    def test_subtask_rules(self):
        parent = self.task('Parent')
        child = self.task('Child', parent_id=parent.id)
        with self.assertRaises(UserError):
            self.close(parent)
        self.close(child)
        self.close(parent)
        self.company.axps_block_parent_close = False
        parent2 = self.task('Parent 2')
        child2 = self.task('Child 2', parent_id=parent2.id)
        self.cancel(parent2)
        if has_state(self.env):
            self.assertEqual(child2.state, '1_canceled')
        else:
            self.assertEqual(child2.stage_id, self.stage_done)
        self.company.axps_close_subtasks = False
        parent3 = self.task('Parent 3')
        child3 = self.task('Child 3', parent_id=parent3.id)
        self.cancel(parent3)
        if has_state(self.env):
            self.assertNotEqual(child3.state, '1_canceled')
        else:
            self.assertEqual(child3.stage_id, self.stage_new)

    def test_overdue_and_reminders(self):
        late = self.task('Late', user_ids=[(6, 0, self.worker.ids)], date_deadline=self.deadline(-3))
        recent = self.task('Recent', user_ids=[(6, 0, self.worker.ids)], date_deadline=self.deadline(-1))
        self.task('Future', user_ids=[(6, 0, self.worker.ids)], date_deadline=self.deadline(4))
        closed = self.task('Closed', date_deadline=self.deadline(-9))
        self.close(closed)
        self.assertEqual((late.axps_is_overdue, late.axps_overdue_days), (True, 3))
        self.assertFalse(closed.axps_is_overdue)
        found = self.Task.search([('axps_is_overdue', '=', True), ('project_id', '=', self.project.id)])
        self.assertEqual(found, late | recent)
        self.company.axps_overdue_days = 2
        found = self.Task.search([('axps_is_overdue', '=', True), ('project_id', '=', self.project.id)])
        self.assertEqual(found, late)
        self.assertFalse(self.Task.search([('axps_is_overdue', '!=', True), ('id', '=', late.id)]))
        Mail = self.env['mail.mail']
        before = Mail.search([]).ids
        self.Task._cron_overdue_reminders()
        mails = Mail.search([('id', 'not in', before), ('email_to', 'ilike', 'worker@example.com')])
        self.assertEqual(len(mails), 1)
        self.assertIn('Late', mails.body_html)
        self.company.axps_overdue_digest = False
        messages = late.message_ids
        self.Task._cron_overdue_reminders()
        self.assertTrue(late.message_ids - messages)
        start = self.task('Starts', user_ids=[(6, 0, self.worker.ids)],
                          axps_start_date=fields.Date.context_today(self.Task) + timedelta(days=1))
        later = self.task('Starts later', user_ids=[(6, 0, self.worker.ids)],
                          axps_start_date=fields.Date.context_today(self.Task) + timedelta(days=5))
        messages = start.message_ids
        self.Task._cron_start_reminders()
        self.assertTrue(start.axps_start_notified)
        self.assertFalse(later.axps_start_notified)
        self.assertIn('Starts', (start.message_ids - messages)[0].body)
        start.axps_start_date = fields.Date.context_today(self.Task) + timedelta(days=1)
        self.assertFalse(start.axps_start_notified)

    def test_mass_update(self):
        tag = self.env['project.tags'].create({'name': 'AXPS Urgent'})
        other_project = self.Project.create({'name': 'AXPS Other', 'type_ids': [(6, 0, self.stages.ids)]})
        tasks = self.task('A', user_ids=[(6, 0, self.worker.ids)]) | self.task('B', user_ids=[(6, 0, [])])
        Wizard = self.env['axps.mass.task.update'].with_user(self.worker).with_context(active_model='project.task',
                                                                                     active_ids=tasks.ids)
        with self.assertRaises(UserError):
            Wizard.create({}).action_apply()
        Wizard.create({'update_users': True, 'user_mode': 'add', 'user_ids': [(6, 0, self.other.ids)],
                       'update_tags': True, 'tag_ids': [(6, 0, tag.ids)], 'update_priority': True,
                       'axps_priority': '3', 'update_deadline': True, 'date_deadline': date(2030, 1, 15),
                       'update_start': True, 'start_date': date(2030, 1, 2), 'update_stage': True,
                       'stage_id': self.stage_review.id}).action_apply()
        self.assertEqual(tasks[0].user_ids, self.worker | self.other)
        self.assertEqual(tasks[1].user_ids, self.other)
        self.assertTrue(all(t.tag_ids == tag and t.axps_priority == '3' and t.stage_id == self.stage_review for t in tasks))
        self.assertEqual(tasks[0].axps_start_date, date(2030, 1, 2))
        Wizard.create({'update_users': True, 'user_mode': 'remove', 'user_ids': [(6, 0, self.other.ids)],
                       'update_project': True, 'project_id': other_project.id}).action_apply()
        self.assertEqual(tasks[0].user_ids, self.worker)
        self.assertTrue(all(t.project_id == other_project for t in tasks))
        Wizard.create({'update_users': True, 'user_mode': 'replace', 'user_ids': [(6, 0, self.other.ids)]}).action_apply()
        self.assertTrue(all(t.user_ids == self.other for t in tasks))

    def test_send_email_and_exports(self):
        task = self.task('Mail me', partner_id=self.customer.id)
        self.env['ir.attachment'].create({'name': 'brief.txt', 'raw': b'brief', 'res_model': 'project.task',
                                          'res_id': task.id})
        self.env['axps.document'].create({'name': 'Spec', 'file': base64.b64encode(b'spec').decode(), 'filename': 'spec.pdf',
                                          'task_id': task.id, 'project_id': self.project.id})
        action = task.action_axps_send_email()
        ctx = action['context']
        self.assertEqual(action['res_model'], 'mail.compose.message')
        self.assertEqual(len(ctx['axps_attachment_ids']), 2)
        self.assertEqual(ctx['default_template_id'], self.env.ref('axs_project_suite.mail_template_task_send').id)
        self.assertEqual(ctx['default_partner_ids'], self.customer.ids)
        composer = self.env['mail.compose.message'].with_context(ctx).create({})
        composer._action_send_mail() if hasattr(composer, '_action_send_mail') else composer.action_send_mail()
        message = task.message_ids.filtered(lambda m: m.message_type == 'comment')[:1]
        self.assertIn('Mail me', message.subject or message.body)
        self.assertEqual(len(message.attachment_ids), 2)
        self.assertEqual(sorted(message.attachment_ids.mapped('name')), ['brief.txt', 'spec.pdf'])
        result = (task | self.task('Second')).action_axps_export_excel()
        attachment = self.env['ir.attachment'].browse(int(result['url'].split('/')[-1].split('?')[0]))
        with zipfile.ZipFile(io.BytesIO(attachment.raw)) as book:
            strings = book.read('xl/sharedStrings.xml').decode()
        self.assertIn('Mail me', strings)
        self.assertIn('Second', strings)
        report = self.env['ir.actions.report']
        html = report._render_qweb_html('axs_project_suite.action_report_project_detail', self.project.ids)[0].decode()
        self.assertIn('AXPS Website', html)
        self.assertIn('Mail me', html)
        html = report._render_qweb_html('axs_project_suite.action_report_task_detail', task.ids)[0].decode()
        self.assertIn('Mail me', html)


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestDocumentsMilestones(SuiteCase):

    def doc(self, days, **values):
        today = fields.Date.context_today(self.Task)
        values.setdefault('project_id', self.project.id)
        return self.env['axps.document'].create(dict({
            'name': 'Doc %s' % days, 'file': base64.b64encode(b'pdf').decode(), 'filename': 'doc.pdf',
            'expiry_date': today + timedelta(days=days) if days is not None else False}, **values))

    def test_documents(self):
        self.company.axps_doc_notice_days = 7
        expired, soon, later, none = self.doc(-1), self.doc(3, notify=True), self.doc(30, notify=True), self.doc(None)
        self.assertEqual([d.state for d in (expired, soon, later, none)], ['expired', 'expiring', 'valid', 'none'])
        Doc = self.env['axps.document']
        self.assertEqual(Doc.search([('state', '=', 'expiring'), ('id', 'in', (expired | soon | later | none).ids)]), soon)
        self.assertEqual(Doc.search([('state', 'in', ['expired', 'none']), ('id', 'in', (expired | soon | later | none).ids)]),
                         expired | none)
        self.assertEqual(soon.partner_id, self.customer)
        messages = soon.message_ids
        Doc._cron_expiry_notices()
        self.assertTrue(soon.reminder_sent)
        self.assertFalse(later.reminder_sent)
        self.assertTrue(expired.expiry_sent)
        notice = soon.message_ids - messages
        self.assertIn(self.customer, notice.partner_ids)
        Doc._cron_expiry_notices()
        self.assertEqual(len(soon.message_ids - messages), 1)
        soon.expiry_date = soon.expiry_date + timedelta(days=1)
        self.assertFalse(soon.reminder_sent)
        lonely = self.doc(2, project_id=self.Project.create({'name': 'No customer'}).id)
        with self.assertRaises(UserError):
            lonely.action_send_now()
        lonely.notify_partner_ids = self.worker.partner_id
        self.assertEqual(lonely.action_send_now()['params']['type'], 'success')
        soon.write({'notify_customer': True, 'notify_partner_ids': [(6, 0, self.worker.partner_id.ids)]})
        self.assertEqual(soon._recipients(), self.customer)
        with self.assertRaises(ValidationError):
            Doc.create({'name': 'Orphan', 'file': base64.b64encode(b'x').decode()})
        task = self.task()
        on_task = Doc.new({'name': 'x', 'task_id': task.id})
        on_task._onchange_task()
        self.assertEqual(on_task.project_id, self.project)
        self.assertEqual(self.project.action_axps_documents()['context']['default_project_id'], self.project.id)
        self.assertIn('/web/content/axps.document/', soon.action_open_file()['url'])

    def test_document_access(self):
        private = self.Project.create({'name': 'AXPS Private', 'privacy_visibility': 'followers'})
        private.message_unsubscribe(partner_ids=self.other.partner_id.ids)
        document = self.doc(5, project_id=private.id)
        line = self.env['axps.checklist.line'].create({'name': 'Secret', 'project_id': private.id})
        self.assertFalse(self.env['axps.document'].with_user(self.other).search([('id', '=', document.id)]))
        self.assertFalse(self.env['axps.checklist.line'].with_user(self.other).search([('id', '=', line.id)]))
        self.assertTrue(self.env['axps.document'].with_user(self.manager).search([('id', '=', document.id)]))
        public = self.doc(5)
        self.assertTrue(self.env['axps.document'].with_user(self.other).search([('id', '=', public.id)]))

    def test_milestones(self):
        Milestone = self.env['project.milestone']
        today = fields.Date.context_today(Milestone)
        old = Milestone.create({'name': 'Old', 'project_id': self.project.id, 'deadline': today - timedelta(days=2)})
        due = Milestone.create({'name': 'Due', 'project_id': self.project.id, 'deadline': today})
        done = Milestone.create({'name': 'Done', 'project_id': self.project.id, 'is_reached': True})
        self.assertEqual((old.axps_expiry, due.axps_expiry, done.axps_expiry, done.axps_state),
                         ('expired', 'today', 'reached', 'done'))
        self.assertEqual(Milestone.search([('axps_expiry', '=', 'expired'), ('project_id', '=', self.project.id)]), old)
        old.axps_state = 'done'
        self.assertTrue(old.is_reached)
        old.is_reached = False
        self.assertEqual(old.axps_state, 'progress')
        task = self.task(milestone_id=due.id)
        self.assertEqual(self.Task.search(due.action_axps_tasks()['domain']), task)


@tagged('post_install', '-at_install', 'axs_project_suite')
class TestCustomFields(SuiteCase):

    def test_custom_fields(self):
        Field = self.env['axps.custom.field']
        tab = self.env['axps.custom.tab'].create({'name': 'Contract'})
        specs = [
            ('Contract Number', 'char', {'show_in_list': True, 'tracking': True}),
            ('Client Email', 'email', {}), ('Budget', 'float', {}), ('Effort', 'float_time', {}),
            ('Kick-off', 'date', {}), ('Contract Level', 'selection', {'selection_values': 'Bronze\nSilver\nGold', 'radio': True}),
            ('Account Manager', 'many2one', {'model_id': self.env['ir.model']._get('res.users').id}),
            ('Stakeholders', 'many2many', {'model_id': self.env['ir.model']._get('res.partner').id, 'checkboxes': True}),
            ('Signed Files', 'attachments', {}), ('Satisfaction', 'priority', {}), ('Label Color', 'color', {}),
            ('Signature', 'signature', {}), ('Approved', 'boolean', {}),
        ]
        records = Field
        for label, kind, extra in specs:
            records |= Field.create(dict(extra, label=label, field_type=kind, tab_id=tab.id))
        names = records.mapped('name')
        self.assertTrue(all(n.startswith('x_axps_') for n in names))
        self.assertTrue(all(n in self.env['project.task']._fields for n in names))
        level = records.filtered(lambda r: r.field_type == 'selection')
        self.assertEqual([s[1] for s in self.Task._fields[level.name].selection], ['Bronze', 'Silver', 'Gold'])
        arch = self.Task.get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('name="axps_tab_%s"' % tab.id, arch)
        for name in names:
            self.assertIn('name="%s"' % name, arch)
        self.assertIn('widget="radio"', arch)
        self.assertIn('widget="many2many_checkboxes"', arch)
        self.assertIn('widget="many2many_binary"', arch)
        self.assertIn('widget="signature"', arch)
        list_arch = self.Task.get_views([(False, 'list' if 'list' in str(self.env['ir.ui.view']._fields['type'].selection) else 'tree')])
        list_arch = list(list_arch['views'].values())[0]['arch']
        self.assertIn(records[0].name, list_arch)
        task = self.task()
        task.write({records[0].name: 'C-42', level.name: self.Task._fields[level.name].selection[2][0]})
        self.assertEqual(task[records[0].name], 'C-42')
        level.selection_values = 'Bronze\nSilver\nGold\nPlatinum'
        self.assertEqual(len(self.Task._fields[level.name].selection), 4)
        records[0].label = 'Contract Reference'
        self.assertEqual(records[0].field_id.field_description, 'Contract Reference')
        with self.assertRaises(UserError):
            records[0].field_type = 'integer'
        with self.assertRaises(ValidationError):
            Field.create({'label': 'No model', 'field_type': 'many2one', 'tab_id': tab.id})
        with self.assertRaises(ValidationError):
            Field.create({'label': 'No options', 'field_type': 'selection', 'tab_id': tab.id})
        with self.assertRaises(AccessError):
            Field.with_user(self.worker).create({'label': 'Hack', 'field_type': 'char', 'tab_id': tab.id})
        Field.with_user(self.manager).create({'label': 'By Manager', 'field_type': 'char', 'tab_id': tab.id})
        with self.assertRaises(UserError):
            tab.unlink()
        name = records[0].name
        records[0].unlink()
        self.assertNotIn(name, self.env['project.task']._fields)
        self.assertNotIn(name, self.Task.get_views([(False, 'form')])['views']['form']['arch'])
        tab.group_ids = self.env.ref('project.group_project_manager')
        self.assertIn('groups="project.group_project_manager"', self.env.ref(
            'axs_project_suite.view_task_form_custom_fields').arch_db)

    def test_settings_and_large(self):
        settings = self.env['res.config.settings'].create({'group_axps_timer': False, 'axps_overdue_days': 3})
        settings.execute()
        timer_group = self.env.ref('axs_project_suite.group_axps_timer')
        self.assertNotIn(timer_group, self.env.ref('base.group_user').implied_ids)
        self.assertEqual(self.company.axps_overdue_days, 3)
        self.env['res.config.settings'].create({'group_axps_timer': True}).execute()
        self.assertIn(timer_group, self.env.ref('base.group_user').implied_ids)
        with self.assertRaises(ValidationError):
            self.company.axps_timer_rounding = -5
        tasks = self.Task.create([{'name': 'Load %s' % i, 'project_id': self.project.id,
                                   'date_deadline': self.deadline(-(i % 9) - 1)} for i in range(400)])
        start = clock.time()
        overdue = self.Task.search_count([('axps_is_overdue', '=', True), ('project_id', '=', self.project.id)])
        tasks.action_axps_export_excel()
        self.assertEqual(overdue, len([i for i in range(400) if (i % 9) + 1 > 3]))
        self.assertLess(clock.time() - start, 30)

{
    'name': 'AXSync Project Suite',
    'version': '19.0.1.0.0',
    'summary': 'Project and task toolkit: checklists, task timer, templates, teams, categories, documents with '
               'expiry, custom task fields, mass updates, auto assignment, reminders and reports',
    'description': """
All-in-one project management toolkit for Odoo projects and tasks: project and task checklists with templates and
spreadsheet import, a task timer that records timesheets, task templates, project teams and categories, project and
task priority, stage templates and mass stage updates, auto assignment by stage, subtask rules, milestone stages,
project and task documents with expiry reminders, custom task fields and tabs, mass task updates, task emails,
start date and overdue reminders, project and task PDF reports and an Excel task export.
""",
    'category': 'Services/Project',
    'author': 'AXSync',
    'website': 'https://axsync.com',
    'support': 'hunain@axsync.com',
    'license': 'OPL-1',
    'price': 70.0,
    'currency': 'USD',
    'depends': ['project', 'hr_timesheet'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/data.xml',
        'data/mail_templates.xml',
        'report/report.xml',
        'report/report_templates.xml',
        'views/catalog_views.xml',
        'views/checklist_views.xml',
        'views/template_views.xml',
        'views/document_views.xml',
        'views/timer_views.xml',
        'views/custom_field_views.xml',
        'views/project_views.xml',
        'views/task_views.xml',
        'views/milestone_views.xml',
        'views/res_config_settings_views.xml',
        'wizard/wizard_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'axs_project_suite/static/src/scss/project_suite.scss',
            'axs_project_suite/static/src/js/timer_systray.js',
            'axs_project_suite/static/src/xml/timer_systray.xml',
        ],
    },
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
}

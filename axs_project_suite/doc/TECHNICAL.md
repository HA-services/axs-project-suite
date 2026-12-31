# AXSync Project Suite: Technical Guide

Module `axs_project_suite`, version 1.0.0, license OPL-1. Depends on `project` and `hr_timesheet`. No changes to
Odoo core files; everything is done through model inheritance, view inheritance and new models.

## Structure

| Path | Content |
|---|---|
| `models/tools.py` | Version helpers: task closed states, open domain, deadline as date, hours field, access check, binary values, grouped counts |
| `models/res_company.py`, `models/res_config_settings.py` | Company rules and settings, feature groups |
| `models/catalog.py` | `axps.project.category`, `axps.project.team`, `axps.stage.template` |
| `models/checklist.py` | `axps.checklist.template`, `axps.checklist.template.line`, `axps.checklist.line`, abstract `axps.checklist.mixin` |
| `models/templates.py` | `axps.task.template`, `axps.task.template.line` |
| `models/document.py` | `axps.document` with expiry status and notices |
| `models/timer.py` | `axps.task.timer` |
| `models/custom_field.py` | `axps.custom.tab`, `axps.custom.field`, generated views |
| `models/project.py`, `models/task.py`, `models/milestone.py` | Extensions of `project.project`, `project.task`, `project.task.type`, `project.milestone` |
| `wizard/wizards.py` | Mass task update, mass project stages, generate tasks, apply and import checklists, stop timer |
| `report/` | Project Detail and Task Detail QWeb reports, Excel export server action |
| `static/src/` | Top bar timer component (Owl), its template and styles |
| `tests/test_project_suite.py` | Server tests |

## Models and rules

**Checklists.** `axps.checklist.line` belongs to exactly one project or one task (constraint). `company_id` and
`scope_project_id` are stored for record rules. Done stamps `done_by_id` and `done_date`. Progress is the share of
done lines among lines not cancelled. Applying a template clears `default_*` context keys so that a caller context
(for example `default_project_id` from a project form) does not reach the lines.

**Templates.** `axps.task.template._generate(project, start_date)` creates tasks in line order; a line with
`parent_line_id` becomes a subtask of its parent's task. Deadlines are `start_date + deadline_days`. Inactive or
empty templates raise `UserError`. The wizard checks the project manager group.

**Stage templates.** Applied on project create and when the template changes. The mass stage wizard in replace mode
refuses when tasks are in stages that would be removed.

**Auto assignment.** `project.task.type.axps_user_ids`. On create and on stage change, users are added (command 4)
or set (command 6) according to the company mode.

**Subtask rules.** In `project.task.write`, a closing change (17+: `state` 1_done or 1_canceled; 16: folded stage)
on a task with open subtasks raises when the company blocks it; cancelling cascades to open subtasks when enabled.
Internal writes use the `axps_skip_rules` context.

**Overdue and start reminders.** `axps_is_overdue` is computed with a search method that accepts `=`, `!=`, `in`
and `not in`. Crons group tasks by `company_id or env.company` and use the company settings. The digest is one
`mail.mail` per user rendered from a QWeb template; otherwise a note is posted on each task with the assignees as
partners.

**Timer.** `axps.task.timer` with a SQL check `stop >= start`. `write` refuses `start`, `stop` and `user_id` unless the
user is a project manager or timesheet approver (or the stop wizard context is set). One running timer per user.
`_stop_and_log` creates an `account.analytic.line` for the user's employee with hours rounded up to the company
rounding and at least the minimum. `get_running` feeds the top bar component, which ticks every second, polls every
60 seconds and refreshes after actions.

**Documents.** `file` is an attachment field; the stored attachment is renamed to the document file name so emails
and downloads carry it. `state` (valid, expiring, expired, none) is computed and searchable. Changing the expiry date
resets the sent flags. The cron sends reminders and expiry notices once per document.

**Milestones.** `axps_state` (new, progress, done) is synced with `is_reached` both ways and grouped with all stages
shown. `axps_expiry` (expired, today) is searchable.

**Custom fields.** Creating an `axps.custom.field` creates a manual `ir.model.fields` named `x_axps_<slug>` on
`project.task` (selection values, many2many relation `<name>_rel`, tracking, help, required). Two inherited views
(`view_task_form_custom_fields`, `view_task_list_custom_fields`) are rewritten from the active tabs and fields on
every change. Changing the storage type or model is refused. Deleting a field regenerates the views, removes the
`ir.model.fields` and clears the registry caches for the running version. Only `group_axps_custom_fields` manages
them; many2one domains are checked with `safe_eval`.

## Security

Groups: `group_axps_checklist`, `group_axps_timer`, `group_axps_document`, `group_axps_team`, `group_axps_category`,
`group_axps_priority` (implied into internal users from the settings) and `group_axps_custom_fields` (implied by
project administrators).

Record rules: company rules on all suite models; checklist items and documents follow project visibility for project
users (project privacy, followers, assignees) with full access for project managers; timers own for project and
timesheet users, all for project managers and timesheet approvers. Each rule has one group, so the Odoo 20 access
conversion maps rules to access lines one to one.

## Scheduled actions

| Name | Method |
|---|---|
| Project Suite: overdue task reminders | `project.task._cron_overdue_reminders()` |
| Project Suite: task start reminders | `project.task._cron_start_reminders()` |
| Project Suite: document expiry notices | `axps.document._cron_expiry_notices()` |

## Version differences handled in the branches

| Topic | Handling |
|---|---|
| Task state | 17+ `state`; 16 folded stages |
| Hours | 17+ `allocated_hours`; 16 `planned_hours` |
| Deadline | 17+ datetime; 16 date |
| Views | 16 and 17 `tree`, kanban `kanban-box`, chatter markup; 16 `attrs` and settings layout overlay; 20 task card view |
| Composer | 16 `default_res_id`; 17+ `default_res_ids` |
| Read group | `_read_group` aggregates where available, otherwise `read_group` |
| Searches | 19+ `in` lists with booleans and ordered sets |
| Binary | 20 base64 strings or `raw` |
| Reports | `t-out` everywhere (required on 20) |
| Groups | 19+ `group_ids`, `user_ids` |
| Access | 20 `ir.access.csv` generated from the access list and rules |
| Caches | 20 `invalidate_ormcache('stable')`, 19 `clear_cache('stable')`, 16 to 18 `clear_caches()` |
| Owl | 20 `useProps` and proxies |
| Icons | 20 Material icon names |

## Tests

    odoo-bin -d <db> -u axs_project_suite --test-tags axs_project_suite --stop-after-init

18 tests: priorities, categories, teams, stage templates and mass stages, overview counts, checklists (progress,
states, templates, import of CSV and XLSX), task templates with subtasks and checklists, timer flow with rounding,
minimum and timesheet, timer rules and access, auto assignment, subtask rules, overdue and start reminders with the
digest, mass update, send by email with attachments, Excel export and both reports, documents with states, notices
and access, milestones, custom fields of all types with views, list columns, changes, deletion and access, settings
and a large data set.

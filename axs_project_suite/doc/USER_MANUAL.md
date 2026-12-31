# AXSync Project Suite: User Manual

Version 1.0.0 for Odoo 16, 17, 18, 19 and 20. Publisher: AXSync (https://axsync.com).

## 1. Product introduction

AXSync Project Suite brings the everyday tools of project teams into the standard Odoo Project app. Checklists on
projects and tasks, a task timer that writes timesheets, task templates, project teams, categories and priorities,
stage templates, automatic assignment by stage, project and task documents with expiry reminders, milestone stages,
custom task fields and tabs, mass updates, overdue and start date reminders, subtask rules, task emails with
attachments, and project and task reports in PDF and Excel.

Everything is added to the screens your team already uses. Projects, tasks, stages, milestones and timesheets stay
standard Odoo records, so reporting, portal sharing and the rest of Odoo keep working as before.

## 2. Product overview

| Area | What you get |
|---|---|
| Projects | Category, team, priority, stage template, checklist, Overview tab with live counts, documents, overdue tasks button, Generate Tasks |
| Tasks | Priority, start date, checklist, custom tabs and fields, timer, Send by Email, documents, PDF report, Excel export |
| Planning | Task templates with subtasks, checklists, assignees, tags, deadlines and hours; stage templates for new projects |
| Team work | Project teams with a leader and members, automatic assignment when a task enters a stage |
| Control | Overdue and start date reminders, subtask rules, mass update of tasks, mass update of project stages |
| Documents | Files on projects and tasks with expiry dates, reminder and expiry notices, customer notices |
| Milestones | New, In Progress and Complete stages, kanban by stage, expired and due today filters |
| Reporting | Project Detail and Task Detail PDF reports, Excel export, Timers, Checklist Items and Subtask Analysis |

## 3. Main benefits

- One place for the project routine: no separate apps for checklists, timers or documents.
- Fewer missed deadlines: assignees receive overdue and start date reminders without manual follow-up.
- Repeatable delivery: a template creates the same set of tasks, subtasks and checklists for every new job.
- Correct timesheets: the timer records time on the task with rounding and a minimum, and only managers change
  recorded times.
- Tailored task forms: managers add the fields the business needs without development.
- Each feature can be turned on or off in the settings, so teams only see what they use.

## 4. Complete feature list

1. Project checklist with New, Done and Cancelled items, progress, templates and CSV, XLSX or XLS import.
2. Task checklist with the same tools, shown on the task form, list and kanban card.
3. Checklist templates for projects, tasks or both.
4. Project priority (Low, Normal, High, Urgent) and task priority, with the option to give new tasks the priority
   of their project.
5. Project categories with colors and project counts.
6. Project teams with a leader and members, linked to projects.
7. Stage templates: a set of task stages created for every new project, with a default template.
8. Mass update of project stages (add or replace) from the project list.
9. Automatic assignment: users set on a task stage are added to, or replace, the assignees when a task enters it.
10. Task templates with ordered tasks, subtasks, assignees, tags, priority, deadline days, allocated hours and a
    checklist; Generate Tasks on the project for project managers.
11. Task timer started and stopped from the task form, the kanban card and the top bar, with the elapsed time
    always visible; stopping it records a timesheet line with a description.
12. Timer rounding (minutes) and minimum duration; only one running timer per user.
13. Only project managers and timesheet approvers change the start, stop or user of a timer.
14. Custom task tabs and custom task fields of 19 types, with widgets, list columns, tracking, help texts and
    group restrictions, created by authorised managers.
15. Mass update of tasks: assignees and tags (add, replace or remove), deadline, start date, stage, project and
    priority.
16. Send by Email on the task with an editable template and the task files and document files attached.
17. Task start date with a reminder a set number of days before.
18. Overdue reminders after a set number of days, as one summary email per user or as a note on each task.
19. Subtask rules: block closing a task with open subtasks, cancel open subtasks with their task, Subtask Analysis.
20. Project and task documents with expiry dates, validity status, reminders before expiry, expiry notices, customer
    notices and Send Now.
21. Milestone stages New, In Progress and Complete, with a kanban view, expired and due today filters, linked tasks.
22. Project Overview tab: open tasks, overdue tasks, logged and allocated hours, reached milestones, checklist done.
23. Project Detail and Task Detail PDF reports and an Excel export of selected tasks.
24. Reporting menus: Timers, Checklist Items and Subtask Analysis.

## 5. Detailed explanation of every feature

### 5.1 Checklists

Open a project or a task and choose the Checklist tab. Add items one by one with Add a line, or click Add from
Template to append all items of a checklist template. Each item has a name, a description and a state:

- New: still to do.
- Done: completed. The user and the date are recorded.
- Cancelled: not needed. Cancelled items do not count in the progress.

The buttons on each line mark the item done, cancel it or set it back to New. The progress is the share of done
items among items that are not cancelled, shown as a bar on the form, a column in the task list and a percentage on
the kanban card.

Import adds items from a file: CSV, XLSX or XLS with the item in the first column and an optional description in the
second. A header row named Item, Name or Checklist is skipped. Download Sample in the import window gives a ready
file. Fill Save as Template to keep the imported items as a new checklist template.

Templates are managed in Project > Configuration > Project Suite > Checklist Templates. Apply To decides whether a
template is offered on projects, on tasks or on both.

### 5.2 Priorities

Projects and tasks get a Priority with four levels: Low, Normal, High and Urgent. With Apply Priority to New Tasks
ticked on the project, tasks created in it start with the project priority. Both are available as filters and group
by options, and the task priority is shown on the kanban card. The standard star priority of tasks is not changed.

### 5.3 Categories and teams

Project > Configuration > Project Suite > Project Categories holds categories with a color and a project count. A
project has one category; tasks show the category of their project and can be filtered and grouped by it.

Project Teams have a leader and members. Choose a team on the project to show who works on it. The team kanban shows
the leader, the members and the number of projects; Projects opens them.

### 5.4 Stage templates and mass update of stages

A stage template is an ordered list of task stages. Choose it as Stage Template on a project, or mark one template as
the default, and the project gets those stages when it is created (or when the template is chosen later).

To change stages of several projects at once, select them in the project list and use Action > Mass Update Stages.
Add appends the chosen stages to the projects. Replace makes them the only stages of the projects and refuses when
tasks of those projects are still in a stage that would be removed.

### 5.5 Automatic assignment by stage

Open a task stage (in the kanban, the gear of the column, then Edit) and set Assign To. When a task enters
the stage, these users are added to its assignees. In Settings, Auto Assignment chooses between adding them and
replacing the current assignees.

### 5.6 Task templates and Generate Tasks

Project > Configuration > Project Suite > Task Templates. Each line of a template is a task with a sequence,
assignees, tags, priority, deadline in days after the start date, allocated hours, a checklist template and an
optional parent line, which makes it a subtask of that line's task.

On a project, Generate Tasks asks for an active template and a start date and creates the tasks in order, with their
subtasks and checklists, then opens them. Only project managers see the button; inactive templates are not offered.

### 5.7 Task timer

With the Task Timer feature on, tasks show Start Timer. The timer runs for the current user; the button turns into
Stop Timer and the top bar shows the running time and the task name from any screen. Click the task name to open it.
Kanban cards have a play button and, on the task with the running timer, a stop button.

Stopping opens a window with the task, the start and a description:

- Stop and Record writes a timesheet line on the task for the employee of the user.
- Discard Timer removes the timer without a timesheet.
- Keep Running closes the window.

The recorded hours are rounded up to the minutes set in Round up to, and are at least the minutes set in At least.
A user has one running timer at a time: starting a second one is refused with the name of the running task. Users
need an employee and the timesheet rights to record time. Start, stop and user of timers can only be changed by
project managers and timesheet approvers; everyone sees their own timers in Reporting > Timers, managers see all.

### 5.8 Custom task fields and tabs

Project > Configuration > Project Suite > Custom Task Tabs and Custom Task Fields. A tab is a page on the task form
with a label, a sequence and optional groups. A field has a label, a type, a tab, a sequence and options:

| Type | Shown as |
|---|---|
| Text, Email, Phone, Website Link | One line, with mail, phone or link actions |
| Long Text, Formatted Text | Text area, editor |
| Whole Number, Decimal Number, Duration (hh:mm) | Numbers, hours and minutes |
| Date, Date and Time | Date pickers |
| Checkbox | Checkbox |
| Selection | Drop-down or radio buttons, options one per line |
| Stars | Star rating with the options as levels |
| Color | Color picker |
| Link to a Record, Links to Records | Choose any model; tags or checkboxes; optional domain |
| Files | Several file uploads |
| Signature | Signature pad |

Options: Required, Show in Task List, Track Changes and a Tooltip; selections can show as radio buttons, links to
records as checkboxes, and links get an optional Filter on the linked model. Fields are created as real
fields of tasks, so they work in filters, group by, exports and imports. The label and the selection options can be
changed later; the type cannot. Deleting a field removes it and its data from tasks. A tab with fields cannot be
deleted. Only users in Project Suite: Custom Task Fields Manager (project administrators have it) manage them.

### 5.9 Mass update of tasks

Select tasks in a list or kanban and use Action > Mass Update. Tick what to change:

- Assignees and Tags: add, replace or remove.
- Deadline, Start Date, Stage, Project, Priority.

The window shows how many tasks are selected and refuses when nothing is ticked. All usual rules apply, for example
the subtask rules when the new stage closes tasks.

### 5.10 Send by Email

Send by Email on a task opens the standard email window with the Project Suite task template, the customer of the
task as recipient, and the files of the task and of its documents attached. Edit the text, remove or add files and
send; the email is logged in the chatter. The template can be changed in Settings > Technical > Email Templates
(Project Suite: Send Task).

### 5.11 Start date and overdue reminders

Tasks get a Start Date. Each day, assignees of open tasks starting within the number of days set in Start Date
Reminders receive a note. Changing the start date sends a new reminder later.

A task is overdue when it is open and its deadline is more than the days set in Overdue Reminders in the past (0
means from the day after the deadline). Each day, assignees receive either one email with all their overdue tasks
(One email per user with all their overdue tasks) or a note on each task. Overdue tasks can be found with the
Overdue filter and are counted on the project, with a button that opens them.

### 5.12 Subtask rules

With Block marking a task done while subtasks are open, closing a task with open subtasks is refused with their
names. With Cancel open subtasks with their task, cancelling a task cancels its open subtasks. Reporting > Subtask
Analysis lists subtasks with their parent, project, stage, assignees, deadline and hours, grouped by parent.

### 5.13 Documents

The Documents button on projects and tasks, and Project > Documents, list files with their project, task, customer,
expiry date and status:

- Valid: the expiry date is further away than the reminder days.
- Expiring Soon: within the reminder days set in Settings.
- Expired: the date is past.
- No Expiry: no date.

With Expiry Reminder, followers and the chosen recipients get a notice before expiry; with Notify on Expiry Date
they get one on the day it expires. Customer Only sends the notices to the customer of the project instead. Send Now sends a notice
at once. A daily job sends the notices once per document; changing the expiry date sends them again for the new
date.

### 5.14 Milestones

Milestones get a stage: New, In Progress or Complete. Complete marks the milestone reached, and reaching it in the
standard way sets Complete. Project > Milestones shows them in a kanban by stage with filters Expired and Due
Today; the tasks count on a card opens the tasks of the milestone. The project overview shows the share of reached milestones.

### 5.15 Project overview

The Overview tab on the project shows open tasks, overdue tasks, logged hours, allocated hours of tasks, reached
milestones and checklist done. Buttons open the overdue tasks and the documents.

### 5.16 Reports and Excel

Print > Project Detail on a project gives a PDF with the project data, summary counts, all tasks with stage,
assignees, deadline, hours and checklist progress, the project checklist and the milestones. Print > Task Detail
gives the task data, checklist, subtasks and timesheets. Action > Export to Excel on selected tasks downloads a
spreadsheet with task, project, stage, assignees, tags, priority, category, team, start date, deadline, allocated
and logged hours, checklist progress, number of subtasks and overdue days.

## 6. AXSync exclusive enhancements

- Checklist progress on the kanban card and in the task list, and checklist done on the project overview.
- The running timer in the top bar on every screen, with rounding and a minimum duration.
- A summary email per user for overdue tasks instead of one message per task.
- Stage templates with a default for new projects, and safe replacement of project stages.
- Task templates with subtasks and checklists in one action.
- Document notices with Send Now, and a new notice when the expiry date changes.
- Every feature can be switched off in Settings without uninstalling.

## 7. System requirements

- Odoo 16, 17, 18, 19 or 20.
- The Project and Timesheets apps (installed automatically).
- Python package xlsxwriter (shipped with Odoo) for the Excel export; openpyxl for XLSX import and xlrd for XLS
  import of checklists.
- Outgoing email configured for reminders and notices.

## 8. Installation instructions

1. Copy the axs_project_suite folder of your Odoo version into an addons path of the server.
2. Restart Odoo, activate developer mode and click Update Apps List in Apps.
3. Search for AXSync Project Suite and click Activate (Install).
4. Open Project > Configuration > Settings to choose the features and rules.

On Odoo.sh, add the module to your repository branch; the build installs it like any custom module.

## 9. Step-by-step configuration

1. Project > Configuration > Settings: in the Project Suite settings, tick the features you use (Checklists, Task Timer, Documents, Project Teams, Project
   Categories, Project Priority, Custom Task Fields).
2. Set the timer rounding and minimum, document reminder days, overdue and start reminder days, subtask rules and
   auto assignment mode, then Save.
3. Create categories and teams, then stage templates and mark one as default if new projects should get it.
4. Create checklist templates and task templates.
5. Set Auto Assign Users on the stages where it helps.
6. Create custom tabs and fields for the information your tasks need.
7. Make sure users who track time have an employee and timesheet rights.

## 10. Complete user manual

**Team member.** Open My Tasks. Start the timer when you start working; the top bar shows it everywhere. Stop it
with a short description. Tick checklist items as you go. Use Send by Email to share the task with the customer.
Watch for overdue and start reminders in your inbox and chatter.

**Project manager.** Create the project with a category, team, priority and stage template. Use Generate Tasks for
standard work, then adjust with Mass Update. Follow the Overview tab, open overdue tasks from the button, keep
documents up to date and move milestones through their stages. Print the Project Detail report for meetings.

**Administrator.** Configure settings, groups, templates and custom fields; review Timers and Subtask Analysis.

## 11. Administrator guide

Feature groups (Project Suite: Checklists, Task Timer, Documents, Project Teams, Project Categories, Project
Priority) are given to all internal users when the feature is ticked in Settings and removed when it is unticked.
Project Suite: Custom Task Fields Manager is given to project administrators and can be given to other users.

Three daily scheduled actions run the reminders: Project Suite: overdue task reminders, task start reminders and
document expiry notices. They can be run manually from Settings > Technical > Scheduled Actions. Email templates
start with Project Suite in Email Templates.

In several companies, records follow the company of their project and the settings are per company.

## 12. Real-world usage examples

- A web agency generates the same twelve tasks with checklists for every new website from one template.
- A field service team uses the timer on the phone and records exact hours on each job.
- A consultancy keeps signed contracts and certificates as project documents with expiry reminders.
- A software team adds a custom tab with ticket number, environment and release date to every task.

## 13. Practical workflows

**New client project.** Create the project with its stage template, then Generate Tasks, add the client documents
with expiry dates and set the milestones.

**Weekly review.** Open the project Overview, open the overdue tasks, use Mass Update to move deadlines or change
assignees, and print the Project Detail report.

**Closing.** Mark checklist items done, close subtasks, then the parent task; move the final milestone to Complete.

## 14. Security and permissions

- Project users see checklist items and documents of projects they can see, following the project privacy, and
  their own timers.
- Project managers see and manage all checklist items, documents and timers of their companies, and generate tasks.
- Timesheet approvers see all timers and can correct them.
- Only Custom Task Fields Managers create, change or delete custom fields and tabs.
- All records respect the allowed companies of the user.

## 15. Performance considerations

Measured on a database with 5,000 tasks and 10,000 checklist items (Odoo 16, 18 and 20): reading 80 kanban cards
with the suite fields took 12 to 22 ms, the overdue filter 7 to 13 ms, the project overview 49 to 86 ms, a mass
update of 1,000 tasks 22 to 86 ms, an Excel export of 2,000 tasks 0.3 to 0.6 s, the Project Detail report of 5,000
tasks 0.5 to 0.7 s, and the overdue reminders for 20 users 0.1 to 0.4 s. Times depend on your server.

## 16. Troubleshooting

| Problem | Solution |
|---|---|
| Start Timer does not appear | Tick Task Timer in Settings; the user needs timesheet rights |
| Stopping the timer gives an error about an employee | Link the user to an employee |
| A task cannot be marked done | It has open subtasks; close them or untick the subtask rule |
| Reminders are not received | Check outgoing email and the scheduled actions; overdue days apply after the deadline |
| A custom field is missing on the form | Check the tab of the field and the groups of the tab |
| Import finds no items | Put items in the first column; use CSV, XLSX or XLS |
| Generate Tasks is missing | Only project managers see it; the template must be active |

## 17. Frequently asked questions

**Does the module change standard projects and tasks?**
No. It adds fields, tabs and buttons to them; standard records, reports and portal pages stay as they are.

**Can I use only some features?**
Yes. Each feature has its own setting. Unticked features are hidden from users.

**Where does the timer time go?**
Into a standard timesheet line on the task, for the employee of the user, so it appears in timesheet reports and
invoicing as usual.

**Can two timers run at the same time?**
Not for one user. Different users can each run their own timer.

**Can a user correct a timer?**
Project managers and timesheet approvers can change the start, stop and user. Users can change the description.

**Can a checklist come from Excel?**
Yes. Import accepts CSV, XLSX and XLS files with the items in the first column.

**What happens to custom field data when I delete the field?**
The field and its values are removed from tasks, so export the values first if you still need them.

**Are reminders sent every day?**
Overdue reminders are sent daily while the task stays overdue. Start reminders and document notices are sent once.

**Can documents be sent to the customer?**
Yes. Customer Only sends notices to the customer of the project; Send by Email on the task attaches files.

**Do milestones still work in the standard way?**
Yes. Reached and stage stay in step: reaching a milestone sets Complete and Complete marks it reached.

**Does it work with several companies?**
Yes. Records follow the company of their project and settings are per company.

**Does uninstalling remove my projects and tasks?**
No. It removes the suite data (checklists, timers, documents, templates, custom fields) and keeps projects, tasks
and timesheets.

## 18. Supported versions

Odoo 16.0, 17.0, 18.0, 19.0 and 20.0, one branch per version with the same features.

## 19. Version-specific limitations

- Odoo 16 has no task state: a task is closed when it is in a folded stage, and cancelling a task with subtasks
  moves open subtasks to the same stage.
- Odoo 16 uses planned hours where later versions use allocated hours; reports show the right field.
- On Odoo 18 and later, tasks and projects without a company use the current company settings for reminders.
- The look of buttons and icons follows each version of Odoo.

## 20. Technical information

Module axs_project_suite, depends on project and hr_timesheet. See TECHNICAL.md for models, security, scheduled
actions and tests.

## 21. Release notes

1.0.0: first release with all features in this manual, for Odoo 16 to 20.

## 22. Support

AXSync, hunain@axsync.com, https://axsync.com. Please include your Odoo version, the steps to reproduce and a
screenshot when reporting an issue.

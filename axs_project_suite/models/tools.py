"""Helpers that hide the differences between Odoo 16 and later versions."""
from datetime import datetime

CLOSED_STATES = ('1_done', '1_canceled')


def has_state(env):
    return 'state' in env['project.task']._fields


def is_closed(task):
    if has_state(task.env):
        return task.state in CLOSED_STATES
    return bool(task.stage_id.fold)


def open_domain(env):
    if has_state(env):
        return [('state', 'not in', list(CLOSED_STATES))]
    return [('stage_id.fold', '=', False)]


def deadline_date(task):
    value = task.date_deadline
    if isinstance(value, datetime):
        return value.date()
    return value or False


def hours_field(env):
    return 'allocated_hours' if 'allocated_hours' in env['project.task']._fields else 'planned_hours'


def has_access(records, operation):
    if hasattr(records, 'has_access'):
        return records.has_access(operation)
    return records.check_access_rights(operation, raise_exception=False)


def binary_bytes(value):
    """Binary field values: base64 up to Odoo 19, binary value objects on Odoo 20."""
    import base64
    if not value:
        return b''
    if hasattr(value, 'content'):
        return value.content
    return base64.b64decode(value)


def count_by(model, domain, field):
    """``{id: count}`` of ``model`` records grouped by the many2one ``field``."""
    import inspect
    if 'aggregates' in inspect.signature(type(model)._read_group).parameters:
        return {record.id: count for record, count in model._read_group(domain, [field], ['__count'])}
    data = model.read_group(domain, [field], [field])
    return {row[field][0]: row[field + '_count'] for row in data if row[field]}

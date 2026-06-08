from django import template
from datetime import datetime

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Template filter to get a value from a dictionary by key"""
    return dictionary.get(key)

@register.filter
def filter_completed(schedules, completed=False):
    """Filter vaccination schedules by completion status"""
    if completed:
        # Return completed schedules
        return [schedule for schedule in schedules if schedule.is_completed]
    else:
        # Return upcoming (not completed) schedules
        return [schedule for schedule in schedules if not schedule.is_completed]

@register.filter
def days_until(date):
    """Calculate number of days until a given date"""
    if not date:
        return ""
    today = datetime.now().date()
    delta = date - today
    return delta.days

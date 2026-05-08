from django import template

register = template.Library()

@register.filter
def multiply(value, arg):
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def divide(value, arg):
    try:
        res = float(value) / float(arg)
        return res
    except (ValueError, TypeError, ZeroDivisionError):
        return 0

@register.filter
def sub(value, arg):
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def percentage_offset(value, total_circumference=377):
    """
    Calculates SVG stroke-dashoffset for a given percentage.
    Formula: Circumference - (Circumference * percentage / 100)
    """
    try:
        percentage = float(value)
        offset = total_circumference - (total_circumference * percentage / 100)
        return offset
    except (ValueError, TypeError):
        return total_circumference

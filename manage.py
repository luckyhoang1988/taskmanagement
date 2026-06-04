#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys

# Ép UTF-8 cho stdout/stderr để tránh UnicodeEncodeError khi in tiếng Việt
# (console Windows mặc định cp1252) — ảnh hưởng cả console email backend khi dev.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'taskmanager.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()

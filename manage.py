#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'rolaaStore.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    # Compatibility shim: allow CheckConstraint to accept `check=` keyword
    # in case some model files still use it. We monkeypatch the
    # django.db.models.constraints.CheckConstraint.__init__ to map
    # `check` -> `condition` before loading app models.
    try:
        import django
        from django.db.models import constraints as _constraints
        _orig_cc_init = _constraints.CheckConstraint.__init__

        def _compat_cc_init(self, *args, **kwargs):
            if 'check' in kwargs and 'condition' not in kwargs:
                kwargs['condition'] = kwargs.pop('check')
            return _orig_cc_init(self, *args, **kwargs)

        _constraints.CheckConstraint.__init__ = _compat_cc_init
    except Exception:
        # If anything goes wrong, continue — Django will raise meaningful
        # errors when executing commands.
        pass

    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()

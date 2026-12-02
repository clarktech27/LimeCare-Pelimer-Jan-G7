import time

from django.db import OperationalError
from django.test.runner import DiscoverRunner


class SupabaseSafeRunner(DiscoverRunner):
    """ISS-01: Supabase's connection pooler keeps one session open on the test database after Django
    disconnects, so PostgreSQL refuses to drop it ("being accessed by other users").
    Before the normal cleanup, close any leftover sessions on the test database."""

    def teardown_databases(self, old_config, **kwargs):
        if not self.keepdb:
            for connection, _old_name, destroy in old_config:
                if destroy and connection.vendor == 'postgresql':
                    self._close_other_sessions(connection)
        try:
            super().teardown_databases(old_config, **kwargs)
        except OperationalError as error:
            # All tests already ran; do not turn a cleanup problem into a failed test run.
            print(f'\nNote: test database cleanup was skipped ({error.__class__.__name__}). '
                  'Use "python manage.py test --noinput" to recreate it next time.')

    @staticmethod
    def _close_other_sessions(connection):
        test_name = connection.settings_dict['NAME']
        connection.close()
        try:
            with connection._nodb_cursor() as cursor:
                cursor.execute(
                    'SELECT pg_terminate_backend(pid) FROM pg_stat_activity '
                    'WHERE datname = %s AND pid <> pg_backend_pid()',
                    [test_name],
                )
            time.sleep(1)  # give PostgreSQL a moment to end those sessions
        except Exception:  # never break the test run because of the cleanup helper
            pass
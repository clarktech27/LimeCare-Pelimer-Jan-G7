from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = 'pw12345!x'


class LoginSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('nina', 'nina@example.com', PW)
        self.url = reverse('accounts:login')

    def fail(self, times, username='nina'):
        for _ in range(times):
            self.client.post(self.url, {'username': username, 'password': 'wrong-password'})

    def test_login_with_email_address(self):
        response = self.client.post(self.url, {'username': 'NINA@example.com', 'password': PW})
        self.assertRedirects(response, reverse('accounts:staff_dashboard'))

    def test_two_accounts_with_same_email_cannot_log_in_by_email(self):
        User.objects.create_user('other', 'nina@example.com', PW)
        response = self.client.post(self.url, {'username': 'nina@example.com', 'password': PW})
        self.assertContains(response, 'Invalid username or password')

    def test_account_is_locked_after_five_failed_attempts(self):
        self.fail(settings.LOGIN_MAX_FAILURES)
        # Even the correct password is refused while locked.
        response = self.client.post(self.url, {'username': 'nina', 'password': PW})
        self.assertContains(response, 'Too many failed login attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_four_failures_do_not_lock(self):
        self.fail(settings.LOGIN_MAX_FAILURES - 1)
        response = self.client.post(self.url, {'username': 'nina', 'password': PW})
        self.assertRedirects(response, reverse('accounts:staff_dashboard'))

    def test_successful_login_resets_the_counter(self):
        self.fail(settings.LOGIN_MAX_FAILURES - 1)
        self.client.post(self.url, {'username': 'nina', 'password': PW})
        self.client.logout()
        self.fail(settings.LOGIN_MAX_FAILURES - 1)
        response = self.client.post(self.url, {'username': 'nina', 'password': PW})
        self.assertRedirects(response, reverse('accounts:staff_dashboard'))

    def test_lockout_is_per_username(self):
        User.objects.create_user('omar', 'omar@example.com', PW)
        self.fail(settings.LOGIN_MAX_FAILURES)
        response = self.client.post(self.url, {'username': 'omar', 'password': PW})
        self.assertRedirects(response, reverse('accounts:staff_dashboard'))

    def test_session_times_out_after_30_minutes_of_inactivity(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
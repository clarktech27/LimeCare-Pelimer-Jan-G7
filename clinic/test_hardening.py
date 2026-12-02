from unittest import mock

from django.test import Client
from django.urls import reverse

from .models import Appointment
from .test_appointments import AppointmentBase, future, stamp


class ErrorPageTests(AppointmentBase):
    def test_unknown_url_shows_custom_404(self):
        response = self.client.get('/this-page-does-not-exist/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertContains(response, 'Page Not Found', status_code=404)

    def test_unknown_appointment_id_shows_404_not_a_crash(self):
        self.login(self.admin)
        for name in ('appointment_detail', 'appointment_edit', 'appointment_cancel'):
            response = self.client.get(reverse(f'clinic:{name}', args=[999999]))
            self.assertEqual(response.status_code, 404, name)
        response = self.client.get(reverse('clinic:patient_detail', args=[999999]))
        self.assertEqual(response.status_code, 404)

    def test_forbidden_role_shows_custom_403(self):
        self.login(self.nurse)
        response = self.client.get(reverse('clinic:appointment_list'))
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, '403.html')

    def test_unexpected_error_shows_custom_500_without_traceback(self):
        client = Client(raise_request_exception=False)
        client.login(username=self.admin.username, password='pw12345!x')
        with mock.patch('clinic.views._visible_appointments', side_effect=RuntimeError('boom')):
            response = client.get(reverse('clinic:appointment_list'))
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, '500.html')
        self.assertNotContains(response, 'boom', status_code=500)
        self.assertNotContains(response, 'Traceback', status_code=500)


class AppointmentSecurityTests(AppointmentBase):
    def test_other_registration_user_is_blocked_from_cancelling(self):
        appointment = self.make_appointment(by=self.reg)
        self.login(self.reg2)
        self.assertEqual(self.client.get(reverse('clinic:appointment_cancel', args=[appointment.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('clinic:appointment_cancel', args=[appointment.pk])).status_code, 403)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.SCHEDULED)

    def test_other_registration_user_is_blocked_from_rescheduling(self):
        appointment = self.make_appointment(by=self.reg)
        self.login(self.reg2)
        url = reverse('clinic:appointment_edit', args=[appointment.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, self.payload()).status_code, 403)

    def test_doctor_cannot_open_another_doctors_appointment_by_changing_the_id(self):
        appointment = self.make_appointment(doctor=self.doc)
        self.login(self.doc2.user)
        response = self.client.get(reverse('clinic:appointment_detail', args=[appointment.pk]))
        self.assertEqual(response.status_code, 404)

    def test_anonymous_cannot_reach_cancel_page(self):
        appointment = self.make_appointment()
        response = self.client.get(reverse('clinic:appointment_cancel', args=[appointment.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)

    def test_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.login(username=self.admin.username, password='pw12345!x')
        before = Appointment.objects.count()
        response = client.post(reverse('clinic:appointment_create'), self.payload())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Appointment.objects.count(), before)


class CancelConfirmationTests(AppointmentBase):
    def test_get_shows_confirmation_and_changes_nothing(self):
        appointment = self.make_appointment()
        self.login(self.reg)
        response = self.client.get(reverse('clinic:appointment_cancel', args=[appointment.pk]))
        self.assertContains(response, 'Are you sure you want to cancel')
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.SCHEDULED)

    def test_post_cancels_and_redirects(self):
        appointment = self.make_appointment()
        self.login(self.reg)
        response = self.client.post(reverse('clinic:appointment_cancel', args=[appointment.pk]), follow=True)
        self.assertRedirects(response, reverse('clinic:appointment_detail', args=[appointment.pk]))
        self.assertContains(response, 'Appointment marked as Cancelled.')
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.CANCELLED)

    def test_second_submit_shows_error_instead_of_crashing(self):
        appointment = self.make_appointment()
        self.login(self.reg)
        url = reverse('clinic:appointment_cancel', args=[appointment.pk])
        self.client.post(url)
        response = self.client.post(url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Only Scheduled appointments can be changed')

    def test_closed_appointment_cannot_be_cancelled(self):
        appointment = self.make_appointment(status=Appointment.COMPLETED)
        self.login(self.admin)
        response = self.client.get(reverse('clinic:appointment_cancel', args=[appointment.pk]))
        self.assertRedirects(response, reverse('clinic:appointment_detail', args=[appointment.pk]))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.COMPLETED)


class InvalidInputTests(AppointmentBase):
    def test_garbage_values_are_rejected_and_nothing_is_saved(self):
        self.login(self.reg)
        response = self.book(doctor=999999, patient='abc', scheduled_at='not-a-date')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please correct the errors below.')
        self.assertEqual(Appointment.objects.count(), 0)

    def test_valid_booking_redirects_after_post(self):
        self.login(self.reg)
        response = self.book(scheduled_at=stamp(future(days=4)))
        appointment = Appointment.objects.get()
        self.assertRedirects(response, reverse('clinic:appointment_detail', args=[appointment.pk]))
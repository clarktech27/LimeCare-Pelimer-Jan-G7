from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from clinic.models import Appointment, Patient

from .decorators import role_required
from .forms import ProfileUpdateForm, RegisterForm, UserUpdateForm
from .models import Department, Profile

User = get_user_model()


def _dashboard_for(user):
    return 'accounts:admin_dashboard' if user.profile.role == Profile.ADMIN else 'accounts:staff_dashboard'


class RoleLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True

    def _lock_key(self):
        # One counter per submitted username + client address.
        name = self.request.POST.get('username', '').strip().lower()[:150]
        return f'login-failures:{name}:{self.request.META.get("REMOTE_ADDR", "")}'

    def get_success_url(self):
        return self.get_redirect_url() or reverse(_dashboard_for(self.request.user))

    def post(self, request, *args, **kwargs):
        # ISS-03 / BR-03: after too many failed attempts the login is refused for a while.
        if cache.get(self._lock_key(), 0) >= settings.LOGIN_MAX_FAILURES:
            minutes = settings.LOGIN_LOCKOUT_SECONDS // 60
            messages.error(request, f'Too many failed login attempts. Try again in {minutes} minutes.')
            return self.render_to_response(self.get_context_data(form=self.get_form()))
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        cache.delete(self._lock_key())
        messages.success(self.request, f'Welcome back, {form.get_user().get_username()}!')
        return super().form_valid(form)

    def form_invalid(self, form):
        key = self._lock_key()
        cache.add(key, 0, settings.LOGIN_LOCKOUT_SECONDS)
        try:
            cache.incr(key)
        except ValueError:  # the counter expired between add() and incr()
            cache.set(key, 1, settings.LOGIN_LOCKOUT_SECONDS)
        messages.error(self.request, 'Invalid username or password.')
        return super().form_invalid(form)

def register(request):
    if request.user.is_authenticated:
        return redirect('accounts:home')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created successfully. Welcome to LimeCare!')
            return redirect('accounts:home')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def home(request):
    """Send each user to the dashboard for their role."""
    return redirect(_dashboard_for(request.user))


@role_required(Profile.ADMIN)
def admin_dashboard(request):
    users = User.objects.select_related('profile', 'profile__department').order_by('-date_joined')
    scheduled = Appointment.objects.filter(status=Appointment.SCHEDULED).select_related(
        'patient', 'doctor__user', 'department',
    )
    ctx = {
        'total_users': users.count(),
        'admin_count': users.filter(profile__role=Profile.ADMIN).count(),
        'staff_count': users.exclude(profile__role=Profile.ADMIN).count(),
        'department_count': Department.objects.filter(is_active=True).count(),
        'users': users[:10],
        'patient_count': Patient.objects.filter(is_active=True).count(),
        'scheduled_count': scheduled.count(),
        'today_count': scheduled.filter(scheduled_at__date=timezone.localdate()).count(),
        'upcoming': scheduled.filter(scheduled_at__gte=timezone.now()).order_by('scheduled_at')[:5],
    }
    return render(request, 'accounts/admin_dashboard.html', ctx)


@role_required(Profile.DOCTOR, Profile.NURSE, Profile.REGISTRATION)
def staff_dashboard(request):
    ctx = {}
    role = request.user.profile.role
    if role in (Profile.DOCTOR, Profile.REGISTRATION):
        # Registration Staff see every Scheduled appointment; a Doctor only their own.
        scheduled = Appointment.objects.filter(status=Appointment.SCHEDULED).select_related(
            'patient', 'doctor__user', 'department',
        )
        if role == Profile.DOCTOR:
            scheduled = scheduled.filter(doctor__user=request.user)
        upcoming = scheduled.filter(scheduled_at__gte=timezone.now())
        ctx = {
            'show_appointments': True,
            'today_count': scheduled.filter(scheduled_at__date=timezone.localdate()).count(),
            'upcoming_count': upcoming.count(),
            'upcoming': upcoming.order_by('scheduled_at')[:5],
        }
    return render(request, 'accounts/staff_dashboard.html', ctx)


@login_required
def profile(request):
    return render(request, 'accounts/profile.html', {'profile_user': request.user})


@login_required
def profile_edit(request):
    # Always operates on request.user: users can only edit their own profile.
    user_form = UserUpdateForm(request.POST or None, instance=request.user)
    profile_form = ProfileUpdateForm(request.POST or None, instance=request.user.profile)
    if request.method == 'POST':
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
        messages.error(request, 'Please correct the errors below.')
    return render(request, 'accounts/profile_edit.html', {'user_form': user_form, 'profile_form': profile_form})
import logging

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

from .decorators import patient_permission_required
from .groups import assign_user_to_group
from .forms import PatientProfileForm, SignUpForm
from .models import PatientProfile, User
from .tokens import account_activation_token
from .utils import send_activation_email

logger = logging.getLogger("accounts")


def _signup(request, role, title):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    form = SignUpForm(request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            user = form.save(commit=False)
            user.role = role
            user.is_active = False
            user.save()

            if role == User.Role.PATIENT:
                PatientProfile.objects.create(user=user)

            try:
                send_activation_email(request, user)
            except Exception:
                logger.exception(f"activation email failed user={user.username}")

            logger.info(f"new user signed up inactive: {user.username} role={role}")
            messages.info(
                request,
                "ثبت‌نام انجام شد. لینک فعال‌سازی به ایمیل شما ارسال شد. "
            )
            return redirect("accounts:login")
        else:
            logger.warning(f"signup failed role={role} errors={form.errors.as_json()}")

    return render(
        request,
        "form_page.html",
        {"form": form, "title": title, "submit_label": "ثبت‌نام"},
    )


def signup_patient(request):
    return _signup(request, User.Role.PATIENT, "ثبت‌نام بیمار")


def signup_doctor(request):
    return _signup(request, User.Role.DOCTOR, "ثبت‌نام پزشک")


def activate(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and account_activation_token.check_token(user, token):
        if not user.is_active:
            user.is_active = True
            user.save()
            assign_user_to_group(user)
            logger.info(f"user activated: {user.username}")

            if user.role == User.Role.PATIENT:
                PatientProfile.objects.get_or_create(user=user)

        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "حساب شما فعال شد. خوش آمدید!")

        if user.role == User.Role.DOCTOR:
            if not hasattr(user, "doctor_profile"):
                return redirect("doctors:profile_edit")
            return redirect("doctors:dashboard")
        return redirect("doctors:list")
    else:
        logger.warning(f"activation failed uid={uidb64}")
        messages.error(request, "لینک فعال‌سازی نامعتبر یا منقضی است.")
        return redirect("accounts:login")


@login_required
def dashboard(request):
    logger.debug(f"dashboard redirect: user={request.user.username} role={request.user.role}")
    if request.user.role == User.Role.DOCTOR:
        return redirect("doctors:dashboard")
    return redirect("appointments:patient_dashboard")

@patient_permission_required("accounts.change_patientprofile")
def patient_profile_edit(request):
    profile, _ = PatientProfile.objects.get_or_create(user=request.user)
    form = PatientProfileForm(request.POST or None, instance=profile)

    if request.method == "POST":
        if form.is_valid():
            form.save()
            logger.info(f"patient profile updated: user={request.user.username}")
            messages.success(request, "اطلاعات شما ذخیره شد.")
            return redirect("appointments:my_appointments")
        else:
            logger.warning(f"patient profile invalid: user={request.user.username}")

    return render(
        request,
        "form_page.html",
        {"form": form, "title": "اطلاعات تکمیلی بیمار", "submit_label": "ذخیره"},
    )
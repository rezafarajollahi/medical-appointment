import logging

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .decorators import patient_required
from .forms import PatientProfileForm, SignUpForm
from .models import PatientProfile, User

logger = logging.getLogger("accounts")


def _signup(request, role, title):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    form = SignUpForm(request.POST or None)

    if request.method == "POST":
        if form.is_valid():
            user = form.save(commit=False)
            user.role = role
            user.save()
            login(request, user)
            logger.info(f"new user signed up: {user.username} role={role}")

            if role == User.Role.PATIENT:
                PatientProfile.objects.create(user=user)
                messages.success(request, "ثبت‌نام با موفقیت انجام شد.")
                return redirect("doctors:list")

            messages.success(
                request,
                "ثبت‌نام انجام شد. لطفاً مشخصات و تخصص خود را تکمیل کنید.",
            )
            return redirect("doctors:profile_edit")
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


@login_required
def dashboard(request):
    logger.debug(f"dashboard redirect: user={request.user.username} role={request.user.role}")
    if request.user.role == User.Role.DOCTOR:
        return redirect("doctors:dashboard")
    return redirect("appointments:my_appointments")


@patient_required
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
            logger.warning(
                f"patient profile invalid: user={request.user.username}"
            )

    return render(
        request,
        "form_page.html",
        {"form": form, "title": "اطلاعات تکمیلی بیمار", "submit_label": "ذخیره"},
    )
import logging
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

logger = logging.getLogger("accounts")


def role_required(role):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role != role:
                messages.error(request, "شما به این بخش دسترسی ندارید.")
                return redirect("home")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


patient_required = role_required("patient")
doctor_required = role_required("doctor")


def doctor_profile_required(view_func):
    @wraps(view_func)
    @doctor_required
    def wrapper(request, *args, **kwargs):
        doctor = getattr(request.user, "doctor_profile", None)
        if doctor is None:
            messages.warning(request, "ابتدا پروفایل پزشکی خود را تکمیل کنید.")
            return redirect("doctors:profile_edit")
        request.doctor = doctor
        return view_func(request, *args, **kwargs)

    return wrapper


def permission_required_message(perm):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                logger.warning(
                    f"permission denied user={request.user.username} "
                    f"perm={perm} view={view_func.__name__}"
                )
                messages.error(request, "شما مجوز دسترسی به این بخش را ندارید.")
                return redirect("home")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def patient_permission_required(perm):
    def decorator(view_func):
        @wraps(view_func)
        @patient_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                logger.warning(
                    f"permission denied user={request.user.username} "
                    f"perm={perm} view={view_func.__name__}"
                )
                messages.error(request, "شما مجوز دسترسی به این بخش را ندارید.")
                return redirect("home")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def doctor_permission_required(perm):
    def decorator(view_func):
        @wraps(view_func)
        @doctor_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                logger.warning(
                    f"permission denied user={request.user.username} "
                    f"perm={perm} view={view_func.__name__}"
                )
                messages.error(request, "شما مجوز دسترسی به این بخش را ندارید.")
                return redirect("home")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def doctor_profile_permission_required(perm):
    def decorator(view_func):
        @wraps(view_func)
        @doctor_profile_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_perm(perm):
                logger.warning(
                    f"permission denied user={request.user.username} "
                    f"perm={perm} view={view_func.__name__}"
                )
                messages.error(request, "شما مجوز دسترسی به این بخش را ندارید.")
                return redirect("home")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
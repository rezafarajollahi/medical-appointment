import logging
from datetime import datetime

from django.contrib import messages
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import (
    doctor_profile_permission_required,
    patient_permission_required,
)
from doctors.models import DoctorProfile

from .forms import BookingForm, CancelForm, ReviewForm
from .jalali_utils import fa_digits, jalali_full_str
from .models import Appointment, Review
from .services import (
    BookingError,
    book_appointment,
    can_cancel,
    cancel_appointment,
    has_started,
    is_slot_free,
)

logger = logging.getLogger("appointments")
COOKIE_MAX_AGE = 30 * 24 * 60 * 60


def _get_cookie_int(request, name, default=0):
    try:
        return int(request.COOKIES.get(name, default))
    except (TypeError, ValueError):
        return default


def _get_recent_doctors(request, limit=4):
    ids = request.session.get("recently_viewed_doctors", [])[:limit]
    if not ids:
        return []
    qs = DoctorProfile.objects.bookable().filter(pk__in=ids).select_related("user", "specialty")
    by_id = {d.pk: d for d in qs}
    return [by_id[i] for i in ids if i in by_id]


@patient_permission_required("appointments.add_appointment")
def book(request, doctor_id, date_str, time_str):
    doctor = get_object_or_404(
        DoctorProfile.objects.bookable().select_related("user", "specialty"),
        pk=doctor_id,
    )
    try:
        day = datetime.strptime(date_str, "%Y-%m-%d").date()
        start_time = datetime.strptime(time_str, "%H-%M").time()
    except ValueError:
        logger.warning(f"book invalid date/time doctor={doctor_id} {date_str} {time_str}")
        raise Http404("تاریخ یا ساعت نامعتبر است.")
    form = BookingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            appointment = book_appointment(
                patient=request.user, doctor=doctor, day=day,
                start_time=start_time, description=form.cleaned_data["patient_description"],
            )
        except BookingError as error:
            logger.warning(f"booking failed view user={request.user.username} doctor={doctor_id} err={error}")
            messages.error(request, str(error))
            return redirect("doctors:detail", pk=doctor.pk)
        except IntegrityError:
            logger.warning(f"booking race user={request.user.username} doctor={doctor_id}", exc_info=True)
            messages.error(request, "این زمان لحظاتی پیش توسط فرد دیگری رزرو شد.")
            return redirect("doctors:detail", pk=doctor.pk)
        request.session["last_booking_id"] = appointment.pk
        request.session["bookings_this_session"] = request.session.get("bookings_this_session", 0) + 1
        logger.info(f"booking success view appointment={appointment.pk} user={request.user.username}")
        messages.success(request, "نوبت شما با موفقیت ثبت شد.")
        response = redirect("appointments:my_appointments")
        total = _get_cookie_int(request, "bookings_total", 0) + 1
        response.set_cookie("bookings_total", total, max_age=COOKIE_MAX_AGE, samesite="Lax")
        return response
    if not is_slot_free(doctor, day, start_time):
        logger.warning(f"book slot not free doctor={doctor_id} date={day} time={start_time}")
        messages.error(request, "این زمان دیگر آزاد نیست.")
        return redirect("doctors:detail", pk=doctor.pk)
    description = (
        f"{doctor} ({doctor.specialty}) - "
        f"{fa_digits(jalali_full_str(day))} "
        f"ساعت {fa_digits(start_time.strftime('%H:%M'))}"
    )
    return render(request, "form_page.html", {
        "form": form, "title": "تأیید دریافت نوبت",
        "description": description, "submit_label": "ثبت نوبت",
    })


@patient_permission_required("appointments.view_appointment")
def patient_dashboard(request):
    today = timezone.localdate()
    base = Appointment.objects.filter(patient=request.user)

    upcoming_qs = base.filter(
        appointment_date__gte=today,
        status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
    ).select_related("doctor__user", "doctor__specialty").order_by("appointment_date", "start_time")

    upcoming_list = list(upcoming_qs[:5])
    upcoming_count = base.filter(
        appointment_date__gte=today,
        status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
    ).count()
    completed_count = base.filter(status=Appointment.Status.COMPLETED).count()
    cancelled_count = base.filter(status=Appointment.Status.CANCELLED).count()
    total_count = base.count()

    next_appointment = upcoming_list[0] if upcoming_list else None
    if next_appointment:
        next_appointment.can_cancel = can_cancel(next_appointment)

    recent_doctors = _get_recent_doctors(request)
    logger.debug(f"patient dashboard user={request.user.username} upcoming={upcoming_count}")

    return render(request, "appointments/patient_dashboard.html", {
        "upcoming_count": upcoming_count,
        "completed_count": completed_count,
        "cancelled_count": cancelled_count,
        "total_count": total_count,
        "next_appointment": next_appointment,
        "upcoming_list": upcoming_list,
        "recent_doctors": recent_doctors,
    })


@patient_permission_required("appointments.view_appointment")
def my_appointments(request):
    appointments = list(Appointment.objects.for_patient(request.user))
    for appointment in appointments:
        appointment.can_cancel = can_cancel(appointment)
        appointment.can_review = (
                appointment.status == Appointment.Status.COMPLETED
                and not hasattr(appointment, "review")
        )
    last_booking_id = request.session.get("last_booking_id")
    bookings_this_session = request.session.get("bookings_this_session", 0)
    bookings_total = _get_cookie_int(request, "bookings_total", 0)
    last_booking = None
    if last_booking_id:
        try:
            last_booking = Appointment.objects.for_patient(request.user).get(pk=last_booking_id)
        except Appointment.DoesNotExist:
            last_booking = None
    logger.debug(f"my appointments user={request.user.username} count={len(appointments)}")
    return render(request, "appointments/patient_appointments.html", {
        "appointments": appointments,
        "last_booking": last_booking,
        "bookings_this_session": bookings_this_session,
        "bookings_total": bookings_total,
    })


@patient_permission_required("appointments.change_appointment")
def cancel(request, pk):
    appointment = get_object_or_404(Appointment.objects.for_patient(request.user), pk=pk)
    if not can_cancel(appointment):
        logger.warning(f"cancel denied appointment={pk} user={request.user.username}")
        messages.error(request, "این نوبت قابل لغو نیست.")
        return redirect("appointments:my_appointments")
    form = CancelForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            cancel_appointment(appointment, form.cleaned_data["reason"])
            request.session["last_cancelled_id"] = appointment.pk
            logger.info(f"cancel success view appointment={pk} user={request.user.username}")
            messages.success(request, "نوبت شما لغو شد.")
        except BookingError as error:
            logger.warning(f"cancel failed appointment={pk} err={error}")
            messages.error(request, str(error))
        return redirect("appointments:my_appointments")
    description = (
        f"لغو نوبت {appointment.doctor} در تاریخ "
        f"{fa_digits(jalali_full_str(appointment.appointment_date))} "
        f"ساعت {fa_digits(appointment.start_time.strftime('%H:%M'))}"
    )
    return render(request, "form_page.html", {
        "form": form, "title": "لغو نوبت",
        "description": description, "submit_label": "تأیید لغو",
    })


@patient_permission_required("appointments.add_review")
def review_create(request, pk):
    appointment = get_object_or_404(Appointment.objects.for_patient(request.user), pk=pk)
    if appointment.status != Appointment.Status.COMPLETED:
        logger.warning(f"review denied not completed appointment={pk} user={request.user.username}")
        messages.error(request, "فقط برای نوبت تکمیل‌شده می‌توان نظر ثبت کرد.")
        return redirect("appointments:my_appointments")
    if Review.objects.filter(appointment=appointment).exists():
        logger.warning(f"review denied duplicate appointment={pk}")
        messages.error(request, "برای این نوبت قبلاً نظر ثبت شده است.")
        return redirect("appointments:my_appointments")
    form = ReviewForm(request.POST or None, instance=Review(appointment=appointment))
    if request.method == "POST" and form.is_valid():
        review = form.save()
        logger.info(f"review created appointment={pk} rating={review.rating} user={request.user.username}")
        messages.success(request, "نظر شما ثبت شد.")
        return redirect("appointments:my_appointments")
    return render(request, "form_page.html", {
        "form": form, "title": f"ثبت نظر برای {appointment.doctor}", "submit_label": "ثبت نظر",
    })


@doctor_profile_permission_required("appointments.view_appointment")
def doctor_appointments(request):
    scope = request.GET.get("scope", request.session.get("doctor_scope", "upcoming"))
    base = Appointment.objects.for_doctor(request.doctor)
    if scope == "today":
        appointments = base.today()
    elif scope == "past":
        appointments = base.past()
    elif scope == "cancelled":
        appointments = base.filter(status=Appointment.Status.CANCELLED).order_by("-appointment_date", "-start_time")
    else:
        scope = "upcoming"
        appointments = base.upcoming()
    request.session["doctor_scope"] = scope
    logger.debug(f"doctor appointments doctor={request.doctor.pk} scope={scope}")
    return render(request, "appointments/doctor_appointments.html", {
        "appointments": appointments, "scope": scope,
    })


@doctor_profile_permission_required("appointments.view_appointment")
def doctor_appointment_detail(request, pk):
    appointment = get_object_or_404(
        Appointment.objects.for_doctor(request.doctor).select_related("patient"), pk=pk,
    )
    patient = appointment.patient
    logger.info(f"doctor viewed appointment doctor={request.doctor.pk} appointment={pk}")
    return render(request, "appointments/appointment_detail.html", {
        "appointment": appointment,
        "patient": patient,
        "patient_profile": getattr(patient, "patient_profile", None),
        "can_close": (
                appointment.status == Appointment.Status.CONFIRMED
                and has_started(appointment)
        ),
    })


@require_POST
@doctor_profile_permission_required("appointments.change_appointment")
def update_status(request, pk):
    appointment = get_object_or_404(Appointment.objects.for_doctor(request.doctor), pk=pk)
    new_status = request.POST.get("status")
    allowed = (Appointment.Status.COMPLETED, Appointment.Status.NO_SHOW)
    if new_status not in allowed:
        logger.warning(f"status invalid appointment={pk} value={new_status}")
        messages.error(request, "وضعیت انتخاب‌شده نامعتبر است.")
    elif appointment.status != Appointment.Status.CONFIRMED:
        logger.warning(f"status denied appointment={pk} current={appointment.status}")
        messages.error(request, "وضعیت این نوبت قابل تغییر نیست.")
    elif not has_started(appointment):
        logger.warning(f"status too early appointment={pk}")
        messages.error(request, "زمان این نوبت هنوز نرسیده است.")
    else:
        appointment.status = new_status
        appointment.save()
        logger.info(f"status updated appointment={pk} doctor={request.doctor.pk} new={new_status}")
        messages.success(request, "وضعیت نوبت به‌روزرسانی شد.")
    return redirect("appointments:doctor_detail", pk=appointment.pk)

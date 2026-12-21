import logging

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import (
    doctor_permission_required,
    doctor_profile_permission_required,
)
from appointments.models import Appointment, Review
from appointments.services import get_free_slots

from .forms import (
    DoctorAvailabilityForm,
    DoctorProfileForm,
    DoctorSearchForm,
    DoctorTimeOffForm,
)
from .models import DoctorAvailability, DoctorProfile, DoctorTimeOff, Specialty

logger = logging.getLogger("doctors")
COOKIE_MAX_AGE = 30 * 24 * 60 * 60


def _get_cookie_int(request, name, default=0):
    try:
        return int(request.COOKIES.get(name, default))
    except (TypeError, ValueError):
        return default


def _get_recent_doctors(request, exclude_pk=None, limit=4):
    ids = request.session.get("recently_viewed_doctors", [])
    if exclude_pk is not None:
        ids = [i for i in ids if i != exclude_pk]
    ids = ids[:limit]
    if not ids:
        return []
    qs = DoctorProfile.objects.bookable().filter(pk__in=ids).select_related("user", "specialty")
    by_id = {d.pk: d for d in qs}
    return [by_id[i] for i in ids if i in by_id]


def home(request):
    specialties = Specialty.objects.active()
    form = DoctorSearchForm()
    recent_doctors = _get_recent_doctors(request)
    visits = _get_cookie_int(request, "home_visits", 0) + 1
    response = render(request, "home.html", {
        "form": form,
        "specialties": specialties,
        "recent_doctors": recent_doctors,
        "home_visits": visits,
    })
    response.set_cookie("home_visits", visits, max_age=COOKIE_MAX_AGE, samesite="Lax")
    return response


def doctor_list(request):
    form = DoctorSearchForm(request.GET or None)
    doctors_qs = DoctorProfile.objects.bookable().with_avg_rating()
    q_value = ""
    specialty_obj = None
    if form.is_valid():
        q_value = form.cleaned_data.get("q", "") or ""
        specialty_obj = form.cleaned_data.get("specialty")
        doctors_qs = doctors_qs.search(q=q_value, specialty=specialty_obj)

    doctors_qs = doctors_qs.order_by("user__last_name", "user__first_name")
    result_count = doctors_qs.count()

    paginator = Paginator(doctors_qs, 6)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    get_params = request.GET.copy()
    if "page" in get_params:
        del get_params["page"]
    querystring = get_params.urlencode()

    if request.GET:
        request.session["last_search"] = {
            "q": q_value,
            "specialty_id": specialty_obj.pk if specialty_obj else None,
            "specialty_name": specialty_obj.name if specialty_obj else "",
        }
    last_search = request.session.get("last_search")
    visits = _get_cookie_int(request, "doctor_list_visits", 0) + 1
    recent_doctors = _get_recent_doctors(request)
    logger.info(f"doctor search q='{q_value}' specialty={specialty_obj} results={result_count}")
    response = render(request, "doctors/doctor_list.html", {
        "form": form,
        "doctors": page_obj,
        "page_obj": page_obj,
        "querystring": querystring,
        "total_count": result_count,
        "last_search": last_search,
        "list_visits": visits,
        "recent_doctors": recent_doctors,
    })
    response.set_cookie("doctor_list_visits", visits, max_age=COOKIE_MAX_AGE, samesite="Lax")
    return response


def doctor_search_api(request):
    q_value = request.GET.get("q", "").strip()
    specialty_id = request.GET.get("specialty") or ""
    page_number = request.GET.get("page", 1)

    doctors_qs = DoctorProfile.objects.bookable().with_avg_rating()

    if q_value:
        for term in q_value.split():
            doctors_qs = doctors_qs.filter(
                Q(user__first_name__icontains=term)
                | Q(user__last_name__icontains=term)
            )

    if specialty_id:
        try:
            doctors_qs = doctors_qs.filter(specialty_id=int(specialty_id))
        except (ValueError, TypeError):
            pass

    doctors_qs = doctors_qs.order_by("user__last_name", "user__first_name")
    paginator = Paginator(doctors_qs, 6)
    page_obj = paginator.get_page(page_number)

    results = []
    for doctor in page_obj:
        rating = getattr(doctor, "avg_rating", None)
        results.append({
            "id": doctor.pk,
            "name": str(doctor),
            "specialty": doctor.specialty.name,
            "address": doctor.clinic_address[:80],
            "fee": int(doctor.visit_fee),
            "rating": round(float(rating), 1) if rating is not None else None,
            "initial": (doctor.user.first_name[:1] if doctor.user.first_name else "پ"),
            "url": reverse("doctors:detail", args=[doctor.pk]),
        })

    return JsonResponse({
        "results": results,
        "page": page_obj.number,
        "num_pages": paginator.num_pages,
        "has_next": page_obj.has_next(),
        "has_previous": page_obj.has_previous(),
        "total": paginator.count,
    })


def doctor_detail(request, pk):
    doctor = get_object_or_404(DoctorProfile.objects.bookable().with_avg_rating(), pk=pk)
    reviews = Review.objects.for_doctor(doctor)
    days = get_free_slots(doctor)
    recent = request.session.get("recently_viewed_doctors", [])
    if pk in recent:
        recent.remove(pk)
    recent.insert(0, pk)
    request.session["recently_viewed_doctors"] = recent[:5]
    request.session.modified = True
    recent_doctors = _get_recent_doctors(request, exclude_pk=pk)
    user = request.user.username if request.user.is_authenticated else "anonymous"
    logger.info(f"doctor detail viewed doctor={pk} user={user}")
    response = render(request, "doctors/doctor_detail.html", {
        "doctor": doctor,
        "days": days,
        "reviews": reviews,
        "recent_doctors": recent_doctors,
    })
    response.set_cookie("last_doctor_id", doctor.pk, max_age=COOKIE_MAX_AGE, samesite="Lax")
    return response


@doctor_profile_permission_required("appointments.view_appointment")
def dashboard(request):
    doctor = request.doctor
    base = Appointment.objects.for_doctor(doctor)
    today_appointments = base.today().exclude(status=Appointment.Status.CANCELLED)
    upcoming_count = base.filter(
        appointment_date__gte=timezone.localdate(),
        status=Appointment.Status.CONFIRMED,
    ).count()
    total_count = base.count()
    logger.info(f"doctor dashboard doctor={doctor.pk} user={request.user.username}")
    return render(request, "doctors/dashboard.html", {
        "doctor": doctor,
        "today_appointments": today_appointments,
        "upcoming_count": upcoming_count,
        "total_count": total_count,
    })


@doctor_permission_required("doctors.change_doctorprofile")
def profile_edit(request):
    profile = getattr(request.user, "doctor_profile", None)
    if profile is None:
        profile = DoctorProfile(user=request.user)
    form = DoctorProfileForm(request.POST or None, instance=profile)
    if request.method == "POST":
        if form.is_valid():
            obj = form.save()
            logger.info(f"doctor profile saved user={request.user.username} doctor={obj.pk}")
            messages.success(request, "مشخصات شما ذخیره شد.")
            return redirect("doctors:dashboard")
        logger.warning(f"doctor profile invalid user={request.user.username}")
    return render(request, "form_page.html", {"form": form, "title": "مشخصات و تخصص پزشک", "submit_label": "ذخیره"})


@doctor_profile_permission_required("doctors.view_doctoravailability")
def schedule(request):
    doctor = request.doctor
    availabilities = DoctorAvailability.objects.for_doctor(doctor).order_by("weekday", "start_time")
    times_off = DoctorTimeOff.objects.for_doctor(doctor).upcoming().order_by("date", "start_time")
    return render(request, "doctors/schedule.html", {
        "availabilities": availabilities,
        "times_off": times_off,
    })


@doctor_profile_permission_required("doctors.add_doctoravailability")
def availability_create(request):
    form = DoctorAvailabilityForm(request.POST or None, instance=DoctorAvailability(doctor=request.doctor))
    if request.method == "POST":
        if form.is_valid():
            obj = form.save()
            logger.info(f"availability created doctor={request.doctor.pk} id={obj.pk}")
            messages.success(request, "برنامه حضور ثبت شد.")
            return redirect("doctors:schedule")
        logger.warning(f"availability invalid doctor={request.doctor.pk}")
    return render(request, "form_page.html", {
        "form": form, "title": "افزودن روز و ساعت حضور", "description": "تاریخ‌های اعتبار اختیاری هستند.",
    })


@require_POST
@doctor_profile_permission_required("doctors.delete_doctoravailability")
def availability_delete(request, pk):
    obj = get_object_or_404(DoctorAvailability.objects.for_doctor(request.doctor), pk=pk)
    obj.delete()
    logger.info(f"availability deleted doctor={request.doctor.pk} id={pk}")
    messages.success(request, "برنامه حضور حذف شد.")
    return redirect("doctors:schedule")


@doctor_profile_permission_required("doctors.add_doctortimeoff")
def timeoff_create(request):
    form = DoctorTimeOffForm(request.POST or None, instance=DoctorTimeOff(doctor=request.doctor))
    if request.method == "POST":
        if form.is_valid():
            obj = form.save()
            logger.info(f"timeoff created doctor={request.doctor.pk} id={obj.pk} date={obj.date}")
            messages.success(request, "زمان عدم حضور ثبت شد.")
            return redirect("doctors:schedule")
        logger.warning(f"timeoff invalid doctor={request.doctor.pk}")
    return render(request, "form_page.html", {
        "form": form, "title": "ثبت زمان عدم حضور", "description": "اگر ساعت‌ها را خالی بگذارید، کل روز تعطیل می‌شود.",
    })


@require_POST
@doctor_profile_permission_required("doctors.delete_doctortimeoff")
def timeoff_delete(request, pk):
    obj = get_object_or_404(DoctorTimeOff.objects.for_doctor(request.doctor), pk=pk)
    obj.delete()
    logger.info(f"timeoff deleted doctor={request.doctor.pk} id={pk}")
    messages.success(request, "زمان عدم حضور حذف شد.")
    return redirect("doctors:schedule")
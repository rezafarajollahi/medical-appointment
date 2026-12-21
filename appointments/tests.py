from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.groups import assign_user_to_group, ensure_groups
from accounts.models import PatientProfile, User
from doctors.models import DoctorAvailability, DoctorProfile, Specialty

from .models import Appointment, AppointmentNotification, Review
from .services import (
    BookingError,
    book_appointment,
    cancel_appointment,
    get_free_slots,
    model_weekday,
)


def make_patient(username, index):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="TestPass123",
        first_name="بیمار",
        last_name="تستی",
        role="patient",
        phone_number=f"0915000{index:04d}",
        national_id=f"5{index:09d}",
    )
    assign_user_to_group(user)
    PatientProfile.objects.get_or_create(user=user)
    return user


def make_doctor(username, index, verified=True, duration=30):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="TestPass123",
        first_name="دکتر",
        last_name=f"تستی{index}",
        role="doctor",
        phone_number=f"0916000{index:04d}",
        national_id=f"6{index:09d}",
    )
    assign_user_to_group(user)
    spec, _ = Specialty.objects.get_or_create(
        slug="testspec", defaults={"name": "تست"}
    )
    doctor = DoctorProfile.objects.create(
        user=user,
        specialty=spec,
        medical_code=f"NP-AP-{index}",
        clinic_address="تهران",
        visit_fee=100000,
        visit_duration=duration,
        is_verified=verified,
        is_active=True,
    )
    return doctor


def add_availability_for_tomorrow(doctor):
    tomorrow = timezone.localdate() + timedelta(days=1)
    DoctorAvailability.objects.create(
        doctor=doctor,
        weekday=model_weekday(tomorrow),
        start_time=time(9, 0),
        end_time=time(12, 0),
    )
    return tomorrow


class BookingServiceTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("bkp1", 701)
        self.patient2 = make_patient("bkp2", 702)
        self.doctor = make_doctor("bkd1", 703)
        self.tomorrow = add_availability_for_tomorrow(self.doctor)

    def test_book_success(self):
        days = get_free_slots(self.doctor)
        self.assertTrue(len(days) > 0)
        day = days[0]["date"]
        start = days[0]["slots"][0]["start"]
        appt = book_appointment(self.patient, self.doctor, day, start, "تست")
        self.assertEqual(appt.status, Appointment.Status.CONFIRMED)
        self.assertEqual(
            AppointmentNotification.objects.filter(appointment=appt).count(), 1
        )

    def test_double_booking_same_slot_fails(self):
        days = get_free_slots(self.doctor)
        day = days[0]["date"]
        start = days[0]["slots"][0]["start"]
        book_appointment(self.patient, self.doctor, day, start)
        with self.assertRaises(BookingError):
            book_appointment(self.patient2, self.doctor, day, start)

    def test_patient_conflict_fails(self):
        doctor2 = make_doctor("bkd2", 704)
        add_availability_for_tomorrow(doctor2)
        days = get_free_slots(self.doctor)
        day = days[0]["date"]
        start = days[0]["slots"][0]["start"]
        book_appointment(self.patient, self.doctor, day, start)
        with self.assertRaises(BookingError):
            book_appointment(self.patient, doctor2, day, start)

    def test_unverified_doctor_fails(self):
        bad = make_doctor("bkd3", 705, verified=False)
        add_availability_for_tomorrow(bad)
        with self.assertRaises(BookingError):
            book_appointment(
                self.patient, bad, self.tomorrow, time(9, 0)
            )


class CancelServiceTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("ccp1", 711)
        self.doctor = make_doctor("ccd1", 712)
        add_availability_for_tomorrow(self.doctor)
        days = get_free_slots(self.doctor)
        self.appt = book_appointment(
            self.patient, self.doctor, days[0]["date"], days[0]["slots"][0]["start"]
        )

    def test_cancel_success(self):
        cancel_appointment(self.appt, "تغییر برنامه")
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Appointment.Status.CANCELLED)
        self.assertTrue(self.appt.cancelled_at is not None)

    def test_cancel_twice_fails(self):
        cancel_appointment(self.appt, "دلیل")
        with self.assertRaises(BookingError):
            cancel_appointment(self.appt, "دوباره")


class ReviewModelTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("rvp1", 721)
        self.doctor = make_doctor("rvd1", 722)
        self.past = timezone.localdate() - timedelta(days=2)

    def test_review_only_for_completed(self):
        appt = Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            appointment_date=self.past,
            start_time=time(9, 0), end_time=time(9, 30),
            status=Appointment.Status.CONFIRMED,
        )
        review = Review(appointment=appt, rating=5, comment="خوب")
        with self.assertRaises(ValidationError):
            review.full_clean()

    def test_review_ok_for_completed(self):
        appt = Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            appointment_date=self.past,
            start_time=time(10, 0), end_time=time(10, 30),
            status=Appointment.Status.COMPLETED,
        )
        review = Review(appointment=appt, rating=4, comment="خوب")
        review.full_clean()
        review.save()
        self.assertEqual(Review.objects.for_doctor(self.doctor).count(), 1)


class BookViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("vbp1", 731)
        self.doctor = make_doctor("vbd1", 732)
        add_availability_for_tomorrow(self.doctor)
        days = get_free_slots(self.doctor)
        self.day = days[0]["date"]
        self.start = days[0]["slots"][0]["start"]
        self.url = reverse(
            "appointments:book",
            args=[self.doctor.pk, self.day.isoformat(), self.start.strftime("%H-%M")],
        )

    def test_book_view_get_and_post(self):
        self.client.login(username="vbp1", password="TestPass123")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        response = self.client.post(self.url, {"patient_description": "سردرد"})
        self.assertRedirects(response, reverse("appointments:my_appointments"))
        self.assertTrue(
            Appointment.objects.filter(patient=self.patient, doctor=self.doctor).exists()
        )
        self.assertIn("last_booking_id", self.client.session)

    def test_doctor_cannot_book(self):
        self.client.login(username="vbd1", password="TestPass123")
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("home"))


class PatientPagesTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("dsp1", 741)
        self.doctor = make_doctor("dsd1", 742)
        add_availability_for_tomorrow(self.doctor)
        days = get_free_slots(self.doctor)
        book_appointment(
            self.patient, self.doctor, days[0]["date"], days[0]["slots"][0]["start"]
        )

    def test_dashboard_and_list(self):
        self.client.login(username="dsp1", password="TestPass123")
        r1 = self.client.get(reverse("appointments:patient_dashboard"))
        r2 = self.client.get(reverse("appointments:my_appointments"))
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertContains(r1, "نوبت پیش رو")

    def test_doctor_cannot_open_patient_dashboard(self):
        self.client.login(username="dsd1", password="TestPass123")
        response = self.client.get(reverse("appointments:patient_dashboard"))
        self.assertRedirects(response, reverse("home"))


class CancelReviewViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("crp1", 751)
        self.doctor = make_doctor("crd1", 752)
        add_availability_for_tomorrow(self.doctor)
        days = get_free_slots(self.doctor)
        self.appt = book_appointment(
            self.patient, self.doctor, days[0]["date"], days[0]["slots"][0]["start"]
        )

    def test_cancel_view(self):
        self.client.login(username="crp1", password="TestPass123")
        url = reverse("appointments:cancel", args=[self.appt.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"reason": "کاری پیش آمد"})
        self.assertRedirects(response, reverse("appointments:my_appointments"))
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Appointment.Status.CANCELLED)

    def test_review_view_for_completed(self):
        self.appt.status = Appointment.Status.COMPLETED
        self.appt.save()
        self.client.login(username="crp1", password="TestPass123")
        url = reverse("appointments:review", args=[self.appt.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"rating": 5, "comment": "عالی"})
        self.assertRedirects(response, reverse("appointments:my_appointments"))
        self.assertTrue(Review.objects.filter(appointment=self.appt).exists())


class DoctorSideViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_patient("sdp1", 761)
        self.doctor = make_doctor("sdd1", 762)
        add_availability_for_tomorrow(self.doctor)
        days = get_free_slots(self.doctor)
        self.future = book_appointment(
            self.patient, self.doctor, days[0]["date"], days[0]["slots"][0]["start"]
        )
        self.past = Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            appointment_date=timezone.localdate() - timedelta(days=1),
            start_time=time(9, 0), end_time=time(9, 30),
            status=Appointment.Status.CONFIRMED,
        )

    def test_doctor_list_scopes(self):
        self.client.login(username="sdd1", password="TestPass123")
        for scope in ["today", "upcoming", "past", "cancelled"]:
            response = self.client.get(reverse("appointments:doctor_list") + f"?scope={scope}")
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session["doctor_scope"], "cancelled")

    def test_update_status_past_ok_future_fails(self):
        self.client.login(username="sdd1", password="TestPass123")
        url_past = reverse("appointments:update_status", args=[self.past.pk])
        r1 = self.client.post(url_past, {"status": "completed"})
        self.assertEqual(r1.status_code, 302)
        self.past.refresh_from_db()
        self.assertEqual(self.past.status, Appointment.Status.COMPLETED)

        url_future = reverse("appointments:update_status", args=[self.future.pk])
        r2 = self.client.post(url_future, {"status": "completed"})
        self.assertEqual(r2.status_code, 302)
        self.future.refresh_from_db()
        self.assertEqual(self.future.status, Appointment.Status.CONFIRMED)

from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.groups import assign_user_to_group, ensure_groups
from accounts.models import User
from appointments.models import Review
from appointments.services import model_weekday

from .models import DoctorAvailability, DoctorProfile, Specialty


def make_patient(username, index):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="TestPass123",
        first_name="بیمار",
        last_name="تستی",
        role="patient",
        phone_number=f"0913000{index:04d}",
        national_id=f"3{index:09d}",
    )
    assign_user_to_group(user)
    return user


def make_doctor(username, index, verified=True, specialty=None):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="TestPass123",
        first_name="دکتر",
        last_name=f"تستی{index}",
        role="doctor",
        phone_number=f"0914000{index:04d}",
        national_id=f"4{index:09d}",
    )
    assign_user_to_group(user)
    if specialty is None:
        specialty, _ = Specialty.objects.get_or_create(
            slug="general", defaults={"name": "عمومی"}
        )
    doctor = DoctorProfile.objects.create(
        user=user,
        specialty=specialty,
        medical_code=f"NP-TEST-{index}",
        clinic_address="تهران",
        visit_fee=100000,
        visit_duration=30,
        is_verified=verified,
        is_active=True,
    )
    return doctor


class ManagerTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.spec, _ = Specialty.objects.get_or_create(
            slug="heart", defaults={"name": "قلب"}
        )

    def test_bookable_only_verified_active(self):
        make_doctor("md1", 101, verified=True, specialty=self.spec)
        make_doctor("md2", 102, verified=False, specialty=self.spec)
        self.assertEqual(DoctorProfile.objects.bookable().count(), 1)

    def test_search(self):
        make_doctor("md3", 103, verified=True, specialty=self.spec)
        qs = DoctorProfile.objects.bookable().search(q="تستی103")
        self.assertEqual(qs.count(), 1)
        qs2 = DoctorProfile.objects.bookable().search(q="ناموجود")
        self.assertEqual(qs2.count(), 0)

    def test_specialty_active(self):
        Specialty.objects.create(name="غیرفعال", slug="off", is_active=False)
        self.assertTrue(Specialty.objects.active().filter(slug="heart").exists())
        self.assertFalse(Specialty.objects.active().filter(slug="off").exists())


class AvailabilityValidationTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.doctor = make_doctor("av1", 111, verified=True)

    def test_overlapping_rejected(self):
        DoctorAvailability.objects.create(
            doctor=self.doctor, weekday=0,
            start_time=time(9, 0), end_time=time(12, 0),
        )
        obj = DoctorAvailability(
            doctor=self.doctor, weekday=0,
            start_time=time(10, 0), end_time=time(11, 0),
        )
        with self.assertRaises(ValidationError):
            obj.full_clean()

    def test_end_before_start_rejected(self):
        obj = DoctorAvailability(
            doctor=self.doctor, weekday=1,
            start_time=time(12, 0), end_time=time(9, 0),
        )
        with self.assertRaises(ValidationError):
            obj.full_clean()


class DoctorListViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.spec, _ = Specialty.objects.get_or_create(
            slug="skin", defaults={"name": "پوست"}
        )
        for i in range(7):
            make_doctor(f"pg{i}", 200 + i, verified=True, specialty=self.spec)

    def test_list_pagination(self):
        url = reverse("doctors:list")
        r1 = self.client.get(url)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(len(r1.context["page_obj"]), 6)
        r2 = self.client.get(url + "?page=2")
        self.assertEqual(len(r2.context["page_obj"]), 1)

    def test_search_filters(self):
        url = reverse("doctors:list")
        response = self.client.get(url + "?q=تستی200")
        self.assertEqual(response.context["total_count"], 1)

    def test_cookie_and_session(self):
        url = reverse("doctors:list")
        response = self.client.get(url + "?q=تستی")
        self.assertIn("doctor_list_visits", response.cookies)
        self.assertIn("last_search", self.client.session)


class DoctorSearchApiTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.spec, _ = Specialty.objects.get_or_create(
            slug="eye", defaults={"name": "چشم"}
        )
        make_doctor("api1", 301, verified=True, specialty=self.spec)

    def test_api_json(self):
        url = reverse("doctors:api_search")
        response = self.client.get(url + "?q=تستی301")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("results", data)
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["results"][0]["specialty"], "چشم")

    def test_api_empty(self):
        url = reverse("doctors:api_search")
        response = self.client.get(url + "?q=ناموجود")
        self.assertEqual(response.json()["total"], 0)


class DoctorDetailViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.doctor = make_doctor("dt1", 401, verified=True)

    def test_detail_session_and_cookie(self):
        url = reverse("doctors:detail", args=[self.doctor.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.doctor.pk, self.client.session["recently_viewed_doctors"])
        self.assertIn("last_doctor_id", response.cookies)

    def test_unverified_404(self):
        d2 = make_doctor("dt2", 402, verified=False)
        url = reverse("doctors:detail", args=[d2.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)


class DoctorPermissionViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.doctor = make_doctor("perm1", 501, verified=True)
        self.patient = make_patient("pperm1", 502)

    def test_doctor_can_open_dashboard(self):
        self.client.login(username="perm1", password="TestPass123")
        response = self.client.get(reverse("doctors:dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_patient_cannot_open_dashboard(self):
        self.client.login(username="pperm1", password="TestPass123")
        response = self.client.get(reverse("doctors:dashboard"))
        self.assertRedirects(response, reverse("home"))

    def test_availability_create(self):
        self.client.login(username="perm1", password="TestPass123")
        url = reverse("doctors:availability_create")
        response = self.client.post(url, {
            "weekday": 0, "start_time": "09:00", "end_time": "12:00",
            "valid_from": "", "valid_to": "",
        })
        self.assertRedirects(response, reverse("doctors:schedule"))
        self.assertEqual(DoctorAvailability.objects.for_doctor(self.doctor).count(), 1)

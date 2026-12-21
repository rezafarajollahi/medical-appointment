from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .groups import (
    DOCTOR_GROUP,
    PATIENT_GROUP,
    assign_user_to_group,
    ensure_groups,
)
from .models import PatientProfile, User
from .tokens import account_activation_token


def make_user(username, role="patient", password="TestPass123", active=True, index=1):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=password,
        first_name="تستی",
        last_name="تستی",
        role=role,
        phone_number=f"0912000{index:04d}",
        national_id=f"{index:010d}",
    )
    user.is_active = active
    user.save()
    return user


class UserManagerTest(TestCase):
    def test_patients_and_doctors(self):
        make_user("p1", role="patient", index=21)
        make_user("d1", role="doctor", index=22)
        make_user("p2", role="patient", index=23, active=False)

        self.assertEqual(User.objects.patients().count(), 1)
        self.assertEqual(User.objects.doctors().count(), 1)
        self.assertEqual(User.objects.active().count(), 2)


class PatientProfileManagerTest(TestCase):
    def test_with_medical_notes(self):
        u1 = make_user("pp1", index=31)
        u2 = make_user("pp2", index=32)
        PatientProfile.objects.create(user=u1, medical_notes="حساسیت")
        PatientProfile.objects.create(user=u2, medical_notes="")
        self.assertEqual(PatientProfile.objects.with_medical_notes().count(), 1)


class GroupsTest(TestCase):
    def test_ensure_and_assign(self):
        groups = ensure_groups()
        self.assertIn(PATIENT_GROUP, groups)
        self.assertIn(DOCTOR_GROUP, groups)

        patient = make_user("gp1", role="patient", index=41)
        doctor = make_user("gd1", role="doctor", index=42)
        assign_user_to_group(patient)
        assign_user_to_group(doctor)

        self.assertTrue(patient.groups.filter(name=PATIENT_GROUP).exists())
        self.assertTrue(doctor.groups.filter(name=DOCTOR_GROUP).exists())
        self.assertTrue(patient.has_perm("appointments.add_appointment"))
        self.assertTrue(doctor.has_perm("doctors.add_doctoravailability"))


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignupActivationTest(TestCase):
    def test_signup_creates_inactive_and_sends_email(self):
        url = reverse("accounts:signup_patient")
        data = {
            "username": "newpatient",
            "first_name": "علی",
            "last_name": "رضایی",
            "email": "newpatient@example.com",
            "phone_number": "09123456789",
            "national_id": "1234567890",
            "password1": "StrongPass123",
            "password2": "StrongPass123",
        }
        response = self.client.post(url, data)
        self.assertRedirects(response, reverse("accounts:login"))

        user = User.objects.get(username="newpatient")
        self.assertFalse(user.is_active)
        self.assertEqual(user.role, "patient")
        self.assertTrue(PatientProfile.objects.filter(user=user).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/activate/", mail.outbox[0].body)

    def test_activate_valid_token(self):
        user = make_user("toactivate", index=51, active=False)
        PatientProfile.objects.create(user=user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = account_activation_token.make_token(user)
        url = reverse("accounts:activate", args=[uid, token])

        response = self.client.get(url)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.groups.filter(name=PATIENT_GROUP).exists())
        self.assertEqual(response.status_code, 302)

    def test_activate_invalid_token(self):
        user = make_user("badtoken", index=52, active=False)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        url = reverse("accounts:activate", args=[uid, "wrong-token"])
        response = self.client.get(url)
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertRedirects(response, reverse("accounts:login"))


class LoginInactiveTest(TestCase):
    def test_inactive_cannot_login(self):
        make_user("inactive1", index=61, active=False, password="TestPass123")
        url = reverse("accounts:login")
        response = self.client.post(url, {"username": "inactive1", "password": "TestPass123"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "هنوز فعال نشده")

    def test_active_can_login(self):
        make_user("active1", index=62, active=True, password="TestPass123")
        ok = self.client.login(username="active1", password="TestPass123")
        self.assertTrue(ok)


class PatientProfileViewTest(TestCase):
    def setUp(self):
        ensure_groups()
        self.patient = make_user("pv1", role="patient", index=71)
        assign_user_to_group(self.patient)
        PatientProfile.objects.create(user=self.patient)
        self.doctor = make_user("dv1", role="doctor", index=72)
        assign_user_to_group(self.doctor)

    def test_patient_can_edit(self):
        self.client.login(username="pv1", password="TestPass123")
        url = reverse("accounts:patient_profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_doctor_cannot_edit(self):
        self.client.login(username="dv1", password="TestPass123")
        url = reverse("accounts:patient_profile")
        response = self.client.get(url)
        self.assertRedirects(response, reverse("home"))

    def test_anonymous_redirects(self):
        url = reverse("accounts:patient_profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models


class UserQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def patients(self):
        return self.filter(role="patient", is_active=True)

    def doctors(self):
        return self.filter(role="doctor", is_active=True)


class UserManager(DjangoUserManager):
    """جایگزین منیجر پیش‌فرض یوزر. متدهای createsuperuser و create_user را نگه می‌دارد."""

    def get_queryset(self):
        return UserQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def patients(self):
        return self.get_queryset().patients()

    def doctors(self):
        return self.get_queryset().doctors()


class PatientProfileQuerySet(models.QuerySet):
    def with_medical_notes(self):
        return self.exclude(medical_notes="").select_related("user")

    def complete(self):
        return self.filter(date_of_birth__isnull=False).exclude(gender="")


class PatientProfileManager(models.Manager):
    def get_queryset(self):
        return PatientProfileQuerySet(self.model, using=self._db)

    def with_medical_notes(self):
        return self.get_queryset().with_medical_notes()

    def complete(self):
        return self.get_queryset().complete()
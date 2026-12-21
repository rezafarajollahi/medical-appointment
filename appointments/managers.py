from django.db import models
from django.db.models import Avg
from django.utils import timezone


class AppointmentQuerySet(models.QuerySet):
    def active(self):
        return self.exclude(status="cancelled")

    def upcoming(self):
        return self.filter(
            appointment_date__gte=timezone.localdate(),
            status__in=["pending", "confirmed"],
        ).order_by("appointment_date", "start_time")

    def past(self):
        return self.filter(
            appointment_date__lt=timezone.localdate()
        ).order_by("-appointment_date", "-start_time")

    def today(self):
        return self.filter(
            appointment_date=timezone.localdate()
        ).order_by("start_time")

    def for_patient(self, user):
        return self.filter(patient=user).select_related(
            "doctor__user",
            "doctor__specialty",
            "review",
        )

    def for_doctor(self, doctor):
        return self.filter(doctor=doctor).select_related("patient")

    def cancellable(self):
        return self.filter(
            status__in=["pending", "confirmed"],
            appointment_date__gte=timezone.localdate(),
        )

    def completed(self):
        return self.filter(status="completed")


class AppointmentManager(models.Manager):
    def get_queryset(self):
        return AppointmentQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def upcoming(self):
        return self.get_queryset().upcoming()

    def past(self):
        return self.get_queryset().past()

    def today(self):
        return self.get_queryset().today()

    def for_patient(self, user):
        return self.get_queryset().for_patient(user)

    def for_doctor(self, doctor):
        return self.get_queryset().for_doctor(doctor)

    def cancellable(self):
        return self.get_queryset().cancellable()

    def completed(self):
        return self.get_queryset().completed()


class ReviewQuerySet(models.QuerySet):
    def visible(self):
        return self.filter(is_visible=True).select_related(
            "appointment__patient",
            "appointment__doctor__user",
        )

    def for_doctor(self, doctor):
        return self.visible().filter(appointment__doctor=doctor)


class ReviewManager(models.Manager):
    def get_queryset(self):
        return ReviewQuerySet(self.model, using=self._db)

    def visible(self):
        return self.get_queryset().visible()

    def for_doctor(self, doctor):
        return self.get_queryset().for_doctor(doctor)

    def average_for_doctor(self, doctor):
        return self.for_doctor(doctor).aggregate(avg=Avg("rating"))["avg"]


class AppointmentNotificationQuerySet(models.QuerySet):
    def pending(self):
        return self.filter(status="pending")

    def failed(self):
        return self.filter(status="failed")

    def for_recipient(self, user):
        return self.filter(recipient=user)


class AppointmentNotificationManager(models.Manager):
    def get_queryset(self):
        return AppointmentNotificationQuerySet(self.model, using=self._db)

    def pending(self):
        return self.get_queryset().pending()

    def failed(self):
        return self.get_queryset().failed()

    def for_recipient(self, user):
        return self.get_queryset().for_recipient(user)
from django.db import models
from django.db.models import Avg, Q
from django.utils import timezone


class SpecialtyQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class SpecialtyManager(models.Manager):
    def get_queryset(self):
        return SpecialtyQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()


class DoctorProfileQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True, user__is_active=True)

    def verified(self):
        return self.filter(is_verified=True)

    def bookable(self):
        """پزشک‌هایی که در سایت نمایش داده می‌شوند: فعال + تاییدشده."""
        return self.filter(
            is_active=True,
            is_verified=True,
            user__is_active=True,
        )

    def with_avg_rating(self):
        return self.select_related("user", "specialty").annotate(
            avg_rating=Avg(
                "appointments__review__rating",
                filter=Q(appointments__review__is_visible=True),
            )
        )

    def search(self, q="", specialty=None):
        qs = self
        if q:
            for term in q.split():
                qs = qs.filter(
                    Q(user__first_name__icontains=term)
                    | Q(user__last_name__icontains=term)
                )
        if specialty:
            qs = qs.filter(specialty=specialty)
        return qs


class DoctorProfileManager(models.Manager):
    def get_queryset(self):
        return DoctorProfileQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def verified(self):
        return self.get_queryset().verified()

    def bookable(self):
        return self.get_queryset().bookable()

    def with_avg_rating(self):
        return self.get_queryset().with_avg_rating()

    def search(self, q="", specialty=None):
        return self.get_queryset().search(q=q, specialty=specialty)


class DoctorAvailabilityQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def for_doctor(self, doctor):
        return self.filter(doctor=doctor)

    def for_weekday(self, weekday):
        return self.filter(weekday=weekday)

    def overlapping(self, doctor, weekday, start, end, exclude_pk=None):
        qs = self.filter(
            doctor=doctor,
            weekday=weekday,
            is_active=True,
            start_time__lt=end,
            end_time__gt=start,
        )
        if exclude_pk:
            qs = qs.exclude(pk=exclude_pk)
        return qs


class DoctorAvailabilityManager(models.Manager):
    def get_queryset(self):
        return DoctorAvailabilityQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def for_doctor(self, doctor):
        return self.get_queryset().for_doctor(doctor)

    def for_weekday(self, weekday):
        return self.get_queryset().for_weekday(weekday)

    def overlapping(self, doctor, weekday, start, end, exclude_pk=None):
        return self.get_queryset().overlapping(
            doctor, weekday, start, end, exclude_pk=exclude_pk
        )


class DoctorTimeOffQuerySet(models.QuerySet):
    def upcoming(self):
        return self.filter(date__gte=timezone.localdate())

    def for_doctor(self, doctor):
        return self.filter(doctor=doctor)

    def full_day(self):
        return self.filter(start_time__isnull=True)

    def on_date(self, date):
        return self.filter(date=date)


class DoctorTimeOffManager(models.Manager):
    def get_queryset(self):
        return DoctorTimeOffQuerySet(self.model, using=self._db)

    def upcoming(self):
        return self.get_queryset().upcoming()

    def for_doctor(self, doctor):
        return self.get_queryset().for_doctor(doctor)

    def full_day(self):
        return self.get_queryset().full_day()

    def on_date(self, date):
        return self.get_queryset().on_date(date)
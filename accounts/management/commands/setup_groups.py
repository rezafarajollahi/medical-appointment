from django.core.management.base import BaseCommand

from accounts.groups import assign_user_to_group, ensure_groups
from accounts.models import User


class Command(BaseCommand):
    help = "ساخت گروه‌های بیمار و پزشک و عضو کردن کاربران موجود"

    def handle(self, *args, **options):
        ensure_groups()

        patient_count = 0
        doctor_count = 0

        users = User.objects.filter(is_superuser=False)
        for user in users:
            group = assign_user_to_group(user)
            if group is None:
                continue
            if group.name == "patient":
                patient_count += 1
            elif group.name == "doctor":
                doctor_count += 1

        self.stdout.write(self.style.SUCCESS("گروه‌ها ساخته شدند."))
        self.stdout.write(f"بیماران عضو شده: {patient_count}")
        self.stdout.write(f"پزشکان عضو شده: {doctor_count}")
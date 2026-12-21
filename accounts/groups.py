import logging

from django.contrib.auth.models import Group, Permission

logger = logging.getLogger("accounts")

PATIENT_GROUP = "patient"
DOCTOR_GROUP = "doctor"

PATIENT_PERMS = [
    ("doctors", "view_specialty"),
    ("doctors", "view_doctorprofile"),
    ("appointments", "view_appointment"),
    ("appointments", "add_appointment"),
    ("appointments", "change_appointment"),
    ("appointments", "view_review"),
    ("appointments", "add_review"),
    ("accounts", "view_patientprofile"),
    ("accounts", "change_patientprofile"),
]

DOCTOR_PERMS = [
    ("doctors", "view_specialty"),
    ("doctors", "view_doctorprofile"),
    ("doctors", "change_doctorprofile"),
    ("doctors", "view_doctoravailability"),
    ("doctors", "add_doctoravailability"),
    ("doctors", "change_doctoravailability"),
    ("doctors", "delete_doctoravailability"),
    ("doctors", "view_doctortimeoff"),
    ("doctors", "add_doctortimeoff"),
    ("doctors", "change_doctortimeoff"),
    ("doctors", "delete_doctortimeoff"),
    ("appointments", "view_appointment"),
    ("appointments", "change_appointment"),
    ("appointments", "view_review"),
    ("accounts", "view_user"),
    ("accounts", "view_patientprofile"),
]


def ensure_groups():
    created = {}
    for group_name, perms in [
        (PATIENT_GROUP, PATIENT_PERMS),
        (DOCTOR_GROUP, DOCTOR_PERMS),
    ]:
        group, _ = Group.objects.get_or_create(name=group_name)
        for app_label, codename in perms:
            try:
                perm = Permission.objects.get(
                    content_type__app_label=app_label,
                    codename=codename,
                )
                group.permissions.add(perm)
            except Permission.DoesNotExist:
                logger.warning(f"permission not found {app_label}.{codename}")
        created[group_name] = group
    return created


def assign_user_to_group(user):
    if user.is_superuser:
        return None

    groups = ensure_groups()

    if user.role == "patient":
        user.groups.add(groups[PATIENT_GROUP])
        user.groups.remove(groups[DOCTOR_GROUP])
        logger.info(f"user {user.username} added to patient group")
        return groups[PATIENT_GROUP]

    if user.role == "doctor":
        user.groups.add(groups[DOCTOR_GROUP])
        user.groups.remove(groups[PATIENT_GROUP])
        logger.info(f"user {user.username} added to doctor group")
        return groups[DOCTOR_GROUP]

    return None
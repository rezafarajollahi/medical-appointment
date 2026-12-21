import logging

from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import account_activation_token

logger = logging.getLogger("accounts")


def build_activation_url(request, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = account_activation_token.make_token(user)
    url = f"http://{request.get_host()}/accounts/activate/{uid}/{token}/"
    return url, uid, token


def send_activation_email(request, user):
    activation_url, uid, token = build_activation_url(request, user)
    subject = "فعال‌سازی حساب کاربری نوبت‌دهی پزشکی"
    message = render_to_string(
        "accounts/activation_email.txt",
        {"user": user, "activation_url": activation_url},
    )
    send_mail(subject, message, None, [user.email], fail_silently=False)
    logger.info(f"activation email sent user={user.username} email={user.email}")
    return activation_url
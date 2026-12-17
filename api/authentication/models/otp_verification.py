from django.conf import settings
from django.db import transaction, models as dj_models
from django.utils import timezone
from django.contrib.auth.hashers import check_password

from includes.helpers import InvalidInputError, PrimaryKeyMixin, DateHistoryMixin
from api.authentication import OTPServiceEnums

from .user import User


MAX_OTP_ATTEMPTS = 5  # Maximum number of attempts allowed for OTP verification


class OTPVerificationToken(PrimaryKeyMixin, DateHistoryMixin):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="otp_tokens",
    )

    otp_hash = dj_models.CharField(max_length=128)

    service = dj_models.CharField(
        max_length=225,
        choices=OTPServiceEnums.choices,
    )

    expires_at = dj_models.DateTimeField()
    attempts = dj_models.PositiveSmallIntegerField(default=0)

    is_used = dj_models.BooleanField(default=False)

    class Meta:
        db_table = "otp_tokens"

        indexes = [
            dj_models.Index(fields=["user", "service", "is_used", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.user_id} . {self.service}"

    @classmethod
    def verify_otp(
        cls,
        *,
        otp: str,
        user: "User",
        service: str,
    ) -> None:
        invalid_otp = False

        with transaction.atomic():
            otp_instance = (
                cls.objects.select_for_update()
                .filter(
                    user=user,
                    service=service,
                    is_used=False,
                )
                .order_by("-created_at")
                .first()
            )

            if otp_instance is None:
                raise InvalidInputError("OTP does not exist")

            if otp_instance.expires_at <= timezone.now():
                raise InvalidInputError("OTP has expired")

            if not check_password(otp, otp_instance.otp_hash):
                otp_instance.attempts += 1
                if otp_instance.attempts >= MAX_OTP_ATTEMPTS:
                    otp_instance.is_used = True

                otp_instance.save(update_fields=["attempts", "is_used", "updated_at"])
                invalid_otp = True
            else:
                otp_instance.is_used = True
                otp_instance.save(update_fields=["is_used", "updated_at"])

        if invalid_otp:
            raise InvalidInputError("Invalid OTP")


##TODO

# class OneTimeLoginCode(PrimaryKeyMixin, DateHistoryMixin):
#     code = dj_models.CharField(max_length=64, unique=True, db_index=True)
#     user = dj_models.ForeignKey(
#         "users.User", on_delete=dj_models.CASCADE, related_name="oauth_login_codes"
#     )
#     expires_at = dj_models.DateTimeField(db_index=True)
#     redeemed_at = dj_models.DateTimeField(null=True, blank=True)

#     class Meta:
#         db_table = "auth_one_time_login_code"
#         indexes = [dj_models.Index(fields=["expires_at"])]

#         def __str__(self) -> str:
#             return f"{self.code} -> {self.user_id} (redeemed={bool(self.redeemed_at)})"

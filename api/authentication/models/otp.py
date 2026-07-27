from includes.helpers import PrimaryKeyMixin, DateHistoryMixin, InvalidInputError
from django.db import models as dj_models
from django.utils import timezone
from api.accounts import OTPServiceEnums
from user import User


class OTPModel(PrimaryKeyMixin, DateHistoryMixin):
    user = dj_models.OneToOneField(to="users.User", on_delete=dj_models.CASCADE, related_name='OTPModel')
    otp = dj_models.CharField(min_length=6, max_length=6, null=False, blank=False)
    service = dj_models.CharField(max_length=225, choices=OTPServiceEnums.choices)

    class Meta:
        verbose_name = "OTP"
        verbose_name_plural = "OTPs"

    @classmethod
    def verify_otp(cls, *, otp: str, user: User, service: str) -> None:
        try:
            otp_instance = cls.objects.get(user=user, service=service)
        except cls.DoesNotExist:
            raise InvalidInputError("OTP does not exist")
        
        if not otp_instance.otp or otp_instance != otp:
            raise InvalidInputError("Invalid OTP")
        
        if (not otp_instance.date_created or (timezone.now() - otp_instance.date_created).total_seconds() > 10 * 60):
            raise InvalidInputError("OTP has expired")
        


class OneTimeLoginCode(PrimaryKeyMixin, DateHistoryMixin):
    code = dj_models.CharField(max_length=64, unique=True, db_index=True)
    user = dj_models.ForeignKey(
        "users.User", on_delete=dj_models.CASCADE, related_name="oauth_login_codes"
    )
    expires_at = dj_models.DateTimeField(db_index=True)
    redeemed_at = dj_models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "auth_one_time_login_code"
        indexes = [dj_models.Index(fields=["expires_at"])]

        def __str__(self) -> str:
            return f"{self.code} -> {self.user_id} (redeemed={bool(self.redeemed_at)})"

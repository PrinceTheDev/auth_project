from rest_framework import viewsets, status, permissions as rest_permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework import exceptions as rest_exceptions
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password

from django.utils import timezone
from datetime import timedelta
from django.conf import settings as dj_settings
from api.authentication.serializers import (
    UserRegistrationSerializer,
    OTPVerificationSerializer,
    NewOTPRequestSerializer,
    ForgottenPasswordChangeSerializer,
    UserRegistrationAPIResponseSerializer,
)
from includes.helpers import (
    APIResponseSerializer,
    generate_otp,
    EmailService,
)
from api.authentication.enums import OTPServiceEnums
from api.authentication.models import OTPVerificationToken
from api.authentication.throttles import (
    OTPRequestEmailThrottle,
    OTPRequestIPThrottle,
    OTPVerificationIPThrottle,
)
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema_view, extend_schema


User = get_user_model()


@extend_schema_view(
    signup=extend_schema(
        request=UserRegistrationSerializer,
        responses={
            status.HTTP_201_CREATED: UserRegistrationAPIResponseSerializer,
        },
        summary="Register a new user",
        tags=["Authentication"],
    ),
    verify_otp=extend_schema(
        request=OTPVerificationSerializer,
        responses={
            status.HTTP_200_OK: APIResponseSerializer,
        },
        summary="Verify OTp",
        tags=["Authentication"],
    ),
    request_otp=extend_schema(
        request=NewOTPRequestSerializer,
        responses={
            status.HTTP_200_OK: APIResponseSerializer,
        },
        summary="Request new OTP",
        tags=["Accounts"],
    ),
    forgotten_password_reset=extend_schema(
        request=ForgottenPasswordChangeSerializer,
        responses={
            status.HTTP_200_OK: APIResponseSerializer,
        },
        summary="Reset forgotten password",
        tags=["Accounts"],
    ),
)
class UserViewSet(viewsets.GenericViewSet):
    permission_classes = [rest_permissions.AllowAny]

    def _get_email(self, request, serializer):
        return (
            request.user.email
            if request.user.is_authenticated
            else serializer.validated_data.get("email")
        )

    def _validate_user(self, email):
        try:
            return User.objects.get(email=email)
        except User.DoesNotExist:
            raise rest_exceptions.NotFound(detail="User not found.")

    def _send_otp_email(self, user, service, otp_length=dj_settings.OTP_LENGTH):
        otp = generate_otp(length=otp_length)

        OTPVerificationToken.objects.update_or_create(
            user=user,
            service=service,
            defaults={
                "otp_hash": make_password(otp),
                "expires_at": timezone.now() + timedelta(minutes=10),
                "attempts": 0,
                "is_used": False,
            },
        )

        EmailService.send_email(
            subject="OTP from Prince Django Auth",
            template_name="general_otp_mail.html",
            context={
                "otp": otp,
                "full_name": user.get_full_name(),
                "service": service,
            },
            to_emails=[user.email],
            fail_silently=True,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="signup",
        url_name="signup",
    )
    def signup(self, request: Request) -> Response:
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        self._send_otp_email(
            user=user,
            service=OTPServiceEnums.EMAIL_VERIFICATION.value,
        )

        response_data = UserRegistrationAPIResponseSerializer(
            {
                "status": status.HTTP_201_CREATED,
                "success": True,
                "message": "You have been successfully registered. Please check your email for the OTP to verify your account.",
                "data": user,
            }
        )

        return Response(
            response_data.data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="otp-verification",
        url_name="otp-verification",
        throttle_classes=[OTPVerificationIPThrottle],
    )
    def verify_otp(self, request: Request) -> Response:
        serializer = OTPVerificationSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        otp = serializer.validated_data.get("otp")
        service = serializer.validated_data.get("service")
        email = self._get_email(request, serializer)
        user = self._validate_user(email)

        if service == OTPServiceEnums.EMAIL_VERIFICATION.value:
            OTPVerificationToken.verify_otp(otp=otp, service=service, user=user)

            user.email_verification_datetime = timezone.now()
            user.save(
                update_fields=[
                    "email_verification_datetime",
                    "updated_at",
                ]
            )
            return Response(
                APIResponseSerializer(
                    {
                        "status": status.HTTP_200_OK,
                        "success": True,
                        "message": "OTP verified successfully",
                        "data": None,
                    }
                ).data,
                status=status.HTTP_200_OK,
            )

        if service == OTPServiceEnums.FORGOT_PASSWORD.value:
            OTPVerificationToken.verify_otp(otp=otp, service=service, user=user)
            return Response(
                APIResponseSerializer(
                    {
                        "status": status.HTTP_200_OK,
                        "success": True,
                        "message": "OTP verified successfully.",
                        "data": {},
                    }
                ).data,
                status=status.HTTP_200_OK,
            )

        if service == OTPServiceEnums.ACCOUNT_REACTIVATION.value:
            OTPVerificationToken.verify_otp(otp=otp, service=service, user=user)
            user.is_active = True
            user.last_login = timezone.now()
            user.save(update_fields=["is_active", "last_login"])
            return Response(
                APIResponseSerializer(
                    {
                        "status": status.HTTP_200_OK,
                        "success": True,
                        "message": "Account reactivated successfully.",
                        "data": {
                            "access": str(RefreshToken.for_user(user).access_token),
                            "is_email_verified": user.is_email_verified,
                        },
                    }
                ).data,
                status=status.HTTP_200_OK,
            )

    @action(
        detail=False,
        methods=["post"],
        url_path="otp-request",
        url_name="otp-request",
        throttle_classes=[
            OTPRequestEmailThrottle,
            OTPRequestIPThrottle,
        ],
    )
    def request_otp(self, request: Request) -> Response:
        serializer = NewOTPRequestSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        email = self._get_email(request, serializer)
        service = serializer.validated_data.get("service")
        user = self._validate_user(email)

        if not user.can_request_new_otp(service):
            raise rest_exceptions.PermissionDenied(
                detail="You still have an active OTP."
            )

        if service == OTPServiceEnums.EMAIL_VERIFICATION.value:
            if user.is_email_verified:
                raise rest_exceptions.PermissionDenied(
                    detail="Your email is already verified."
                )

        if service == OTPServiceEnums.FORGOT_PASSWORD.value:
            if not user.is_email_verified:
                raise rest_exceptions.PermissionDenied(
                    detail="Your email is not verified. Please verify your email before requesting a password reset."
                )

        self._send_otp_email(user, service)

        return Response(
            APIResponseSerializer(
                {
                    "status": status.HTTP_200_OK,
                    "success": True,
                    "message": "OTP sent successfully",
                    "data": {},
                }
            ).data,
            status=status.HTTP_200_OK,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="forgotten-password-reset",
        url_name="forgotten-password-reset",
    )
    def forgotten_password_reset(self, request: Request) -> Response:
        serializer = ForgottenPasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data.get("email")
        otp = serializer.validated_data.get("otp")
        user = self._validate_user(email)
        OTPVerificationToken.verify_otp(
            otp=otp, service=OTPServiceEnums.FORGOT_PASSWORD.value, user=user
        )
        user.set_password(serializer.validated_data.get("password"))
        user.failed_login_attempts = 0
        user.is_locked = False
        user.save()

        return Response(
            APIResponseSerializer(
                {
                    "status": status.HTTP_200_OK,
                    "success": True,
                    "message": "Password reset successfully",
                    "data": {},
                }
            ).data,
            status=status.HTTP_200_OK,
        )

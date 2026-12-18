from rest_framework import viewsets, status, permissions as rest_permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from datetime import timedelta
from django.conf import settings as dj_settings
from rest_framework_simplejwt.tokens import RefreshToken
from api.authentication.serializers import (
    UserRegistrationSerializer,
    ProfileSerializer,
    ChangePasswordSerializer,
    OTPVerificationSerializer,
    NewOTPRequestSerializer,
    ForgottenPasswordChangeSerializer,
    UserRegistrationAPIResponseSerializer,
)
from includes.helpers import (
    APIResponseSerializer,
    generate_otp,
    EmailService,
    InvalidInputError,
    api_response,
)
from api.mail.tasks import send_email_task

from api.authentication.enums import OTPServiceEnums
from api.authentication.models import (
    OTPVerificationToken,
    UserSession,
)
from api.authentication.services.tokens import create_user_session
from api.authentication.throttles import (
    OTPRequestEmailThrottle,
    OTPRequestIPThrottle,
    OTPVerificationIPThrottle,
)
from drf_spectacular.utils import extend_schema_view, extend_schema


import logging


User = get_user_model()

logger = logging.getLogger(__name__)


@extend_schema_view(
    signup=extend_schema(
        request=UserRegistrationSerializer,
        responses={
            status.HTTP_201_CREATED: UserRegistrationAPIResponseSerializer,
        },
        summary="Register a new user",
        tags=["Authentication"],
    ),
    profile=extend_schema(
        request=ProfileSerializer,
        responses={status.HTTP_200_OK: ProfileSerializer},
        summary="Retrieve or update the authenticated user's profile",
        tags=["Profile"],
    ),
    change_password=extend_schema(
        request=ChangePasswordSerializer,
        responses={status.HTTP_200_OK: APIResponseSerializer},
        summary="Change the authenticated user's password",
        tags=["Profile"],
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

    @action(
        detail=False,
        methods=["get", "patch"],
        url_path="me",
        url_name="me",
        permission_classes=[rest_permissions.IsAuthenticated],
    )
    def profile(self, request: Request) -> Response:
        if request.method == "PATCH":
            serializer = ProfileSerializer(
                request.user,
                data=request.data,
                partial=True,
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            serializer = ProfileSerializer(request.user)

        return api_response(
            message="Profile retrieved successfully."
            if request.method == "GET"
            else "Profile updated successfully.",
            data=serializer.data,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="me/change-password",
        url_name="change-password",
        permission_classes=[rest_permissions.IsAuthenticated],
    )
    def change_password(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            user = request.user
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=["password", "updated_at"])

            UserSession.objects.filter(
                user=user,
                revoked_at__isnull=True,
            ).update(revoked_at=timezone.now(), updated_at=timezone.now())

            refresh = RefreshToken.for_user(user)
            create_user_session(
                user=user,
                refresh_token=refresh,
                request=request,
            )

        return api_response(
            message="Password changed successfully.",
            data={
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
        )

    def _get_email(self, request, serializer):
        return (
            request.user.email
            if request.user.is_authenticated
            else serializer.validated_data.get("email")
        )

    def _validate_user(self, email):
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            logger.info("User not found")
            raise InvalidInputError("Invalid email or OTP.")
        return user

    def _send_otp_email(self, user, service, otp_length=dj_settings.OTP_LENGTH):
        otp = generate_otp(length=otp_length)

        OTPVerificationToken.objects.filter(
            user=user,
            service=service,
            is_used=False,
        ).update(is_used=True)

        OTPVerificationToken.objects.create(
            user=user,
            service=service,
            otp_hash=make_password(otp),
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        subject = "OTP from Prince Django Auth"
        template_name = "general_otp_mail.html"
        context = {
            "otp": otp,
            "full_name": user.get_full_name(),
            "service": service,
        }
        to_emails = [user.email]

        def send_email():
            if dj_settings.EMAILS_ASYNC:
                try:
                    send_email_task.delay(
                        subject=subject,
                        template_name=template_name,
                        context=dict(context),
                        to_emails=list(to_emails),
                    )
                except Exception:
                    logger.exception(
                        "Failed to queue OTP email for user: %s",
                        user.email,
                    )
                return

            try:
                EmailService.send_email(
                    subject=subject,
                    template_name=template_name,
                    context=context,
                    to_emails=to_emails,
                    fail_silently=False,
                )
            except Exception:
                logger.exception("Failed to send OTP email to user: %s", user.email)

        transaction.on_commit(send_email)

    @action(
        detail=False,
        methods=["post"],
        url_path="signup",
        url_name="signup",
    )
    def signup(self, request: Request) -> Response:
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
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

        if service != OTPServiceEnums.EMAIL_VERIFICATION.value:
            raise InvalidInputError("Invalid OTP service.")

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
        user = User.objects.filter(email__iexact=email).first()

        if user is None:
            logger.info("OTP request ignored: account not found")
        else:
            eligible_for_otp = user.can_request_new_otp(service)

            if service == OTPServiceEnums.EMAIL_VERIFICATION.value:
                eligible_for_otp = eligible_for_otp and not user.is_email_verified
            elif service == OTPServiceEnums.FORGOT_PASSWORD.value:
                eligible_for_otp = eligible_for_otp and user.is_email_verified

            if eligible_for_otp:
                self._send_otp_email(user, service)
            else:
                logger.info("OTP request ignored: not eligible for OTP")

        return api_response(
            message="If the account is eligible, instructions will be sent.",
            data={},
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="forgotten-password-reset",
        url_name="forgotten-password-reset",
        throttle_classes=[OTPVerificationIPThrottle],
    )
    def forgotten_password_reset(self, request: Request) -> Response:
        serializer = ForgottenPasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data.get("email")
        otp = serializer.validated_data.get("otp")
        user = User.objects.filter(email__iexact=email).first()
        new_password = serializer.validated_data.get("password")

        if user is None:
            raise InvalidInputError("Invalid email or OTP.")

        otp_error = None

        with transaction.atomic():
            try:
                OTPVerificationToken.verify_otp(
                    otp=otp,
                    service=OTPServiceEnums.FORGOT_PASSWORD.value,
                    user=user,
                )

            except InvalidInputError as exc:
                logger.info("Password reset rejected: OTP was invalid or expired")
                otp_error = exc

            else:
                UserSession.objects.filter(
                    user=user,
                    revoked_at__isnull=True,
                ).update(revoked_at=timezone.now(), updated_at=timezone.now())

                user.set_password(new_password)
                user.failed_login_attempts = 0
                user.is_locked = False
                user.locked_until = None
                user.save(
                    update_fields=[
                        "password",
                        "failed_login_attempts",
                        "is_locked",
                        "locked_until",
                        "updated_at",
                    ]
                )

        if otp_error is not None:
            raise InvalidInputError("Invalid email or OTP.")

        return api_response(
            message="Password has been reset successfully.",
            data={},
        )

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from api.authentication.models import (
    LoginAttempt,
    OTPVerificationToken,
    SocialAuthToken,
    User,
    UserSession,
)

from django.utils import timezone


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "email",
        "first_name",
        "last_name",
        "is_active",
        "is_staff",
        "is_superuser",
        "is_locked",
        "is_email_verified",
        "date_joined",
    )
    list_filter = (
        "is_active",
        "is_staff",
        "is_superuser",
        "is_locked",
    )
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)

    readonly_fields = (
        "id",
        "date_joined",
        "last_login",
        "created_at",
        "updated_at",
        "email_verification_datetime",
        "phone_verification_datetime",
    )

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal information",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone",
                    "profile_picture",
                )
            },
        ),
        (
            "Account status",
            {
                "fields": (
                    "is_active",
                    "is_locked",
                    "failed_login_attempts",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Security and history",
            {
                "fields": (
                    "last_login_ip",
                    "email_verification_datetime",
                    "phone_verification_datetime",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "is_staff",
                    "is_superuser",
                    "is_active",
                ),
            },
        ),
    )


@admin.action(description="Revoke selected sessions")
def revoke_sessions(modeladmin, request, queryset):
    queryset.update(revoked_at=timezone.now())


@admin.register(OTPVerificationToken)
class OTPVerificationTokenAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "service",
        "is_used",
        "attempts",
        "expires_at",
        "created_at",
    )
    list_filter = ("service", "is_used")
    exclude = ("otp",)
    search_fields = ("user__email", "otp")
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    actions = (revoke_sessions,)
    list_display = (
        "user",
        "device_name",
        "ip_address",
        "expires_at",
        "last_used_at",
        "revoked_at",
        "is_active",
    )
    list_filter = ("revoked_at",)
    search_fields = (
        "user__email",
        "device_name",
        "ip_address",
        "refresh_token_jti",
    )
    readonly_fields = (
        "id",
        "user",
        "refresh_token_jti",
        "previous_jti",
        "created_at",
        "updated_at",
        "last_used_at",
        "expires_at",
    )
    ordering = ("-created_at",)


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "user",
        "ip_address",
        "is_successful",
        "created_at",
    )
    list_filter = ("is_successful", "created_at")
    search_fields = ("email", "ip_address", "user__email")
    readonly_fields = (
        "user",
        "email",
        "ip_address",
        "is_successful",
        "created_at",
    )
    ordering = ("-created_at",)


@admin.register(SocialAuthToken)
class SocialAuthTokenAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "provider",
        "provider_user_id",
        "expires_at",
        "created_at",
    )
    list_filter = ("provider",)
    search_fields = ("user__email", "provider", "provider_user_id")
    exclude = ("access_token", "refresh_token")
    readonly_fields = (
        "user",
        "provider",
        "provider_user_id",
        "access_token",
        "refresh_token",
        "created_at",
        "expires_at",
    )

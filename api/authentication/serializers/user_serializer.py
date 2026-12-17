from django.conf import settings as dj_settings
from django.core.validators import RegexValidator
from rest_framework import serializers

from includes.helpers import validate_django_password, APIResponseSerializer
from api.authentication.enums import OTPServiceEnums
from api.authentication.models import User
from api.authentication.models.user import NAME_PATTERN


name_validator = RegexValidator(
    regex=NAME_PATTERN,
    message="Name contains invalid characters",
)


def check_new_password(password: str, **user_fields) -> None:
    """
    Run AUTH_PASSWORD_VALIDATORS against an unsaved User built from
    `user_fields`, and report any failure under the "password" field.

    Building an unsaved User costs no database query, so it never reveals
    whether an account exists.
    """
    try:
        validate_django_password(password, user=User(**user_fields))
    except serializers.ValidationError as exc:
        raise serializers.ValidationError({"password": exc.detail}) from exc


class UserRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField()
    first_name = serializers.CharField(
        min_length=2, max_length=50, validators=[name_validator]
    )
    last_name = serializers.CharField(
        min_length=2, max_length=50, validators=[name_validator]
    )
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "password"]

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("This user already exists.")
        return email

    def validate(self, attrs: dict) -> dict:
        # Runs after every field validator, so attrs holds clean values
        # (lowercased email, stripped names) rather than raw input.
        check_new_password(
            attrs["password"],
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
        )
        return attrs

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(
            email=validated_data["email"],
            first_name=validated_data["first_name"].capitalize(),
            last_name=validated_data["last_name"].capitalize(),
            password=validated_data["password"],
        )


class UserRegistrationResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
        ]


class UserRegistrationAPIResponseSerializer(APIResponseSerializer):
    data = UserRegistrationResponseSerializer(read_only=True)


class ProfileSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(
        min_length=2, max_length=50, validators=[name_validator]
    )
    last_name = serializers.CharField(
        min_length=2, max_length=50, validators=[name_validator]
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "is_email_verified",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "is_email_verified", "date_joined"]


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )
    new_password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    def validate(self, attrs: dict) -> dict:
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError(
                {"current_password": "Current password is incorrect."}
            )

        check_new_password(
            attrs["new_password"],
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
        )
        return attrs


class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)


class UserLoginResponseSerializer(serializers.Serializer):
    is_email_verified = serializers.BooleanField(required=True)
    is_admin = serializers.BooleanField(required=True)
    is_superuser = serializers.BooleanField(required=True)


class UserLoginAPIResponseSerializer(APIResponseSerializer):
    data = UserLoginResponseSerializer(required=True)


class ExchangeLoginCodeQuerySerializer(serializers.Serializer):
    code = serializers.CharField(required=True)


class OTPVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    otp = serializers.CharField(
        min_length=dj_settings.OTP_LENGTH, max_length=dj_settings.OTP_LENGTH
    )
    service = serializers.ChoiceField(choices=OTPServiceEnums.choices, required=True)

    def validate(self, attrs: dict) -> dict:
        return attrs


class NewOTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    service = serializers.ChoiceField(choices=OTPServiceEnums.choices, required=True)

    def validate(self, attrs):
        return attrs


class ForgottenPasswordChangeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(
        min_length=dj_settings.OTP_LENGTH, max_length=dj_settings.OTP_LENGTH
    )
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate(self, attrs: dict) -> dict:
        check_new_password(attrs["password"], email=attrs["email"])
        return attrs

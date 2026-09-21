from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from includes.helpers import validate_password, APIResponseSerializer
from api.authentication.enums import OTPServiceEnums
from api.authentication.models import User


class UserRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        required=True,
        validators=[
            UniqueValidator(
                queryset=User.objects.all(), message="This user already exists."
            )
        ],
    )
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True, write_only=True, validators=[validate_password]
    )

    class Meta:
        model = User
        fields = [
            "email",
            "first_name",
            "last_name",
            "password",
        ]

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
    otp = serializers.CharField(required=True, min_length=6, max_length=6)
    service = serializers.ChoiceField(choices=OTPServiceEnums.choices, required=True)

    def validate(self, attrs: dict) -> dict:
        return attrs


class NewOTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    service = serializers.ChoiceField(choices=OTPServiceEnums.choices, required=True)

    def validate(self, attrs):
        return attrs


class ForgottenPasswordChangeSerializer(serializers.Serializer):
    otp = serializers.CharField(required=True)
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, validators=[validate_password])

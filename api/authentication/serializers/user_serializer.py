from rest_framework import serializers
from includes.helpers import validate_password, APIResponseSerializer
from rest_framework import exceptions as drf_exceptions
from api.accounts.enums import OTPServiceEnums
from api.authentication.models import User


class UserRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = [
            "email",
            "first_name",
            "last_name",
            "password",
        ]
        
    def create(self, validated_data: dict) -> User:
        email = validated_data.get("email")
        first_name = validated_data.get("first_name").capitalize()
        last_name = validated_data.get("last_name").capitalize()
        password = validated_data.get("password")

        # Check if user already exists
        if User.objects.filter(email=email).exists():
            raise drf_exceptions.ValidationError("This user already exists.")
        
        user = User.objects.create_user(
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=password
        )

        return user


class UserRegistrationResponseSerializer(serializers.ModelSerializers):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
        ]

class UserResgistrationAPIResponseSerializer(APIResponseSerializer):
    data = UserRegistrationResponseSerializer(read_only=True)


class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(require=True)
    password = serializers.CharField(required=True, write_only=True)


class UserLoginResponseSerializer(serializers.Serializer):
    is_email_verified = serializers.BooleanField(required=True)
    is_admin = serializers.BooleanField(required=True),
    is_superuser = serializers.BooleanField(required=True)

class UserLoginAPIResponseSerializer(APIResponseSerializer):
    data = UserLoginResponseSerializer(required=True)

class ExchangeLoginCodeQuerySerializer(serializers.Serializer):
    code = serializers.CharField(required=True)


class OPVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    otp = serializers.CharField(required=True)
    service = serializers.ChoiceField(choices=OTPServiceEnums.choices(), required=True)

    def validate(self, attrs: dict) -> dict:
        email = attrs.get("email")
        otp = attrs.get("otp")
        service = attrs.get("service")

        if (
            not attrs.get("email")
            and not self.context.get("request").user.is_authenticated
        ):
            raise drf_exceptions.ValidationError(
                "Email is required for OTP verification if the user is not authenticated."
            )


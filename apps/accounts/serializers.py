from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import authenticate
from .models import User, DoctorProfile, PatientProfile


class PatientRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=False, default='')

    class Meta:
        model = User
        fields = ['phone', 'first_name', 'last_name', 'email', 'password', 'confirm_password']

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('confirm_password'):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return attrs

    def create(self, validated_data):
        phone = validated_data['phone']
        user = User.objects.create_user(
            username=phone,
            phone=phone,
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            role=User.ROLE_PATIENT,
            is_verified=True,
        )
        PatientProfile.objects.create(user=user)
        return user


class DoctorRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=False, default='')
    registration_number = serializers.CharField(required=True)
    specialization = serializers.ChoiceField(choices=DoctorProfile.SPECIALIZATION_CHOICES)
    qualification = serializers.CharField(required=True)
    experience_years = serializers.IntegerField(default=0)
    consultation_fee = serializers.DecimalField(max_digits=8, decimal_places=2, default=0)

    class Meta:
        model = User
        fields = [
            'phone', 'first_name', 'last_name', 'email',
            'password', 'confirm_password',
            'registration_number', 'specialization', 'qualification',
            'experience_years', 'consultation_fee',
        ]

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('confirm_password'):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        if DoctorProfile.objects.filter(registration_number=attrs.get('registration_number')).exists():
            raise serializers.ValidationError({'registration_number': 'This registration number is already in use.'})
        return attrs

    def create(self, validated_data):
        doctor_fields = {
            'registration_number': validated_data.pop('registration_number'),
            'specialization': validated_data.pop('specialization'),
            'qualification': validated_data.pop('qualification'),
            'experience_years': validated_data.pop('experience_years', 0),
            'consultation_fee': validated_data.pop('consultation_fee', 0),
        }
        phone = validated_data['phone']
        user = User.objects.create_user(
            username=phone,
            phone=phone,
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            role=User.ROLE_DOCTOR,
        )
        DoctorProfile.objects.create(user=user, **doctor_fields)
        return user


class LoginSerializer(serializers.Serializer):
    phone = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        phone = attrs.get('phone')
        password = attrs.get('password')
        user = authenticate(username=phone, password=password)
        if not user:
            raise serializers.ValidationError('Invalid phone number or password.')
        if not user.is_active:
            raise serializers.ValidationError('Account is disabled. Contact support.')
        attrs['user'] = user
        return attrs


class PatientProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientProfile
        exclude = ['user']


class DoctorProfileSerializer(serializers.ModelSerializer):
    specialization_display = serializers.CharField(source='get_specialization_display', read_only=True)

    class Meta:
        model = DoctorProfile
        exclude = ['user']
        read_only_fields = ['is_verified_doctor']


class UserSerializer(serializers.ModelSerializer):
    patient_profile = PatientProfileSerializer(read_only=True)
    doctor_profile = DoctorProfileSerializer(read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'phone', 'first_name', 'last_name', 'full_name',
            'email', 'role', 'profile_photo', 'is_verified',
            'created_at', 'patient_profile', 'doctor_profile',
        ]

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.phone


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'profile_photo', 'fcm_token']


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'New passwords do not match.'})
        return attrs

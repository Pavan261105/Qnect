from rest_framework import serializers
from django.utils import timezone
from .models import Appointment
from apps.clinics.models import Clinic


class BookAppointmentSerializer(serializers.Serializer):
    clinic_id = serializers.UUIDField()
    appointment_date = serializers.DateField()
    reason = serializers.CharField(required=False, allow_blank=True)
    symptoms = serializers.CharField(required=False, allow_blank=True)

    def validate_appointment_date(self, value):
        if value < timezone.now().date():
            raise serializers.ValidationError("Cannot book an appointment in the past.")
        return value

    def validate(self, attrs):
        clinic_id = attrs.get('clinic_id')
        try:
            clinic = Clinic.objects.get(id=clinic_id, status='active')
        except Clinic.DoesNotExist:
            raise serializers.ValidationError({'clinic_id': 'Clinic not found or inactive.'})

        if not clinic.is_accepting_appointments:
            raise serializers.ValidationError({'clinic_id': 'This clinic is not accepting appointments right now.'})

        # Check subscription
        from apps.payments.models import Subscription
        if not Subscription.objects.filter(clinic=clinic, status='active').exists():
            raise serializers.ValidationError({'clinic_id': 'This clinic subscription has expired.'})

        # Check daily limit
        date = attrs.get('appointment_date')
        existing_count = Appointment.objects.filter(
            clinic=clinic, appointment_date=date
        ).exclude(status='cancelled').count()
        if existing_count >= clinic.max_daily_appointments:
            raise serializers.ValidationError({'appointment_date': 'This clinic is fully booked for this date.'})

        attrs['clinic'] = clinic
        return attrs


class AppointmentSerializer(serializers.ModelSerializer):
    clinic_name = serializers.CharField(source='clinic.name', read_only=True)
    clinic_address = serializers.CharField(source='clinic.address', read_only=True)
    clinic_phone = serializers.CharField(source='clinic.phone', read_only=True)
    clinic_city = serializers.CharField(source='clinic.city', read_only=True)
    clinic_lat = serializers.DecimalField(source='clinic.latitude', max_digits=9, decimal_places=6, read_only=True)
    clinic_lng = serializers.DecimalField(source='clinic.longitude', max_digits=9, decimal_places=6, read_only=True)
    clinic_google_maps = serializers.URLField(source='clinic.google_maps_link', read_only=True)
    position_in_queue = serializers.IntegerField(read_only=True)
    estimated_wait_minutes = serializers.IntegerField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Appointment
        fields = [
            'id', 'token_number', 'appointment_date', 'status', 'status_display',
            'clinic', 'clinic_name', 'clinic_address', 'clinic_phone', 'clinic_city',
            'clinic_lat', 'clinic_lng', 'clinic_google_maps',
            'patient_name', 'patient_phone', 'patient_age', 'patient_gender',
            'reason', 'symptoms', 'notes',
            'position_in_queue', 'estimated_wait_minutes',
            'booked_at', 'completed_at', 'estimated_call_time',
        ]
        read_only_fields = [
            'token_number', 'booked_at', 'completed_at',
            'patient_name', 'patient_phone',
        ]


class DoctorAppointmentSerializer(serializers.ModelSerializer):
    """Appointment view for doctor — includes patient details."""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    patient_display_name = serializers.SerializerMethodField()
    wait_minutes = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            'id', 'token_number', 'appointment_date', 'status', 'status_display',
            'patient', 'patient_display_name',
            'patient_name', 'patient_phone', 'patient_age', 'patient_gender',
            'reason', 'symptoms', 'notes',
            'booked_at', 'completed_at', 'estimated_call_time',
            'wait_minutes',
        ]

    def get_patient_display_name(self, obj):
        return obj.patient_name or obj.patient.get_full_name() or obj.patient.phone

    def get_wait_minutes(self, obj):
        return obj.estimated_wait_minutes


class CompleteAppointmentSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)

from rest_framework import serializers
from django.db.models import Avg
from .models import Clinic, ClinicDoctor, ClinicTiming, ClinicPhoto, ClinicReview
from apps.accounts.serializers import UserSerializer, DoctorProfileSerializer


class ClinicTimingSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = ClinicTiming
        exclude = ['clinic']


class ClinicPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClinicPhoto
        exclude = ['clinic']


class ClinicDoctorSerializer(serializers.ModelSerializer):
    doctor_name = serializers.SerializerMethodField()
    doctor_phone = serializers.SerializerMethodField()
    specialization = serializers.SerializerMethodField()

    class Meta:
        model = ClinicDoctor
        fields = ['id', 'doctor', 'doctor_name', 'doctor_phone', 'specialization', 'is_primary', 'is_active']

    def get_doctor_name(self, obj):
        return f"Dr. {obj.doctor.get_full_name()}"

    def get_doctor_phone(self, obj):
        return obj.doctor.phone

    def get_specialization(self, obj):
        try:
            return obj.doctor.doctor_profile.get_specialization_display()
        except Exception:
            return None


class ClinicReviewSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    patient_photo = serializers.SerializerMethodField()

    class Meta:
        model = ClinicReview
        fields = ['id', 'patient', 'patient_name', 'patient_photo', 'rating', 'comment', 'created_at']
        read_only_fields = ['patient', 'created_at']

    def get_patient_name(self, obj):
        return obj.patient.get_full_name() or obj.patient.phone

    def get_patient_photo(self, obj):
        if obj.patient.profile_photo:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.patient.profile_photo.url)
        return None


class ClinicListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    today_stats = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Clinic
        fields = [
            'id', 'name', 'slug', 'category', 'category_display',
            'logo', 'address', 'city', 'state', 'pincode',
            'phone', 'latitude', 'longitude',
            'status', 'is_accepting_appointments',
            'avg_consultation_minutes',
            'rating', 'review_count', 'today_stats', 'distance_km',
            'created_at',
        ]

    def get_rating(self, obj):
        avg = obj.reviews.aggregate(avg=Avg('rating'))['avg']
        return round(avg, 1) if avg else None

    def get_review_count(self, obj):
        return obj.reviews.count()

    def get_today_stats(self, obj):
        return obj.today_stats

    def get_distance_km(self, obj):
        request = self.context.get('request')
        if request:
            lat = request.query_params.get('lat')
            lng = request.query_params.get('lng')
            if lat and lng:
                try:
                    return obj.distance_from(float(lat), float(lng))
                except (ValueError, TypeError):
                    pass
        return None


class ClinicDetailSerializer(serializers.ModelSerializer):
    """Full detail serializer."""
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    today_stats = serializers.SerializerMethodField()
    timings = ClinicTimingSerializer(many=True, read_only=True)
    photos = ClinicPhotoSerializer(many=True, read_only=True)
    clinic_doctors = ClinicDoctorSerializer(many=True, read_only=True)
    reviews = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Clinic
        fields = '__all__'

    def get_rating(self, obj):
        avg = obj.reviews.aggregate(avg=Avg('rating'))['avg']
        return round(avg, 1) if avg else None

    def get_review_count(self, obj):
        return obj.reviews.count()

    def get_today_stats(self, obj):
        return obj.today_stats

    def get_reviews(self, obj):
        reviews = obj.reviews.all()[:5]
        return ClinicReviewSerializer(reviews, many=True, context=self.context).data

    def get_distance_km(self, obj):
        request = self.context.get('request')
        if request:
            lat = request.query_params.get('lat')
            lng = request.query_params.get('lng')
            if lat and lng:
                try:
                    return obj.distance_from(float(lat), float(lng))
                except (ValueError, TypeError):
                    pass
        return None

    def get_owner_name(self, obj):
        return f"Dr. {obj.owner.get_full_name()}"


class ClinicCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        exclude = ['owner', 'slug', 'created_at', 'updated_at', 'status']

    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)


class ClinicTimingBulkSerializer(serializers.Serializer):
    timings = ClinicTimingSerializer(many=True)

    def save(self, clinic):
        timings_data = self.validated_data['timings']
        for timing_data in timings_data:
            ClinicTiming.objects.update_or_create(
                clinic=clinic,
                day_of_week=timing_data['day_of_week'],
                defaults=timing_data,
            )

from rest_framework import status, generics, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q

from .models import Clinic, ClinicDoctor, ClinicTiming, ClinicPhoto, ClinicReview
from .serializers import (
    ClinicListSerializer, ClinicDetailSerializer, ClinicCreateUpdateSerializer,
    ClinicTimingSerializer, ClinicTimingBulkSerializer, ClinicPhotoSerializer,
    ClinicReviewSerializer, ClinicDoctorSerializer
)
from apps.payments.models import Subscription


class IsDoctor(IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == 'doctor'


class IsClinicOwner(IsAuthenticated):
    def has_object_permission(self, request, view, obj):
        if isinstance(obj, Clinic):
            return obj.owner == request.user
        return obj.clinic.owner == request.user


# ─── Patient-facing ───────────────────────────────────────────────────────────

class ClinicListView(generics.ListAPIView):
    """Browse clinics — used by patient app."""
    serializer_class = ClinicListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'city', 'state', 'is_accepting_appointments']
    search_fields = ['name', 'city', 'state', 'clinic_doctors__doctor__first_name',
                     'clinic_doctors__doctor__last_name']
    ordering_fields = ['name', 'created_at']

    @swagger_auto_schema(
        operation_summary="List Clinics (Patient)",
        operation_description="""
Browse all active clinics. Supports:
- `?category=general` — filter by category
- `?city=Ahmedabad` — filter by city
- `?search=cardiac` — search by name/doctor/city
- `?lat=23.02&lng=72.57` — sort by distance (returns distance_km per clinic)
- `?is_accepting_appointments=true` — only open clinics
        """,
        manual_parameters=[
            openapi.Parameter('lat', openapi.IN_QUERY, type=openapi.TYPE_NUMBER, description='Your latitude'),
            openapi.Parameter('lng', openapi.IN_QUERY, type=openapi.TYPE_NUMBER, description='Your longitude'),
            openapi.Parameter('category', openapi.IN_QUERY, type=openapi.TYPE_STRING),
            openapi.Parameter('city', openapi.IN_QUERY, type=openapi.TYPE_STRING),
            openapi.Parameter('search', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
        tags=['Clinics - Patient']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return Clinic.objects.filter(status=Clinic.STATUS_ACTIVE).prefetch_related(
            'reviews', 'clinic_doctors__doctor__doctor_profile', 'timings'
        )

    def filter_queryset(self, queryset):
        # 1. Apply standard filters (DjangoFilterBackend, SearchFilter, OrderingFilter)
        queryset = super().filter_queryset(queryset)

        # 2. Apply Custom Geo-Sorting if lat/lng are provided
        lat = self.request.query_params.get('lat')
        lng = self.request.query_params.get('lng')
        if lat and lng:
            try:
                lat, lng = float(lat), float(lng)
                # Convert to list for Haversine sorting (since we are on SQLite)
                queryset = list(queryset)
                queryset.sort(key=lambda c: c.distance_from(lat, lng) or 9999)
            except (ValueError, TypeError):
                pass
        return queryset

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['request'] = self.request
        return ctx


class ClinicDetailView(generics.RetrieveAPIView):
    """Get full clinic details including live queue stats."""
    serializer_class = ClinicDetailSerializer
    permission_classes = [AllowAny]
    lookup_field = 'id'

    @swagger_auto_schema(
        operation_summary="Clinic Detail (Patient)",
        operation_description="Full clinic details including today's queue stats, timings, doctors, and reviews.",
        tags=['Clinics - Patient']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return Clinic.objects.filter(status=Clinic.STATUS_ACTIVE).prefetch_related(
            'reviews', 'clinic_doctors__doctor__doctor_profile', 'timings', 'photos'
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['request'] = self.request
        return ctx


# ─── Doctor-facing ────────────────────────────────────────────────────────────

class DoctorClinicListView(generics.ListAPIView):
    """List my clinics — Doctor app."""
    serializer_class = ClinicDetailSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="My Clinics (Doctor)",
        operation_description="Get all clinics owned by or associated with the logged-in doctor.",
        tags=['Clinics - Doctor']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        user = self.request.user
        owned = Clinic.objects.filter(owner=user)
        associated = Clinic.objects.filter(clinic_doctors__doctor=user, clinic_doctors__is_active=True)
        return (owned | associated).distinct().prefetch_related(
            'timings', 'photos', 'clinic_doctors', 'reviews'
        )


class ClinicCreateView(generics.CreateAPIView):
    """Create a new clinic — Doctor only."""
    serializer_class = ClinicCreateUpdateSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Create Clinic (Doctor)",
        operation_description="""
Create a new clinic. Only doctors can create clinics.
On creation, a 2-month freemium subscription is automatically activated.
        """,
        tags=['Clinics - Doctor']
    )
    def post(self, request, *args, **kwargs):
        if request.user.role != 'doctor':
            return Response({'error': 'Only doctors can create clinics.'}, status=status.HTTP_403_FORBIDDEN)
        return super().post(request, *args, **kwargs)

    def perform_create(self, serializer):
        clinic = serializer.save(owner=self.request.user)
        # Auto-add owner as primary doctor
        ClinicDoctor.objects.get_or_create(
            clinic=clinic, doctor=self.request.user,
            defaults={'is_primary': True, 'is_active': True}
        )
        # Create freemium subscription
        from apps.payments.models import Subscription
        from django.utils import timezone
        import datetime
        Subscription.objects.create(
            clinic=clinic,
            plan=Subscription.PLAN_FREEMIUM,
            status=Subscription.STATUS_ACTIVE,
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + datetime.timedelta(days=60),
            is_freemium=True,
        )


class ClinicUpdateView(generics.UpdateAPIView):
    """Update clinic details."""
    serializer_class = ClinicCreateUpdateSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'

    @swagger_auto_schema(
        operation_summary="Update Clinic (Doctor)",
        tags=['Clinics - Doctor']
    )
    def patch(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    def get_queryset(self):
        return Clinic.objects.filter(owner=self.request.user)


class ClinicToggleStatusView(APIView):
    """Toggle is_accepting_appointments for the day."""
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Toggle Accepting Appointments",
        operation_description="Doctor can open/close their clinic for the day.",
        responses={200: openapi.Schema(type=openapi.TYPE_OBJECT, properties={
            'is_accepting_appointments': openapi.Schema(type=openapi.TYPE_BOOLEAN)
        })},
        tags=['Clinics - Doctor']
    )
    def post(self, request, id):
        clinic = get_object_or_404(Clinic, id=id, owner=request.user)
        clinic.is_accepting_appointments = not clinic.is_accepting_appointments
        clinic.save(update_fields=['is_accepting_appointments'])
        return Response({
            'message': 'Status updated.',
            'is_accepting_appointments': clinic.is_accepting_appointments
        })


class ClinicTimingView(APIView):
    """Manage clinic working hours."""
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Get Clinic Timings",
        responses={200: ClinicTimingSerializer(many=True)},
        tags=['Clinics - Doctor']
    )
    def get(self, request, id):
        clinic = get_object_or_404(Clinic, id=id)
        timings = ClinicTiming.objects.filter(clinic=clinic)
        return Response(ClinicTimingSerializer(timings, many=True).data)

    @swagger_auto_schema(
        operation_summary="Set Clinic Timings (Bulk)",
        operation_description="Set or update all clinic timings at once.",
        request_body=ClinicTimingBulkSerializer,
        tags=['Clinics - Doctor']
    )
    def post(self, request, id):
        clinic = get_object_or_404(Clinic, id=id, owner=request.user)
        serializer = ClinicTimingBulkSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(clinic=clinic)
            timings = ClinicTiming.objects.filter(clinic=clinic)
            return Response(ClinicTimingSerializer(timings, many=True).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ClinicPhotoUploadView(APIView):
    """Upload clinic photos."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @swagger_auto_schema(
        operation_summary="Upload Clinic Photo",
        manual_parameters=[
            openapi.Parameter('image', openapi.IN_FORM, type=openapi.TYPE_FILE, required=True),
            openapi.Parameter('caption', openapi.IN_FORM, type=openapi.TYPE_STRING),
        ],
        tags=['Clinics - Doctor']
    )
    def post(self, request, id):
        clinic = get_object_or_404(Clinic, id=id, owner=request.user)
        serializer = ClinicPhotoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(clinic=clinic)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ClinicReviewView(APIView):
    """Patients can post reviews."""
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Add/Update Review",
        operation_description="Patient can rate and review a clinic. One review per patient per clinic.",
        request_body=ClinicReviewSerializer,
        tags=['Clinics - Patient']
    )
    def post(self, request, id):
        if request.user.role != 'patient':
            return Response({'error': 'Only patients can review clinics.'}, status=status.HTTP_403_FORBIDDEN)
        clinic = get_object_or_404(Clinic, id=id)
        review, created = ClinicReview.objects.update_or_create(
            clinic=clinic, patient=request.user,
            defaults={
                'rating': request.data.get('rating'),
                'comment': request.data.get('comment', ''),
            }
        )
        serializer = ClinicReviewSerializer(review, context={'request': request})
        return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ClinicLiveQueueView(APIView):
    """Real-time queue status for a clinic."""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_summary="Live Queue Status",
        operation_description="Get current live queue for a clinic. Poll this every 10-15 seconds for real-time updates.",
        responses={200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'clinic_id': openapi.Schema(type=openapi.TYPE_STRING),
                'clinic_name': openapi.Schema(type=openapi.TYPE_STRING),
                'is_accepting_appointments': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                'total_today': openapi.Schema(type=openapi.TYPE_INTEGER),
                'completed': openapi.Schema(type=openapi.TYPE_INTEGER),
                'pending': openapi.Schema(type=openapi.TYPE_INTEGER),
                'current_token': openapi.Schema(type=openapi.TYPE_INTEGER),
                'estimated_wait_minutes': openapi.Schema(type=openapi.TYPE_INTEGER),
                'queue': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
            }
        )},
        tags=['Clinics - Patient']
    )
    def get(self, request, id):
        from apps.appointments.models import Appointment
        clinic = get_object_or_404(Clinic, id=id)
        today = timezone.now().date()

        pending_appointments = Appointment.objects.filter(
            clinic=clinic,
            appointment_date=today,
            status__in=['confirmed', 'waiting']
        ).order_by('token_number')

        completed_count = Appointment.objects.filter(
            clinic=clinic, appointment_date=today, status='completed'
        ).count()

        current_token = completed_count  # Last completed token number
        pending_count = pending_appointments.count()
        avg_mins = clinic.avg_consultation_minutes

        queue_data = []
        for apt in pending_appointments:
            queue_data.append({
                'token_number': apt.token_number,
                'patient_name': apt.patient_name_display,
                'status': apt.status,
                'estimated_time': apt.estimated_call_time,
            })

        return Response({
            'clinic_id': str(clinic.id),
            'clinic_name': clinic.name,
            'is_accepting_appointments': clinic.is_accepting_appointments,
            'total_today': pending_count + completed_count,
            'completed': completed_count,
            'pending': pending_count,
            'current_token': current_token,
            'estimated_wait_minutes': pending_count * avg_mins,
            'avg_consultation_minutes': avg_mins,
            'queue': queue_data,
        })

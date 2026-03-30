from rest_framework import status, generics
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Appointment
from .serializers import (
    BookAppointmentSerializer, AppointmentSerializer,
    DoctorAppointmentSerializer, CompleteAppointmentSerializer
)
from apps.clinics.models import Clinic


# ─── Patient Views ────────────────────────────────────────────────────────────

class BookAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Book Appointment (Patient)",
        operation_description="""
Book an appointment at a clinic. Returns your token number.

**Flow:**
1. Patient selects clinic
2. Selects date (today for walk-in)
3. Fills reason/symptoms
4. Gets a token number
5. Track position in queue via `GET /api/v1/appointments/my/{id}/`
        """,
        request_body=BookAppointmentSerializer,
        responses={
            201: AppointmentSerializer,
            400: 'Validation error',
        },
        tags=['Appointments - Patient']
    )
    def post(self, request):
        if request.user.role != 'patient':
            return Response({'error': 'Only patients can book appointments.'}, status=status.HTTP_403_FORBIDDEN)

        serializer = BookAppointmentSerializer(data=request.data)
        if serializer.is_valid():
            clinic = serializer.validated_data['clinic']

            # Check if patient already has active appointment at this clinic today
            existing = Appointment.objects.filter(
                patient=request.user,
                clinic=clinic,
                appointment_date=serializer.validated_data['appointment_date'],
                status__in=['confirmed', 'waiting']
            ).first()
            if existing:
                return Response({
                    'error': 'You already have an active appointment at this clinic.',
                    'appointment': AppointmentSerializer(existing).data
                }, status=status.HTTP_400_BAD_REQUEST)

            appointment = Appointment.objects.create(
                clinic=clinic,
                patient=request.user,
                appointment_date=serializer.validated_data['appointment_date'],
                reason=serializer.validated_data.get('reason', ''),
                symptoms=serializer.validated_data.get('symptoms', ''),
            )

            # Send notification
            try:
                from apps.notifications.utils import send_appointment_booked_notification
                send_appointment_booked_notification(appointment)
            except Exception:
                pass

            return Response(
                AppointmentSerializer(appointment).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PatientAppointmentListView(generics.ListAPIView):
    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="My Appointments (Patient)",
        operation_description="Get all appointments for the logged-in patient. Use `?status=confirmed` to filter.",
        manual_parameters=[
            openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              enum=['confirmed', 'waiting', 'completed', 'cancelled', 'no_show']),
            openapi.Parameter('upcoming', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN,
                              description='Only upcoming/active appointments'),
        ],
        tags=['Appointments - Patient']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = Appointment.objects.filter(patient=self.request.user).select_related('clinic')
        status_filter = self.request.query_params.get('status')
        upcoming = self.request.query_params.get('upcoming')
        if status_filter:
            qs = qs.filter(status=status_filter)
        if upcoming == 'true':
            today = timezone.now().date()
            qs = qs.filter(
                appointment_date__gte=today,
                status__in=['confirmed', 'waiting']
            )
        return qs.order_by('-appointment_date', '-booked_at')


class PatientAppointmentDetailView(generics.RetrieveAPIView):
    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'

    @swagger_auto_schema(
        operation_summary="My Appointment Detail + Live Queue Position",
        operation_description="""
Get appointment details including real-time queue position.

**Refresh this endpoint every 10-15 seconds to track your position in queue.**

Key fields:
- `position_in_queue` — how many people are ahead of you
- `estimated_wait_minutes` — approx. time until your turn
        """,
        tags=['Appointments - Patient']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return Appointment.objects.filter(patient=self.request.user).select_related('clinic')


class CancelAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Cancel Appointment (Patient)",
        tags=['Appointments - Patient']
    )
    def post(self, request, id):
        appointment = get_object_or_404(
            Appointment, id=id, patient=request.user
        )
        if appointment.status in ['completed', 'cancelled']:
            return Response(
                {'error': f'Cannot cancel appointment with status: {appointment.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        appointment.status = Appointment.STATUS_CANCELLED
        appointment.save(update_fields=['status'])
        return Response({'message': 'Appointment cancelled successfully.'})


# ─── Doctor Views ─────────────────────────────────────────────────────────────

class DoctorTodayQueueView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Today's Queue (Doctor)",
        operation_description="""
Get all of today's pending appointments for a clinic. This is the main screen of the Doctor App.

**Usage:** Show this on the doctor's main screen. Refresh every 30 seconds or use WebSocket for real-time.

Returns only `confirmed` and `waiting` appointments ordered by token number.
        """,
        manual_parameters=[
            openapi.Parameter('clinic_id', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              required=True, description='UUID of the clinic'),
        ],
        responses={200: DoctorAppointmentSerializer(many=True)},
        tags=['Appointments - Doctor']
    )
    def get(self, request):
        if request.user.role != 'doctor':
            return Response({'error': 'Doctor access only.'}, status=status.HTTP_403_FORBIDDEN)

        clinic_id = request.query_params.get('clinic_id')
        if not clinic_id:
            return Response({'error': 'clinic_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        clinic = get_object_or_404(
            Clinic, id=clinic_id,
        )
        # Verify doctor belongs to this clinic
        if clinic.owner != request.user and not clinic.clinic_doctors.filter(
            doctor=request.user, is_active=True
        ).exists():
            return Response({'error': 'You do not have access to this clinic.'}, status=status.HTTP_403_FORBIDDEN)

        today = timezone.now().date()
        appointments = Appointment.objects.filter(
            clinic=clinic,
            appointment_date=today,
            status__in=['confirmed', 'waiting']
        ).select_related('patient').order_by('token_number')

        completed_count = Appointment.objects.filter(
            clinic=clinic, appointment_date=today, status='completed'
        ).count()

        return Response({
            'clinic_id': str(clinic.id),
            'clinic_name': clinic.name,
            'date': str(today),
            'completed_today': completed_count,
            'pending_count': appointments.count(),
            'appointments': DoctorAppointmentSerializer(appointments, many=True).data,
        })


class CompleteAppointmentView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Complete Appointment — Swipe Right→Left (Doctor)",
        operation_description="""
Mark an appointment as completed. This is triggered by the **swipe right-to-left** gesture in the doctor app.

Automatically:
- Sets status = `completed`
- Records `completed_at` timestamp
- Broadcasts queue update via WebSocket
- Sends push notification to patient that their turn was called
        """,
        request_body=CompleteAppointmentSerializer,
        responses={
            200: DoctorAppointmentSerializer,
            403: 'Not authorized',
            404: 'Appointment not found',
        },
        tags=['Appointments - Doctor']
    )
    def post(self, request, id):
        if request.user.role != 'doctor':
            return Response({'error': 'Doctor access only.'}, status=status.HTTP_403_FORBIDDEN)

        appointment = get_object_or_404(Appointment, id=id)
        clinic = appointment.clinic

        if clinic.owner != request.user and not clinic.clinic_doctors.filter(
            doctor=request.user, is_active=True
        ).exists():
            return Response({'error': 'Not authorized for this clinic.'}, status=status.HTTP_403_FORBIDDEN)

        if appointment.status == Appointment.STATUS_COMPLETED:
            return Response({'error': 'Already completed.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = CompleteAppointmentSerializer(data=request.data)
        if serializer.is_valid():
            notes = serializer.validated_data.get('notes', '')
            if notes:
                appointment.notes = notes
            appointment.mark_completed()

            # Notify next patient
            try:
                from apps.notifications.utils import send_your_turn_soon_notification
                next_apt = Appointment.objects.filter(
                    clinic=clinic,
                    appointment_date=appointment.appointment_date,
                    status__in=['confirmed', 'waiting'],
                    token_number__gt=appointment.token_number
                ).order_by('token_number').first()
                if next_apt:
                    send_your_turn_soon_notification(next_apt, appointments_ahead=0)
            except Exception:
                pass

            return Response(DoctorAppointmentSerializer(appointment).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DoctorAppointmentHistoryView(generics.ListAPIView):
    serializer_class = DoctorAppointmentSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Appointment History (Doctor)",
        operation_description="View past completed appointments. Filter by clinic and date range.",
        manual_parameters=[
            openapi.Parameter('clinic_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('date', openapi.IN_QUERY, type=openapi.TYPE_STRING, description='YYYY-MM-DD'),
            openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
        tags=['Appointments - Doctor']
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if self.request.user.role != 'doctor':
            return Appointment.objects.none()

        clinic_id = self.request.query_params.get('clinic_id')
        date = self.request.query_params.get('date')
        status_filter = self.request.query_params.get('status')

        qs = Appointment.objects.filter(
            clinic__owner=self.request.user
        ).select_related('patient', 'clinic')

        if clinic_id:
            qs = qs.filter(clinic__id=clinic_id)
        if date:
            qs = qs.filter(appointment_date=date)
        if status_filter:
            qs = qs.filter(status=status_filter)
        else:
            qs = qs.filter(status='completed')

        return qs.order_by('-appointment_date', '-completed_at')


class MarkNoShowView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Mark No Show (Doctor)",
        operation_description="Mark a patient as no-show if they didn't arrive.",
        tags=['Appointments - Doctor']
    )
    def post(self, request, id):
        if request.user.role != 'doctor':
            return Response({'error': 'Doctor access only.'}, status=status.HTTP_403_FORBIDDEN)

        appointment = get_object_or_404(Appointment, id=id)
        if appointment.clinic.owner != request.user:
            return Response({'error': 'Not authorized.'}, status=status.HTTP_403_FORBIDDEN)

        appointment.status = Appointment.STATUS_NO_SHOW
        appointment.save(update_fields=['status'])
        return Response({'message': 'Marked as no-show.'})


class DoctorClinicStatsView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Clinic Stats (Doctor)",
        operation_description="Get appointment stats for a clinic — today and overall.",
        manual_parameters=[
            openapi.Parameter('clinic_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
        ],
        tags=['Appointments - Doctor']
    )
    def get(self, request):
        if request.user.role != 'doctor':
            return Response({'error': 'Doctor access only.'}, status=status.HTTP_403_FORBIDDEN)

        clinic_id = request.query_params.get('clinic_id')
        clinic = get_object_or_404(Clinic, id=clinic_id, owner=request.user)
        today = timezone.now().date()

        all_apts = Appointment.objects.filter(clinic=clinic)
        today_apts = all_apts.filter(appointment_date=today)

        return Response({
            'clinic': clinic.name,
            'today': {
                'total': today_apts.count(),
                'completed': today_apts.filter(status='completed').count(),
                'pending': today_apts.filter(status__in=['confirmed', 'waiting']).count(),
                'cancelled': today_apts.filter(status='cancelled').count(),
                'no_show': today_apts.filter(status='no_show').count(),
            },
            'all_time': {
                'total': all_apts.count(),
                'completed': all_apts.filter(status='completed').count(),
            },
        })

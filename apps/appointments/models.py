from django.db import models
from django.utils import timezone
import uuid
import datetime


class Appointment(models.Model):
    STATUS_CONFIRMED = 'confirmed'
    STATUS_WAITING = 'waiting'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_NO_SHOW = 'no_show'

    STATUS_CHOICES = [
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_WAITING, 'Waiting'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
        (STATUS_NO_SHOW, 'No Show'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clinic = models.ForeignKey(
        'clinics.Clinic', on_delete=models.CASCADE, related_name='appointments'
    )
    patient = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE,
        related_name='appointments',
        limit_choices_to={'role': 'patient'}
    )

    # Token
    token_number = models.PositiveIntegerField()
    appointment_date = models.DateField(default=timezone.now)

    # Patient info snapshot (in case profile changes)
    patient_name = models.CharField(max_length=200)
    patient_phone = models.CharField(max_length=15)
    patient_age = models.PositiveIntegerField(null=True, blank=True)
    patient_gender = models.CharField(max_length=10, blank=True, null=True)

    # Appointment details
    reason = models.TextField(blank=True, null=True, help_text="Reason for visit")
    symptoms = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True, help_text="Doctor's notes after consultation")

    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)

    # Timestamps
    booked_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    estimated_call_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Appointment'
        verbose_name_plural = 'Appointments'
        ordering = ['appointment_date', 'token_number']
        unique_together = ('clinic', 'appointment_date', 'token_number')

    def __str__(self):
        return f"Token #{self.token_number} — {self.patient_name} @ {self.clinic.name} ({self.appointment_date})"

    @property
    def patient_name_display(self):
        return self.patient_name or self.patient.get_full_name() or self.patient.phone

    @property
    def position_in_queue(self):
        """How many pending appointments are ahead of this one."""
        return Appointment.objects.filter(
            clinic=self.clinic,
            appointment_date=self.appointment_date,
            status__in=[self.STATUS_CONFIRMED, self.STATUS_WAITING],
            token_number__lt=self.token_number,
        ).count()

    @property
    def estimated_wait_minutes(self):
        pos = self.position_in_queue
        return pos * self.clinic.avg_consultation_minutes

    def save(self, *args, **kwargs):
        # Auto-assign token number
        if not self.token_number:
            last = Appointment.objects.filter(
                clinic=self.clinic,
                appointment_date=self.appointment_date,
            ).order_by('-token_number').first()
            self.token_number = (last.token_number + 1) if last else 1

        # Estimate call time
        if not self.estimated_call_time:
            pending_ahead = Appointment.objects.filter(
                clinic=self.clinic,
                appointment_date=self.appointment_date,
                status__in=[self.STATUS_CONFIRMED, self.STATUS_WAITING],
                token_number__lt=self.token_number,
            ).count()
            now = timezone.now()
            self.estimated_call_time = now + datetime.timedelta(
                minutes=pending_ahead * self.clinic.avg_consultation_minutes
            )

        # Snapshot patient info
        if not self.patient_name:
            self.patient_name = self.patient.get_full_name() or self.patient.phone
        if not self.patient_phone:
            self.patient_phone = self.patient.phone
        if not self.patient_age:
            try:
                self.patient_age = self.patient.patient_profile.age
            except Exception:
                pass
        if not self.patient_gender:
            try:
                self.patient_gender = self.patient.patient_profile.gender
            except Exception:
                pass

        super().save(*args, **kwargs)

    def mark_completed(self):
        self.status = self.STATUS_COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
        # Broadcast queue update
        self._broadcast_queue_update()

    def _broadcast_queue_update(self):
        """Broadcast updated queue to WebSocket clients."""
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            channel_layer = get_channel_layer()
            group_name = f"clinic_{self.clinic.id}"
            async_to_sync(channel_layer.group_send)(
                group_name,
                {
                    'type': 'queue_update',
                    'clinic_id': str(self.clinic.id),
                    'completed_token': self.token_number,
                }
            )
        except Exception:
            pass  # WebSocket broadcast is optional; don't crash

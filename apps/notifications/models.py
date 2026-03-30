from django.db import models
import uuid


class Notification(models.Model):
    TYPE_APPOINTMENT_BOOKED = 'appointment_booked'
    TYPE_TURN_SOON = 'turn_soon'
    TYPE_TURN_NOW = 'turn_now'
    TYPE_APPOINTMENT_COMPLETED = 'appointment_completed'
    TYPE_APPOINTMENT_CANCELLED = 'appointment_cancelled'
    TYPE_SUBSCRIPTION_EXPIRING = 'subscription_expiring'
    TYPE_SUBSCRIPTION_EXPIRED = 'subscription_expired'
    TYPE_GENERAL = 'general'

    TYPE_CHOICES = [
        (TYPE_APPOINTMENT_BOOKED, 'Appointment Booked'),
        (TYPE_TURN_SOON, 'Your Turn Soon'),
        (TYPE_TURN_NOW, 'Your Turn Now'),
        (TYPE_APPOINTMENT_COMPLETED, 'Appointment Completed'),
        (TYPE_APPOINTMENT_CANCELLED, 'Appointment Cancelled'),
        (TYPE_SUBSCRIPTION_EXPIRING, 'Subscription Expiring'),
        (TYPE_SUBSCRIPTION_EXPIRED, 'Subscription Expired'),
        (TYPE_GENERAL, 'General'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    body = models.TextField()
    notification_type = models.CharField(max_length=40, choices=TYPE_CHOICES, default=TYPE_GENERAL)
    is_read = models.BooleanField(default=False)
    data = models.JSONField(null=True, blank=True, help_text="Extra data for deep linking")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.phone} — {self.title}"

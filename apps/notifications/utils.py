import logging
from django.conf import settings
from .models import Notification

logger = logging.getLogger(__name__)


def create_notification(user, title, body, notification_type=Notification.TYPE_GENERAL, data=None):
    """Create an in-app notification record."""
    return Notification.objects.create(
        user=user,
        title=title,
        body=body,
        notification_type=notification_type,
        data=data or {},
    )


def send_push_notification(user, title, body, data=None):
    """Send Firebase push notification."""
    if not user.fcm_token:
        return

    if not settings.FIREBASE_SERVER_KEY:
        logger.info(f"[DEV] Push → {user.phone}: {title} — {body}")
        return

    try:
        import urllib.request
        import json

        payload = {
            'to': user.fcm_token,
            'notification': {'title': title, 'body': body},
            'data': data or {},
        }
        req = urllib.request.Request(
            'https://fcm.googleapis.com/fcm/send',
            data=json.dumps(payload).encode(),
            headers={
                'Authorization': f'key={settings.FIREBASE_SERVER_KEY}',
                'Content-Type': 'application/json',
            }
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception as e:
        logger.error(f"Push notification failed: {e}")


def send_appointment_booked_notification(appointment):
    """Notify patient when appointment is booked."""
    user = appointment.patient
    title = "Appointment Confirmed! ✅"
    body = (
        f"Token #{appointment.token_number} at {appointment.clinic.name}. "
        f"Approx. wait: {appointment.estimated_wait_minutes} min."
    )
    create_notification(user, title, body, Notification.TYPE_APPOINTMENT_BOOKED, {
        'appointment_id': str(appointment.id),
        'token_number': appointment.token_number,
        'clinic_id': str(appointment.clinic.id),
    })
    send_push_notification(user, title, body)


def send_your_turn_soon_notification(appointment, appointments_ahead=2):
    """Notify patient that their turn is coming up soon."""
    user = appointment.patient
    if appointments_ahead == 0:
        title = "Your Turn Now! 🔔"
        body = f"Token #{appointment.token_number} — Please proceed to {appointment.clinic.name}."
        notif_type = Notification.TYPE_TURN_NOW
    else:
        title = f"Almost Your Turn — {appointments_ahead} ahead 🕐"
        body = f"Token #{appointment.token_number} at {appointment.clinic.name}. Start heading there!"
        notif_type = Notification.TYPE_TURN_SOON

    create_notification(user, title, body, notif_type, {
        'appointment_id': str(appointment.id),
        'token_number': appointment.token_number,
        'clinic_id': str(appointment.clinic.id),
        'appointments_ahead': appointments_ahead,
    })
    send_push_notification(user, title, body)

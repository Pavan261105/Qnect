import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone


class QueueConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time queue updates.

    Connect: ws://host/ws/queue/<clinic_id>/

    Messages sent to client:
    - queue_update: when an appointment is completed
    - queue_stats: full queue stats on connect
    """

    async def connect(self):
        self.clinic_id = self.scope['url_route']['kwargs']['clinic_id']
        self.group_name = f"clinic_{self.clinic_id}"

        # Join clinic group
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # Send current queue stats immediately on connect
        stats = await self.get_queue_stats()
        await self.send(text_data=json.dumps({
            'type': 'queue_stats',
            'data': stats,
        }))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Handle ping from client."""
        try:
            data = json.loads(text_data)
            if data.get('type') == 'ping':
                await self.send(text_data=json.dumps({'type': 'pong'}))
            elif data.get('type') == 'get_stats':
                stats = await self.get_queue_stats()
                await self.send(text_data=json.dumps({
                    'type': 'queue_stats',
                    'data': stats,
                }))
        except json.JSONDecodeError:
            pass

    async def queue_update(self, event):
        """Called when a doctor completes an appointment."""
        stats = await self.get_queue_stats()
        await self.send(text_data=json.dumps({
            'type': 'queue_update',
            'completed_token': event.get('completed_token'),
            'data': stats,
        }))

    @database_sync_to_async
    def get_queue_stats(self):
        from apps.appointments.models import Appointment
        from apps.clinics.models import Clinic
        try:
            clinic = Clinic.objects.get(id=self.clinic_id)
            today = timezone.now().date()
            pending = Appointment.objects.filter(
                clinic=clinic,
                appointment_date=today,
                status__in=['confirmed', 'waiting']
            ).order_by('token_number')
            completed_count = Appointment.objects.filter(
                clinic=clinic, appointment_date=today, status='completed'
            ).count()
            return {
                'clinic_id': str(clinic.id),
                'clinic_name': clinic.name,
                'is_accepting': clinic.is_accepting_appointments,
                'completed': completed_count,
                'pending': pending.count(),
                'current_token': completed_count,
                'queue': [
                    {
                        'token_number': a.token_number,
                        'patient_name': a.patient_name_display,
                        'status': a.status,
                    }
                    for a in pending
                ],
            }
        except Exception as e:
            return {'error': str(e)}

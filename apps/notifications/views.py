from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import Notification


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="My Notifications",
        operation_description="Get all notifications for the authenticated user. Unread count included.",
        tags=['Notifications']
    )
    def get(self, request):
        notifications = Notification.objects.filter(user=request.user)
        unread_count = notifications.filter(is_read=False).count()
        data = [
            {
                'id': str(n.id),
                'title': n.title,
                'body': n.body,
                'type': n.notification_type,
                'is_read': n.is_read,
                'data': n.data,
                'created_at': n.created_at,
            }
            for n in notifications[:50]
        ]
        return Response({'unread_count': unread_count, 'notifications': data})


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Mark Notification Read",
        tags=['Notifications']
    )
    def post(self, request, id):
        Notification.objects.filter(id=id, user=request.user).update(is_read=True)
        return Response({'message': 'Marked as read.'})


class MarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Mark All Notifications Read",
        tags=['Notifications']
    )
    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({'message': 'All notifications marked as read.'})

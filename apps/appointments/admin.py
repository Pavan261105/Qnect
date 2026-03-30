from django.contrib import admin
from django.utils.html import format_html
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = [
        'token_number', 'patient_name', 'patient_phone',
        'clinic', 'appointment_date', 'status_badge', 'booked_at'
    ]
    list_filter = ['status', 'appointment_date', 'clinic__city', 'clinic']
    search_fields = [
        'patient_name', 'patient_phone',
        'patient__phone', 'patient__first_name',
        'clinic__name'
    ]
    readonly_fields = ['id', 'booked_at', 'token_number', 'estimated_call_time']
    date_hierarchy = 'appointment_date'
    ordering = ['-appointment_date', 'token_number']

    fieldsets = (
        ('Appointment', {'fields': ('id', 'clinic', 'patient', 'token_number', 'appointment_date', 'status')}),
        ('Patient Info', {'fields': ('patient_name', 'patient_phone', 'patient_age', 'patient_gender')}),
        ('Details', {'fields': ('reason', 'symptoms', 'notes')}),
        ('Timestamps', {'fields': ('booked_at', 'completed_at', 'estimated_call_time')}),
    )

    def status_badge(self, obj):
        colors = {
            'confirmed': '#17a2b8',
            'waiting': '#ffc107',
            'completed': '#28a745',
            'cancelled': '#dc3545',
            'no_show': '#6c757d',
        }
        color = colors.get(obj.status, '#999')
        return format_html(
            '<span style="background:{};color:white;padding:3px 8px;border-radius:4px">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'

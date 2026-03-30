from django.contrib import admin
from django.utils.html import format_html
from .models import Clinic, ClinicDoctor, ClinicTiming, ClinicPhoto, ClinicReview


class ClinicDoctorInline(admin.TabularInline):
    model = ClinicDoctor
    extra = 0
    raw_id_fields = ['doctor']


class ClinicTimingInline(admin.TabularInline):
    model = ClinicTiming
    extra = 0


class ClinicPhotoInline(admin.TabularInline):
    model = ClinicPhoto
    extra = 0
    readonly_fields = ['uploaded_at']


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'owner_name', 'category', 'city', 'status',
        'is_accepting_appointments', 'subscription_status', 'created_at'
    ]
    list_filter = ['status', 'category', 'city', 'state', 'is_accepting_appointments']
    search_fields = ['name', 'owner__first_name', 'owner__last_name', 'owner__phone', 'city']
    list_editable = ['status', 'is_accepting_appointments']
    readonly_fields = ['slug', 'created_at', 'updated_at']
    raw_id_fields = ['owner']
    inlines = [ClinicDoctorInline, ClinicTimingInline, ClinicPhotoInline]
    actions = ['activate_clinics', 'suspend_clinics']

    fieldsets = (
        ('Basic Info', {'fields': ('name', 'slug', 'owner', 'category', 'description', 'logo')}),
        ('Location', {'fields': ('address', 'city', 'state', 'pincode', 'landmark', 'latitude', 'longitude', 'google_maps_link')}),
        ('Contact', {'fields': ('phone', 'alternate_phone', 'email', 'website')}),
        ('Settings', {'fields': ('status', 'is_accepting_appointments', 'avg_consultation_minutes', 'max_daily_appointments')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )

    def owner_name(self, obj):
        return f"Dr. {obj.owner.get_full_name()}"
    owner_name.short_description = 'Owner'

    def subscription_status(self, obj):
        from apps.payments.models import Subscription
        sub = Subscription.objects.filter(clinic=obj).order_by('-created_at').first()
        if not sub:
            return format_html('<span style="color:red">No subscription</span>')
        if sub.is_active_now:
            color = 'green' if not sub.is_freemium else 'orange'
            label = 'Freemium' if sub.is_freemium else 'Active'
            return format_html(f'<span style="color:{color}">{label}</span>')
        return format_html('<span style="color:red">Expired</span>')
    subscription_status.short_description = 'Subscription'

    def activate_clinics(self, request, queryset):
        queryset.update(status=Clinic.STATUS_ACTIVE)
        self.message_user(request, f"{queryset.count()} clinics activated.")
    activate_clinics.short_description = "Activate selected clinics"

    def suspend_clinics(self, request, queryset):
        queryset.update(status=Clinic.STATUS_SUSPENDED)
    suspend_clinics.short_description = "Suspend selected clinics"


@admin.register(ClinicReview)
class ClinicReviewAdmin(admin.ModelAdmin):
    list_display = ['clinic', 'patient', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['clinic__name', 'patient__phone']
    readonly_fields = ['created_at']

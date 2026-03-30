from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, DoctorProfile, PatientProfile


class DoctorProfileInline(admin.StackedInline):
    model = DoctorProfile
    extra = 0
    can_delete = False


class PatientProfileInline(admin.StackedInline):
    model = PatientProfile
    extra = 0
    can_delete = False


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['phone', 'get_full_name', 'role', 'is_verified', 'is_active', 'created_at']
    list_filter = ['role', 'is_verified', 'is_active', 'created_at']
    search_fields = ['phone', 'first_name', 'last_name', 'email']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']

    fieldsets = (
        (None, {'fields': ('phone', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'last_name', 'email', 'profile_photo')}),
        ('Role & Status', {'fields': ('role', 'is_verified', 'is_active', 'is_staff', 'is_superuser')}),
        ('Notifications', {'fields': ('fcm_token',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at', 'last_login')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('phone', 'first_name', 'last_name', 'email', 'role', 'password1', 'password2'),
        }),
    )

    def get_inlines(self, request, obj=None):
        if obj:
            if obj.role == 'doctor':
                return [DoctorProfileInline]
            elif obj.role == 'patient':
                return [PatientProfileInline]
        return []


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ['get_doctor_name', 'specialization', 'qualification', 'experience_years', 'is_verified_doctor']
    list_filter = ['specialization', 'is_verified_doctor']
    search_fields = ['user__first_name', 'user__last_name', 'user__phone', 'registration_number']
    list_editable = ['is_verified_doctor']
    actions = ['verify_doctors', 'unverify_doctors']

    def get_doctor_name(self, obj):
        return f"Dr. {obj.user.get_full_name()}"
    get_doctor_name.short_description = 'Doctor'

    def verify_doctors(self, request, queryset):
        queryset.update(is_verified_doctor=True)
        self.message_user(request, f"{queryset.count()} doctors verified.")
    verify_doctors.short_description = "Verify selected doctors"

    def unverify_doctors(self, request, queryset):
        queryset.update(is_verified_doctor=False)
    unverify_doctors.short_description = "Unverify selected doctors"


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'gender', 'blood_group', 'city', 'created_at']
    list_filter = ['gender', 'blood_group', 'city']
    search_fields = ['user__phone', 'user__first_name', 'user__last_name', 'city']

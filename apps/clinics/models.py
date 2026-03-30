from django.db import models
from django.utils import timezone
import uuid
import math


class Clinic(models.Model):
    CATEGORY_CHOICES = [
        ('general', 'General Practice'),
        ('multispecialty', 'Multispecialty Hospital'),
        ('dental', 'Dental Clinic'),
        ('eye', 'Eye Clinic / Ophthalmology'),
        ('skin', 'Skin & Dermatology'),
        ('children', 'Children / Pediatrics'),
        ('women', 'Women Health / Gynecology'),
        ('ortho', 'Orthopedic'),
        ('heart', 'Cardiac / Heart'),
        ('neuro', 'Neurology'),
        ('ent', 'ENT'),
        ('physio', 'Physiotherapy'),
        ('diagnostic', 'Diagnostic / Lab Center'),
        ('ayurveda', 'Ayurveda / Homeopathy'),
        ('mental', 'Mental Health / Psychiatry'),
        ('other', 'Other'),
    ]

    STATUS_ACTIVE = 'active'
    STATUS_INACTIVE = 'inactive'
    STATUS_SUSPENDED = 'suspended'

    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'),
        (STATUS_INACTIVE, 'Inactive'),
        (STATUS_SUSPENDED, 'Suspended'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE,
        related_name='owned_clinics',
        limit_choices_to={'role': 'doctor'}
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=250, unique=True, blank=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='general')
    description = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to='clinic_logos/', null=True, blank=True)

    # Location
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, default='Gujarat')
    pincode = models.CharField(max_length=10)
    landmark = models.CharField(max_length=200, blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    google_maps_link = models.URLField(blank=True, null=True)

    # Contact
    phone = models.CharField(max_length=15)
    alternate_phone = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    website = models.URLField(blank=True, null=True)

    # Status & Subscription
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    is_accepting_appointments = models.BooleanField(default=True)

    # Queue settings
    avg_consultation_minutes = models.PositiveIntegerField(default=10, help_text="Average minutes per patient")
    max_daily_appointments = models.PositiveIntegerField(default=50)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Clinic'
        verbose_name_plural = 'Clinics'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.city})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(f"{self.name}-{self.city}")
            slug = base_slug
            counter = 1
            while Clinic.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def distance_from(self, lat, lng):
        """Calculate distance in km using Haversine formula."""
        if not self.latitude or not self.longitude:
            return None
        R = 6371
        lat1, lon1 = float(self.latitude), float(self.longitude)
        lat2, lon2 = float(lat), float(lng)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return round(R * c, 2)

    @property
    def today_stats(self):
        from apps.appointments.models import Appointment
        today = timezone.now().date()
        qs = Appointment.objects.filter(clinic=self, appointment_date=today)
        return {
            'total': qs.count(),
            'completed': qs.filter(status='completed').count(),
            'pending': qs.filter(status__in=['confirmed', 'waiting']).count(),
            'cancelled': qs.filter(status='cancelled').count(),
        }


class ClinicDoctor(models.Model):
    """Many-to-many relationship between clinics and doctors."""
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name='clinic_doctors')
    doctor = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE,
        related_name='doctor_clinics',
        limit_choices_to={'role': 'doctor'}
    )
    is_primary = models.BooleanField(default=False, help_text="Is this the primary doctor of the clinic?")
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('clinic', 'doctor')
        verbose_name = 'Clinic Doctor'
        verbose_name_plural = 'Clinic Doctors'

    def __str__(self):
        return f"Dr. {self.doctor.get_full_name()} @ {self.clinic.name}"


class ClinicTiming(models.Model):
    DAY_CHOICES = [
        (0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'),
        (3, 'Thursday'), (4, 'Friday'), (5, 'Saturday'), (6, 'Sunday'),
    ]

    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name='timings')
    day_of_week = models.IntegerField(choices=DAY_CHOICES)
    open_time = models.TimeField()
    close_time = models.TimeField()
    is_closed = models.BooleanField(default=False)
    break_start = models.TimeField(null=True, blank=True, help_text="Lunch/break start")
    break_end = models.TimeField(null=True, blank=True, help_text="Lunch/break end")

    class Meta:
        unique_together = ('clinic', 'day_of_week')
        ordering = ['day_of_week']
        verbose_name = 'Clinic Timing'
        verbose_name_plural = 'Clinic Timings'

    def __str__(self):
        day = dict(self.DAY_CHOICES).get(self.day_of_week, '')
        if self.is_closed:
            return f"{self.clinic.name} - {day}: Closed"
        return f"{self.clinic.name} - {day}: {self.open_time} - {self.close_time}"


class ClinicPhoto(models.Model):
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='clinic_photos/')
    caption = models.CharField(max_length=200, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Clinic Photo'
        verbose_name_plural = 'Clinic Photos'

    def __str__(self):
        return f"Photo: {self.clinic.name}"


class ClinicReview(models.Model):
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name='reviews')
    patient = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('clinic', 'patient')
        verbose_name = 'Clinic Review'
        verbose_name_plural = 'Clinic Reviews'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.patient.get_full_name()} → {self.clinic.name}: {self.rating}★"

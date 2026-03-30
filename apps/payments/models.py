from django.db import models
from django.utils import timezone
import uuid
import datetime


class Subscription(models.Model):
    PLAN_FREEMIUM = 'freemium'
    PLAN_BASIC = 'basic'
    PLAN_PRO = 'pro'
    PLAN_HOSPITAL = 'hospital'

    PLAN_CHOICES = [
        (PLAN_FREEMIUM, 'Freemium (2 months free)'),
        (PLAN_BASIC, 'Basic — ₹499/month'),
        (PLAN_PRO, 'Pro — ₹999/month'),
        (PLAN_HOSPITAL, 'Hospital — ₹2999/month'),
    ]

    PLAN_PRICES = {
        PLAN_FREEMIUM: 0,
        PLAN_BASIC: 499,
        PLAN_PRO: 999,
        PLAN_HOSPITAL: 2999,
    }

    STATUS_ACTIVE = 'active'
    STATUS_EXPIRED = 'expired'
    STATUS_CANCELLED = 'cancelled'
    STATUS_PENDING = 'pending'

    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'),
        (STATUS_EXPIRED, 'Expired'),
        (STATUS_CANCELLED, 'Cancelled'),
        (STATUS_PENDING, 'Pending Payment'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clinic = models.ForeignKey('clinics.Clinic', on_delete=models.CASCADE, related_name='subscriptions')
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default=PLAN_FREEMIUM)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_PENDING)
    start_date = models.DateField()
    end_date = models.DateField()
    is_freemium = models.BooleanField(default=False)
    auto_renew = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Subscription'
        verbose_name_plural = 'Subscriptions'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.clinic.name} — {self.get_plan_display()} ({self.status})"

    @property
    def is_active_now(self):
        today = timezone.now().date()
        return self.status == self.STATUS_ACTIVE and self.start_date <= today <= self.end_date

    @property
    def days_remaining(self):
        today = timezone.now().date()
        if self.end_date >= today:
            return (self.end_date - today).days
        return 0

    @property
    def price(self):
        return self.PLAN_PRICES.get(self.plan, 0)

    def renew(self, months=1):
        """Extend subscription by given months."""
        if self.end_date < timezone.now().date():
            self.start_date = timezone.now().date()
        self.end_date = self.end_date + datetime.timedelta(days=30 * months)
        self.status = self.STATUS_ACTIVE
        self.save()


class Payment(models.Model):
    STATUS_CREATED = 'created'
    STATUS_PAID = 'paid'
    STATUS_FAILED = 'failed'
    STATUS_REFUNDED = 'refunded'

    STATUS_CHOICES = [
        (STATUS_CREATED, 'Created'),
        (STATUS_PAID, 'Paid'),
        (STATUS_FAILED, 'Failed'),
        (STATUS_REFUNDED, 'Refunded'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clinic = models.ForeignKey('clinics.Clinic', on_delete=models.CASCADE, related_name='payments')
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='payments'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=5, default='INR')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_CREATED)

    # Razorpay fields
    razorpay_order_id = models.CharField(max_length=200, blank=True, null=True)
    razorpay_payment_id = models.CharField(max_length=200, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=500, blank=True, null=True)

    plan = models.CharField(max_length=20, choices=Subscription.PLAN_CHOICES)
    months = models.PositiveIntegerField(default=1)
    description = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Payment'
        verbose_name_plural = 'Payments'
        ordering = ['-created_at']

    def __str__(self):
        return f"₹{self.amount} — {self.clinic.name} ({self.status})"

from django.contrib import admin
from django.utils.html import format_html
from .models import Subscription, Payment


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = [
        'clinic', 'plan', 'status_badge', 'is_freemium',
        'start_date', 'end_date', 'days_remaining_display', 'created_at'
    ]
    list_filter = ['plan', 'status', 'is_freemium']
    search_fields = ['clinic__name', 'clinic__owner__phone']
    readonly_fields = ['created_at', 'updated_at']
    actions = ['expire_subscriptions', 'activate_subscriptions']

    def status_badge(self, obj):
        if obj.is_active_now:
            color = 'orange' if obj.is_freemium else 'green'
            label = 'Freemium' if obj.is_freemium else 'Active'
        else:
            color = 'red'
            label = obj.get_status_display()
        return format_html(
            '<span style="background:{};color:white;padding:2px 8px;border-radius:4px">{}</span>',
            color, label
        )
    status_badge.short_description = 'Status'

    def days_remaining_display(self, obj):
        d = obj.days_remaining
        color = 'red' if d < 7 else ('orange' if d < 30 else 'green')
        return format_html('<span style="color:{}">{} days</span>', color, d)
    days_remaining_display.short_description = 'Days Left'

    def expire_subscriptions(self, request, queryset):
        queryset.update(status='expired')
    expire_subscriptions.short_description = "Mark as expired"

    def activate_subscriptions(self, request, queryset):
        queryset.update(status='active')
    activate_subscriptions.short_description = "Activate selected"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['clinic', 'amount_display', 'plan', 'months', 'status', 'created_at']
    list_filter = ['status', 'plan', 'created_at']
    search_fields = ['clinic__name', 'razorpay_payment_id', 'razorpay_order_id']
    readonly_fields = ['id', 'created_at', 'updated_at', 'razorpay_order_id', 'razorpay_payment_id']

    def amount_display(self, obj):
        return f"₹{obj.amount}"
    amount_display.short_description = 'Amount'

import hmac
import hashlib
from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.shortcuts import get_object_or_404

from .models import Subscription, Payment
from apps.clinics.models import Clinic


def get_razorpay_client():
    try:
        import razorpay
        return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    except Exception:
        return None


class SubscriptionStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Get Subscription Status",
        operation_description="Get the current subscription status for a clinic.",
        manual_parameters=[
            openapi.Parameter('clinic_id', openapi.IN_QUERY, type=openapi.TYPE_STRING, required=True),
        ],
        tags=['Payments & Subscriptions']
    )
    def get(self, request):
        clinic_id = request.query_params.get('clinic_id')
        clinic = get_object_or_404(Clinic, id=clinic_id, owner=request.user)
        subscription = Subscription.objects.filter(clinic=clinic).order_by('-created_at').first()

        if not subscription:
            return Response({'status': 'no_subscription', 'message': 'No subscription found.'})

        return Response({
            'subscription_id': str(subscription.id),
            'plan': subscription.plan,
            'plan_display': subscription.get_plan_display(),
            'status': subscription.status,
            'is_active': subscription.is_active_now,
            'is_freemium': subscription.is_freemium,
            'start_date': subscription.start_date,
            'end_date': subscription.end_date,
            'days_remaining': subscription.days_remaining,
            'price_per_month': subscription.price,
        })


class CreatePaymentOrderView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Create Razorpay Order",
        operation_description="""
Create a Razorpay payment order to upgrade/renew subscription.

**Plans:**
| Plan | Monthly Price |
|------|--------------|
| basic | ₹499 |
| pro | ₹999 |
| hospital | ₹2999 |

**Flow:**
1. Call this endpoint to get `razorpay_order_id`
2. Open Razorpay checkout in Flutter app
3. On success, call `/payments/verify/` with payment details
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['clinic_id', 'plan', 'months'],
            properties={
                'clinic_id': openapi.Schema(type=openapi.TYPE_STRING),
                'plan': openapi.Schema(type=openapi.TYPE_STRING, enum=['basic', 'pro', 'hospital']),
                'months': openapi.Schema(type=openapi.TYPE_INTEGER, description='1, 3, 6, or 12'),
            }
        ),
        tags=['Payments & Subscriptions']
    )
    def post(self, request):
        clinic_id = request.data.get('clinic_id')
        plan = request.data.get('plan')
        months = int(request.data.get('months', 1))

        if plan not in ['basic', 'pro', 'hospital']:
            return Response({'error': 'Invalid plan.'}, status=status.HTTP_400_BAD_REQUEST)
        if months not in [1, 3, 6, 12]:
            return Response({'error': 'months must be 1, 3, 6, or 12.'}, status=status.HTTP_400_BAD_REQUEST)

        clinic = get_object_or_404(Clinic, id=clinic_id, owner=request.user)

        price_per_month = Subscription.PLAN_PRICES[plan]
        # Discount for longer plans
        discount = {1: 1.0, 3: 0.95, 6: 0.90, 12: 0.85}.get(months, 1.0)
        total_amount = int(price_per_month * months * discount * 100)  # Razorpay in paise

        payment = Payment.objects.create(
            clinic=clinic,
            amount=Decimal(str(total_amount / 100)),
            plan=plan,
            months=months,
            description=f"Qnect {plan.title()} Plan — {months} month(s)",
            status=Payment.STATUS_CREATED,
        )

        client = get_razorpay_client()
        if client and settings.RAZORPAY_KEY_ID:
            try:
                order = client.order.create({
                    'amount': total_amount,
                    'currency': 'INR',
                    'receipt': str(payment.id),
                    'notes': {
                        'clinic_id': str(clinic.id),
                        'plan': plan,
                        'months': str(months),
                    }
                })
                payment.razorpay_order_id = order['id']
                payment.save(update_fields=['razorpay_order_id'])
                razorpay_order_id = order['id']
            except Exception as e:
                razorpay_order_id = f"mock_order_{payment.id}"
        else:
            # Dev mode without real Razorpay keys
            razorpay_order_id = f"mock_order_{payment.id}"

        return Response({
            'payment_id': str(payment.id),
            'razorpay_order_id': razorpay_order_id,
            'razorpay_key_id': settings.RAZORPAY_KEY_ID or 'DEV_MODE',
            'amount': total_amount,
            'currency': 'INR',
            'amount_display': f"₹{total_amount // 100}",
            'plan': plan,
            'months': months,
            'description': payment.description,
        })


class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Verify Payment & Activate Subscription",
        operation_description="""
After Razorpay payment is completed in the Flutter app, call this endpoint to verify and activate the subscription.

Pass the three values returned by Razorpay SDK after successful payment.
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['payment_id', 'razorpay_payment_id', 'razorpay_order_id', 'razorpay_signature'],
            properties={
                'payment_id': openapi.Schema(type=openapi.TYPE_STRING, description='Our internal payment UUID'),
                'razorpay_payment_id': openapi.Schema(type=openapi.TYPE_STRING),
                'razorpay_order_id': openapi.Schema(type=openapi.TYPE_STRING),
                'razorpay_signature': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),
        tags=['Payments & Subscriptions']
    )
    def post(self, request):
        payment_id = request.data.get('payment_id')
        razorpay_payment_id = request.data.get('razorpay_payment_id', '')
        razorpay_order_id = request.data.get('razorpay_order_id', '')
        razorpay_signature = request.data.get('razorpay_signature', '')

        payment = get_object_or_404(Payment, id=payment_id, clinic__owner=request.user)

        # Verify signature
        is_verified = False
        if settings.RAZORPAY_KEY_SECRET and not razorpay_order_id.startswith('mock_'):
            try:
                body = f"{razorpay_order_id}|{razorpay_payment_id}"
                expected = hmac.new(
                    settings.RAZORPAY_KEY_SECRET.encode(),
                    body.encode(),
                    hashlib.sha256
                ).hexdigest()
                is_verified = hmac.compare_digest(expected, razorpay_signature)
            except Exception:
                is_verified = False
        else:
            # Dev mode — accept all
            is_verified = True

        if not is_verified:
            payment.status = Payment.STATUS_FAILED
            payment.save(update_fields=['status'])
            return Response({'error': 'Payment verification failed.'}, status=status.HTTP_400_BAD_REQUEST)

        # Update payment
        payment.razorpay_payment_id = razorpay_payment_id
        payment.razorpay_order_id = razorpay_order_id
        payment.razorpay_signature = razorpay_signature
        payment.status = Payment.STATUS_PAID
        payment.save()

        # Create/extend subscription
        import datetime
        today = timezone.now().date()
        existing_sub = Subscription.objects.filter(
            clinic=payment.clinic, status='active'
        ).order_by('-end_date').first()

        if existing_sub and existing_sub.end_date >= today:
            existing_sub.renew(months=payment.months)
            existing_sub.plan = payment.plan
            existing_sub.is_freemium = False
            existing_sub.save()
            subscription = existing_sub
        else:
            subscription = Subscription.objects.create(
                clinic=payment.clinic,
                plan=payment.plan,
                status=Subscription.STATUS_ACTIVE,
                start_date=today,
                end_date=today + datetime.timedelta(days=30 * payment.months),
                is_freemium=False,
            )

        payment.subscription = subscription
        payment.save(update_fields=['subscription'])

        return Response({
            'message': 'Payment verified. Subscription activated.',
            'subscription': {
                'id': str(subscription.id),
                'plan': subscription.plan,
                'status': subscription.status,
                'end_date': subscription.end_date,
                'days_remaining': subscription.days_remaining,
            }
        })


class PaymentHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary="Payment History (Doctor)",
        manual_parameters=[
            openapi.Parameter('clinic_id', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
        tags=['Payments & Subscriptions']
    )
    def get(self, request):
        clinic_id = request.query_params.get('clinic_id')
        qs = Payment.objects.filter(clinic__owner=request.user)
        if clinic_id:
            qs = qs.filter(clinic__id=clinic_id)
        data = [
            {
                'id': str(p.id),
                'amount': str(p.amount),
                'plan': p.plan,
                'months': p.months,
                'status': p.status,
                'created_at': p.created_at,
            }
            for p in qs.order_by('-created_at')
        ]
        return Response(data)

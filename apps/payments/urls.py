from django.urls import path
from . import views

urlpatterns = [
    path('subscription/', views.SubscriptionStatusView.as_view(), name='subscription-status'),
    path('create-order/', views.CreatePaymentOrderView.as_view(), name='create-payment-order'),
    path('verify/', views.VerifyPaymentView.as_view(), name='verify-payment'),
    path('history/', views.PaymentHistoryView.as_view(), name='payment-history'),
]

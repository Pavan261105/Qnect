from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

urlpatterns = [
    # Registration
    path('register/patient/', views.PatientRegisterView.as_view(), name='patient-register'),
    path('register/doctor/', views.DoctorRegisterView.as_view(), name='doctor-register'),

    # Auth
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

    # Profile
    path('me/', views.MeView.as_view(), name='me'),
    path('me/change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    path('me/patient-profile/', views.PatientProfileUpdateView.as_view(), name='patient-profile-update'),
    path('me/doctor-profile/', views.DoctorProfileUpdateView.as_view(), name='doctor-profile-update'),
    path('me/fcm-token/', views.UpdateFCMTokenView.as_view(), name='update-fcm-token'),
]

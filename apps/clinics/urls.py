from django.urls import path
from . import views

urlpatterns = [
    # Patient-facing
    path('', views.ClinicListView.as_view(), name='clinic-list'),
    path('<uuid:id>/', views.ClinicDetailView.as_view(), name='clinic-detail'),
    path('<uuid:id>/queue/', views.ClinicLiveQueueView.as_view(), name='clinic-live-queue'),
    path('<uuid:id>/review/', views.ClinicReviewView.as_view(), name='clinic-review'),

    # Doctor-facing
    path('my/', views.DoctorClinicListView.as_view(), name='my-clinics'),
    path('create/', views.ClinicCreateView.as_view(), name='clinic-create'),
    path('<uuid:id>/update/', views.ClinicUpdateView.as_view(), name='clinic-update'),
    path('<uuid:id>/toggle-status/', views.ClinicToggleStatusView.as_view(), name='clinic-toggle-status'),
    path('<uuid:id>/timings/', views.ClinicTimingView.as_view(), name='clinic-timings'),
    path('<uuid:id>/photos/', views.ClinicPhotoUploadView.as_view(), name='clinic-photos'),
]

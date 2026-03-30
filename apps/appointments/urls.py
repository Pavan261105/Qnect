from django.urls import path
from . import views

urlpatterns = [
    # Patient
    path('book/', views.BookAppointmentView.as_view(), name='book-appointment'),
    path('my/', views.PatientAppointmentListView.as_view(), name='my-appointments'),
    path('my/<uuid:id>/', views.PatientAppointmentDetailView.as_view(), name='appointment-detail'),
    path('my/<uuid:id>/cancel/', views.CancelAppointmentView.as_view(), name='cancel-appointment'),

    # Doctor
    path('doctor/today/', views.DoctorTodayQueueView.as_view(), name='doctor-today-queue'),
    path('doctor/history/', views.DoctorAppointmentHistoryView.as_view(), name='doctor-history'),
    path('doctor/stats/', views.DoctorClinicStatsView.as_view(), name='doctor-stats'),
    path('doctor/<uuid:id>/complete/', views.CompleteAppointmentView.as_view(), name='complete-appointment'),
    path('doctor/<uuid:id>/no-show/', views.MarkNoShowView.as_view(), name='mark-no-show'),
]

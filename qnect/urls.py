from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

api_info = openapi.Info(
    title="Qnect API",
    default_version='v1',
    description="""
## Qnect - Smart Queue & Clinic Management Platform

Qnect eliminates waiting-room chaos at Indian clinics and hospitals by providing real-time queue management.

### Two Apps:
- **Doctor App** - Manage today's appointments, swipe to complete, view history
- **Patient App** - Find nearby clinics, see live queue, book tokens

### Authentication
All protected endpoints require: `Authorization: Bearer <access_token>`

Get your token from `/api/v1/auth/login/`

### User Roles
| Role | Description |
|------|-------------|
| `patient` | End users who book appointments |
| `doctor` | Registered doctors managing their clinics |
| `admin` | Super admin (Django admin panel) |

### Quick Start
1. Register as patient -> `/api/v1/auth/register/patient/`
2. Register as doctor -> `/api/v1/auth/register/doctor/`
3. Login -> `/api/v1/auth/login/`
4. Use Bearer token in all subsequent requests
    """,
    terms_of_service="https://qnect.in/terms/",
    contact=openapi.Contact(email="support@qnect.in"),
    license=openapi.License(name="Proprietary"),
)

schema_view = get_schema_view(
    api_info,
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # API v1
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/clinics/', include('apps.clinics.urls')),
    path('api/v1/appointments/', include('apps.appointments.urls')),
    path('api/v1/payments/', include('apps.payments.urls')),
    path('api/v1/notifications/', include('apps.notifications.urls')),

    # Swagger UI
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path('api/schema.json', schema_view.without_ui(cache_timeout=0), name='schema-json'),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# Qnect — Backend Developer Documentation

> **Qnect** — Smart Queue & Clinic Management Platform
> *"Queue karo, tension nahi"*

---

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [Project Structure](#2-project-structure)
3. [Authentication](#3-authentication)
4. [Patient App API Guide](#4-patient-app-api-guide)
5. [Doctor App API Guide](#5-doctor-app-api-guide)
6. [Real-Time Queue — WebSocket](#6-real-time-queue--websocket)
7. [Payments & Subscriptions](#7-payments--subscriptions)
8. [Notifications](#8-notifications)
9. [Super Admin Panel](#9-super-admin-panel)
10. [Data Models Reference](#10-data-models-reference)
11. [Error Handling](#11-error-handling)
12. [Environment Variables](#12-environment-variables)
13. [Production Deployment](#13-production-deployment)

---

## 1. Quick Start

### Prerequisites
- Python 3.10+
- pip

### Setup (SQLite — no extra setup needed)

```bash
# 1. Extract the project
unzip qnect.zip
cd qnect

# 2. Create virtual environment
python -m venv venv

# 3. Activate
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Create .env file
cp .env.example .env
# Edit .env if needed (defaults work for local dev)

# 6. Run migrations
python manage.py makemigrations
python manage.py migrate

# 7. Seed demo data
python manage.py seed_data

# 8. Run server
python manage.py runserver
```

### You're live!
| URL | Description |
|-----|-------------|
| http://127.0.0.1:8000/admin/ | Super Admin Panel |
| http://127.0.0.1:8000/api/docs/ | Swagger API Docs |
| http://127.0.0.1:8000/api/redoc/ | ReDoc API Docs |

### Default Credentials (after seed_data)
| Role | Phone/Username | Password |
|------|---------------|----------|
| Super Admin | admin | admin123 |
| Doctor | 9900000001 | doctor123 |
| Patient | 9800000001 | patient123 |

---

## 2. Project Structure

```
qnect/
├── manage.py
├── requirements.txt
├── .env.example
├── qnect/                          # Django project config
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py                     # WebSocket support
│   └── wsgi.py
└── apps/
    ├── accounts/                   # Users, Auth, Profiles
    │   ├── models.py               # User, DoctorProfile, PatientProfile
    │   ├── views.py                # Register, Login, Profile
    │   ├── serializers.py
    │   ├── urls.py
    │   ├── admin.py
    │   └── management/commands/
    │       └── seed_data.py        # Demo data seeder
    ├── clinics/                    # Clinics, Doctors, Timings
    │   ├── models.py               # Clinic, ClinicDoctor, Timing, Review
    │   ├── views.py                # Browse, Manage, Live Queue
    │   ├── serializers.py
    │   ├── urls.py
    │   └── admin.py
    ├── appointments/               # Core Queue Engine
    │   ├── models.py               # Appointment (token, queue logic)
    │   ├── views.py                # Book, Complete, History
    │   ├── serializers.py
    │   ├── consumers.py            # WebSocket consumer
    │   ├── routing.py              # WS URL routing
    │   ├── urls.py
    │   └── admin.py
    ├── payments/                   # Razorpay, Subscriptions
    │   ├── models.py               # Subscription, Payment
    │   ├── views.py
    │   ├── urls.py
    │   └── admin.py
    └── notifications/              # In-app + Push notifications
        ├── models.py
        ├── utils.py                # send_push_notification helpers
        ├── views.py
        ├── urls.py
        └── admin.py
```

---

## 3. Authentication

Qnect uses **JWT (JSON Web Token)** authentication via `djangorestframework-simplejwt`.

### Register — Patient
```
POST /api/v1/auth/register/patient/
```
```json
{
  "phone": "9876543210",
  "first_name": "Arjun",
  "last_name": "Sharma",
  "email": "arjun@gmail.com",
  "password": "MyPass@123",
  "confirm_password": "MyPass@123"
}
```

**Response:**
```json
{
  "message": "Patient registered successfully.",
  "user": { "id": "...", "phone": "9876543210", "role": "patient", ... },
  "tokens": {
    "access": "eyJ...",
    "refresh": "eyJ..."
  }
}
```

### Register — Doctor
```
POST /api/v1/auth/register/doctor/
```
```json
{
  "phone": "9876543211",
  "first_name": "Rajesh",
  "last_name": "Patel",
  "password": "DocPass@123",
  "confirm_password": "DocPass@123",
  "registration_number": "GUJ-99999",
  "specialization": "general",
  "qualification": "MBBS, MD",
  "experience_years": 10,
  "consultation_fee": 300
}
```

### Login
```
POST /api/v1/auth/login/
```
```json
{ "phone": "9876543210", "password": "MyPass@123" }
```

### Using the Token in Flutter

```dart
// Store in secure storage
await secureStorage.write(key: 'access_token', value: tokens['access']);

// Add to all API requests
headers: {
  'Authorization': 'Bearer ${accessToken}',
  'Content-Type': 'application/json',
}
```

### Refresh Token
```
POST /api/v1/auth/token/refresh/
{ "refresh": "eyJ..." }
```

### Token Lifetimes
| Token | Lifetime |
|-------|----------|
| Access | 1 day |
| Refresh | 30 days |

---

## 4. Patient App API Guide

### 4.1 Find Clinics Near Me

```
GET /api/v1/clinics/?lat=23.02&lng=72.57
```

Returns clinics sorted by distance. Each clinic includes:
- `today_stats.pending` — current patients waiting
- `today_stats.completed` — patients done today
- `is_accepting_appointments` — is clinic open now
- `distance_km` — distance from user's location

**Filters:**
```
?category=general          # Filter by category
?city=Ahmedabad            # Filter by city
?search=cardiac            # Search by name/doctor
?is_accepting_appointments=true
```

**Clinic categories:**
`general`, `multispecialty`, `dental`, `eye`, `skin`, `children`, `women`,
`ortho`, `heart`, `neuro`, `ent`, `physio`, `diagnostic`, `ayurveda`, `mental`

---

### 4.2 Clinic Detail + Live Queue

```
GET /api/v1/clinics/{clinic_id}/
```

Returns full details including:
- Doctors list
- Timings (Mon–Sun)
- Photos
- Reviews + rating
- Today's live queue stats

---

### 4.3 Live Queue Status (Poll)

```
GET /api/v1/clinics/{clinic_id}/queue/
```

**Poll this every 10–15 seconds** to update the queue display.

Response:
```json
{
  "clinic_id": "...",
  "clinic_name": "Patel General Clinic",
  "is_accepting_appointments": true,
  "total_today": 20,
  "completed": 12,
  "pending": 8,
  "current_token": 12,
  "estimated_wait_minutes": 64,
  "avg_consultation_minutes": 8,
  "queue": [
    { "token_number": 13, "patient_name": "A****", "status": "confirmed" },
    { "token_number": 14, "patient_name": "K****", "status": "confirmed" }
  ]
}
```

---

### 4.4 Book Appointment

```
POST /api/v1/appointments/book/
Authorization: Bearer <token>
```
```json
{
  "clinic_id": "550e8400-e29b-41d4-a716-446655440000",
  "appointment_date": "2024-12-15",
  "reason": "Fever and cold",
  "symptoms": "High fever since 2 days, runny nose"
}
```

**Response includes your token:**
```json
{
  "id": "...",
  "token_number": 14,
  "appointment_date": "2024-12-15",
  "status": "confirmed",
  "clinic_name": "Patel General Clinic",
  "clinic_address": "Shop 12, Navrangpura...",
  "clinic_lat": 23.0395,
  "clinic_lng": 72.5603,
  "clinic_google_maps": "https://maps.google.com/...",
  "position_in_queue": 6,
  "estimated_wait_minutes": 48,
  "estimated_call_time": "2024-12-15T11:20:00+05:30"
}
```

---

### 4.5 Track My Appointment (Live Position)

```
GET /api/v1/appointments/my/{appointment_id}/
Authorization: Bearer <token>
```

**Refresh every 15 seconds** to update position.

Key fields:
- `position_in_queue` — 0 means you're next!
- `estimated_wait_minutes` — approximate wait
- `status` — `confirmed` → `completed`

**Flutter tip:** When `position_in_queue <= 3`, show "Head to clinic now!" banner.

---

### 4.6 My Appointments List

```
GET /api/v1/appointments/my/
GET /api/v1/appointments/my/?status=confirmed
GET /api/v1/appointments/my/?upcoming=true
Authorization: Bearer <token>
```

---

### 4.7 Cancel Appointment

```
POST /api/v1/appointments/my/{appointment_id}/cancel/
Authorization: Bearer <token>
```

---

### 4.8 Add Review

```
POST /api/v1/clinics/{clinic_id}/review/
Authorization: Bearer <token>
```
```json
{ "rating": 5, "comment": "Very professional doctor. Short wait time!" }
```

---

## 5. Doctor App API Guide

### 5.1 Today's Queue — Main Screen

```
GET /api/v1/appointments/doctor/today/?clinic_id={id}
Authorization: Bearer <doctor_token>
```

This is the **primary screen** of the Doctor App. Shows all pending patients for today.

Response:
```json
{
  "clinic_id": "...",
  "clinic_name": "Patel General Clinic",
  "date": "2024-12-15",
  "completed_today": 12,
  "pending_count": 8,
  "appointments": [
    {
      "id": "...",
      "token_number": 13,
      "patient_name": "Arjun Sharma",
      "patient_phone": "9800000001",
      "patient_age": 28,
      "patient_gender": "male",
      "reason": "Fever and cold",
      "symptoms": "High fever since 2 days",
      "status": "confirmed",
      "booked_at": "2024-12-15T09:15:00+05:30"
    }
  ]
}
```

---

### 5.2 Complete Appointment — Swipe Gesture

```
POST /api/v1/appointments/doctor/{appointment_id}/complete/
Authorization: Bearer <doctor_token>
```
```json
{ "notes": "Prescribed paracetamol, rest for 3 days." }
```

**Flutter implementation:**
```dart
// Swipe right-to-left on patient card
Dismissible(
  key: Key(appointment.id),
  direction: DismissDirection.endToStart,
  background: Container(color: Colors.green, child: Icon(Icons.check)),
  onDismissed: (direction) async {
    await api.completeAppointment(appointment.id);
    setState(() => appointments.remove(appointment));
  },
)
```

On completion:
- Patient record is marked complete ✅
- Timestamp recorded
- Next patient gets push notification "Your turn soon"
- WebSocket broadcasts queue update to all watchers

---

### 5.3 Mark No Show

```
POST /api/v1/appointments/doctor/{appointment_id}/no-show/
Authorization: Bearer <doctor_token>
```

---

### 5.4 Appointment History

```
GET /api/v1/appointments/doctor/history/?clinic_id={id}
GET /api/v1/appointments/doctor/history/?clinic_id={id}&date=2024-12-14
Authorization: Bearer <doctor_token>
```

---

### 5.5 Clinic Stats Dashboard

```
GET /api/v1/appointments/doctor/stats/?clinic_id={id}
Authorization: Bearer <doctor_token>
```

Response:
```json
{
  "clinic": "Patel General Clinic",
  "today": {
    "total": 20, "completed": 12, "pending": 6,
    "cancelled": 1, "no_show": 1
  },
  "all_time": {
    "total": 1240, "completed": 1180
  }
}
```

---

### 5.6 Manage My Clinics

```
GET  /api/v1/clinics/my/                    # List my clinics
POST /api/v1/clinics/create/                # Create new clinic
PATCH /api/v1/clinics/{id}/update/          # Update clinic info
POST /api/v1/clinics/{id}/toggle-status/    # Open/close for the day
GET  /api/v1/clinics/{id}/timings/          # Get timings
POST /api/v1/clinics/{id}/timings/          # Set timings
POST /api/v1/clinics/{id}/photos/           # Upload clinic photo
```

**Create Clinic body:**
```json
{
  "name": "My New Clinic",
  "category": "general",
  "address": "123, Main Road",
  "city": "Ahmedabad",
  "state": "Gujarat",
  "pincode": "380001",
  "phone": "07912345678",
  "latitude": 23.0225,
  "longitude": 72.5714,
  "avg_consultation_minutes": 10,
  "max_daily_appointments": 50
}
```

**On creation:** 2-month freemium subscription is auto-activated.

---

## 6. Real-Time Queue — WebSocket

Connect to the queue WebSocket for instant updates (no polling needed).

### Connection URL
```
ws://127.0.0.1:8000/ws/queue/{clinic_id}/
```

### Flutter Example

```dart
import 'package:web_socket_channel/web_socket_channel.dart';

class QueueWebSocket {
  late WebSocketChannel channel;

  void connect(String clinicId) {
    channel = WebSocketChannel.connect(
      Uri.parse('ws://your-api.qnect.in/ws/queue/$clinicId/'),
    );

    channel.stream.listen((message) {
      final data = jsonDecode(message);

      if (data['type'] == 'queue_stats') {
        // Initial full stats on connect
        updateQueueDisplay(data['data']);
      }

      if (data['type'] == 'queue_update') {
        // Fired every time a patient is completed
        updateQueueDisplay(data['data']);
        showCompletedBanner(data['completed_token']);
      }
    });
  }

  void ping() {
    channel.sink.add(jsonEncode({'type': 'ping'}));
  }

  void disconnect() => channel.sink.close();
}
```

### Message Types

| Type | Direction | Description |
|------|-----------|-------------|
| `queue_stats` | Server → Client | Full queue on connect |
| `queue_update` | Server → Client | Fired when appointment completed |
| `ping` | Client → Server | Keep-alive |
| `pong` | Server → Client | Keep-alive response |
| `get_stats` | Client → Server | Request fresh stats |

> **Note:** If Redis is not running, the system falls back to REST polling. WebSocket is enhancement, not dependency.

---

## 7. Payments & Subscriptions

### Business Model
- **0–2 months:** Free (Freemium) — auto-applied on clinic creation
- **Month 3+:** Doctor must subscribe to keep clinic active

### Plans
| Plan | Monthly Price | Target |
|------|--------------|--------|
| Basic | ₹499 | Solo GP, small clinic |
| Pro | ₹999 | Multi-doctor clinic |
| Hospital | ₹2,999 | Hospital / 10+ doctors |

**Multi-month discounts:** 3M=5%, 6M=10%, 12M=15%

### Check Subscription Status
```
GET /api/v1/payments/subscription/?clinic_id={id}
Authorization: Bearer <doctor_token>
```

### Payment Flow (Razorpay)

**Step 1 — Create Order**
```
POST /api/v1/payments/create-order/
Authorization: Bearer <doctor_token>
```
```json
{ "clinic_id": "...", "plan": "basic", "months": 3 }
```
Returns `razorpay_order_id` and `amount`.

**Step 2 — Open Razorpay in Flutter**
```dart
var options = {
  'key': razorpayKeyId,
  'amount': amount,
  'order_id': razorpayOrderId,
  'name': 'Qnect',
  'description': 'Basic Plan - 3 months',
  'prefill': {'contact': doctorPhone},
};
_razorpay.open(options);
```

**Step 3 — Verify Payment**
```
POST /api/v1/payments/verify/
Authorization: Bearer <doctor_token>
```
```json
{
  "payment_id": "our-uuid",
  "razorpay_payment_id": "pay_xxx",
  "razorpay_order_id": "order_xxx",
  "razorpay_signature": "sig_xxx"
}
```

On success, subscription is activated immediately.

**Dev Mode:** If `RAZORPAY_KEY_ID` is not set in `.env`, payments are auto-approved (for testing).

---

## 8. Notifications

### In-App Notifications
```
GET  /api/v1/notifications/              # Get all (last 50)
POST /api/v1/notifications/{id}/read/    # Mark one read
POST /api/v1/notifications/read-all/     # Mark all read
Authorization: Bearer <token>
```

### Push Notifications (Firebase FCM)

**Register Device Token:**
```
POST /api/v1/auth/me/fcm-token/
Authorization: Bearer <token>
```
```json
{ "fcm_token": "firebase-device-token-here" }
```

**Auto-triggered notifications:**
| Event | Recipient | Message |
|-------|-----------|---------|
| Appointment booked | Patient | "Token #14 confirmed at Patel Clinic" |
| 3 patients ahead | Patient | "Almost your turn — 3 ahead" |
| Your turn now | Patient | "Token #14 — Please proceed!" |

---

## 9. Super Admin Panel

Access: `http://127.0.0.1:8000/admin/`

### What You Can Do

**Users:**
- View/edit all patients and doctors
- Verify/unverify doctors
- Enable/disable accounts
- Reset passwords

**Clinics:**
- View all clinics with subscription status
- Activate / suspend clinics
- Edit clinic details
- View reviews

**Appointments:**
- View all appointments across clinics
- Filter by date, clinic, status
- Override appointment status

**Subscriptions:**
- View all subscriptions
- Manually activate/expire
- See days remaining (color-coded)
- Identify freemium vs paid

**Payments:**
- View all Razorpay transactions
- Track paid/failed payments

---

## 10. Data Models Reference

### User Roles
| Role | Description |
|------|-------------|
| `patient` | End user who books appointments |
| `doctor` | Registered doctor |
| `admin` | Super admin |

### Appointment Statuses
| Status | Description |
|--------|-------------|
| `confirmed` | Booked, waiting in queue |
| `waiting` | Patient arrived, in waiting room |
| `completed` | Doctor swiped — consultation done |
| `cancelled` | Patient cancelled |
| `no_show` | Patient didn't show up |

### Subscription Plans
| Plan | Price |
|------|-------|
| `freemium` | ₹0 (2 months) |
| `basic` | ₹499/month |
| `pro` | ₹999/month |
| `hospital` | ₹2,999/month |

### Clinic Categories
`general`, `multispecialty`, `dental`, `eye`, `skin`, `children`,
`women`, `ortho`, `heart`, `neuro`, `ent`, `physio`, `diagnostic`,
`ayurveda`, `mental`, `other`

### Doctor Specializations
`general`, `cardiologist`, `dermatologist`, `orthopedic`, `gynecologist`,
`pediatrician`, `neurologist`, `psychiatrist`, `ophthalmologist`, `ent`,
`dentist`, `urologist`, `gastroenterologist`, `pulmonologist`,
`endocrinologist`, `oncologist`, `radiologist`, `surgeon`, `physiotherapist`

---

## 11. Error Handling

All errors follow this format:
```json
{ "error": "Human-readable message" }
```

Or for validation errors:
```json
{
  "phone": ["This field is required."],
  "password": ["Password too short."]
}
```

### HTTP Status Codes
| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 400 | Bad request / Validation error |
| 401 | Not authenticated |
| 403 | Forbidden (wrong role) |
| 404 | Not found |
| 500 | Server error |

### Flutter Error Handling
```dart
try {
  final response = await dio.post('/api/v1/appointments/book/', data: body);
  // success
} on DioException catch (e) {
  if (e.response?.statusCode == 400) {
    final errors = e.response?.data;
    showErrorSnackbar(errors['error'] ?? 'Validation failed');
  } else if (e.response?.statusCode == 401) {
    // Token expired — redirect to login
    await refreshToken();
  }
}
```

---

## 12. Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | Yes | dev key | Django secret key |
| `DEBUG` | No | True | Debug mode |
| `ALLOWED_HOSTS` | No | localhost | Comma-separated hosts |
| `USE_SQLITE` | No | True | Use SQLite (dev) or PostgreSQL |
| `DB_NAME` | If PostgreSQL | qnect_db | Database name |
| `DB_USER` | If PostgreSQL | postgres | DB user |
| `DB_PASSWORD` | If PostgreSQL | - | DB password |
| `DB_HOST` | If PostgreSQL | localhost | DB host |
| `REDIS_URL` | No | - | Redis for WebSockets + Celery |
| `RAZORPAY_KEY_ID` | No | - | Razorpay API key |
| `RAZORPAY_KEY_SECRET` | No | - | Razorpay secret |
| `FIREBASE_SERVER_KEY` | No | - | FCM push notifications |
| `EMAIL_HOST_USER` | No | - | Email for notifications |
| `EMAIL_HOST_PASSWORD` | No | - | Email app password |

---

## 13. Production Deployment

### Switch to PostgreSQL
In `.env`:
```
USE_SQLITE=False
DB_NAME=qnect_prod
DB_USER=qnect_user
DB_PASSWORD=strong_password
DB_HOST=localhost
```

### Switch to Redis for WebSockets
In `.env`:
```
REDIS_URL=redis://localhost:6379/0
```

In `settings.py`, update `CHANNEL_LAYERS` to use `channels_redis`.

### Security Checklist
```
DEBUG=False
SECRET_KEY=<50+ random chars>
ALLOWED_HOSTS=api.qnect.in
```

Run:
```bash
python manage.py collectstatic
python manage.py check --deploy
```

### Run with Daphne (ASGI — supports WebSocket)
```bash
pip install daphne
daphne -b 0.0.0.0 -p 8000 qnect.asgi:application
```

### Systemd service example
```ini
[Unit]
Description=Qnect Django API
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/var/www/qnect
ExecStart=/var/www/qnect/venv/bin/daphne -b 0.0.0.0 -p 8000 qnect.asgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

---

## API Base URL Summary

```
Base URL (local):   http://127.0.0.1:8000/api/v1/
Base URL (prod):    https://api.qnect.in/api/v1/

WebSocket (local):  ws://127.0.0.1:8000/ws/queue/{clinic_id}/
WebSocket (prod):   wss://api.qnect.in/ws/queue/{clinic_id}/

Admin:              http://127.0.0.1:8000/admin/
Swagger:            http://127.0.0.1:8000/api/docs/
```

---

*Built for Qnect Technologies Pvt. Ltd. — Ahmedabad, Gujarat*
*"Queue karo, tension nahi" 🏥*

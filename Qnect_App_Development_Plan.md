# Qnect - Flutter App Development Plan

## 📱 1. Project Overview
Qnect is a dual-app platform designed to solve wait-time management in clinics.
- **Patient App**: Search, filter, book tokens, and track live queue position.
- **Doctor App**: Manage daily queue, swipe-to-complete appointments, and view history.

---

## 🎨 2. Unified Design System
- **Primary Color**: `#2A66FF` (Medical Blue)
- **Secondary Color**: `#1AC968` (Success Green for completed actions)
- **Error Color**: `#F31260` (Alert/Cancel)
- **Typography**: `Outfit` or `Inter` (Sans-serif)
- **Real-time Elements**: Pulse animations on the "Live Queue" widget.

---

## 👤 3. Patient App Development (Discovery & Booking)

### Screen 1: Splash & Onboarding
- **Action**: Check if `access_token` exists in Secure Storage.
- **Logic**: If token valid -> Home, Else -> Login.
- **Animation**: Lottie pulse animation.

### Screen 2: Login / Registration
- **API**: `POST /api/v1/auth/register/patient/` & `POST /api/v1/auth/login/`
- **Fields**: Phone, Password, Name.
- **Toast**: "Welcome aboard!" on success.

### Screen 3: Home (Discovery)
- **API**: `GET /api/v1/clinics/`
- **Params**: `lat`, `lng` (from device GPS), `category`, `search` (Search by Doctor/Clinic/City).
- **Features**:
  - Distance calculation (Returns `distance_km`).
  - Search bar with debouncing (300ms).
  - Category horizontal chips (General, Dental, etc.).

### Screen 4: Clinic Detail & Live Queue
- **API**: `GET /api/v1/clinics/<id>/detail/` & `GET /api/v1/clinics/<id>/queue/`
- **Real-time**: Poll the `/queue/` endpoint every 10 seconds.
- **UI**:
  - "Completed" vs "Pending" stats cards.
  - "My Token" entry (if already booked).
  - "Estimated wait time" dynamically calculated.

### Screen 5: Book Appointment
- **API**: `POST /api/v1/appointments/book/`
- **Payload**: `clinic_id`, `reason`, `symptoms`.
- **Response**: Returns Token #.
- **Transition**: Slide up BottomSheet with "Success" checkmark animation.

---

## 🩺 4. Doctor App Development (Queue Management)

### Screen 1: Login
- **Fields**: Phone, Password.
- **Restriction**: Ensure `user.role == 'doctor'`.

### Screen 2: Today's Appointments (Main)
- **API**: `GET /api/v1/appointments/doctor/today/?clinic_id=<id>`
- **UI Table/List**:
  - Name, Phone Number, Token Number.
  - Status Badge (Confirmed/Waiting).
- **Gesture**: **Swipe Right-to-Left** on a patient card.
  - **Action**: Call `POST /api/v1/appointments/doctor/<id>/complete/`.
  - **Animation**: Card slides out and disappears; Success snackbar "Appointment Completed".

### Screen 3: Appointment History
- **API**: `GET /api/v1/appointments/doctor/history/?clinic_id=<id>`
- **Features**: Filter by date picker to view past patients.

---

## ⚙️ 5. Technical Requirements & Best Practices

### A. Networking Layer (Dio)
- **Interceptors**: 
  - Add `Authorization: Bearer <token>` to all protected headers.
  - Handle `401 Unauthorized` by calling `POST /api/v1/auth/token/refresh/`.

### B. Error Handling
- **Toast Messaging**:
  - `400 Bad Request`: Show specific field error (e.g., "Phone already registered").
  - `403 Forbidden`: "Unauthorized access".
  - `No Internet`: Full-screen "Retry" animation.

### C. Success Feedback
- Confirmed Token booking should trigger a "Confetti" effect.
- Marked completed should play a subtle "Ding" sound (optional).

### D. Real-time Accuracy
- Use `StreamBuilder` in Flutter to handle polling/refreshing the Live Queue data, ensuring the user always sees the correct "Current Token".
- Limitation: Maximum 2 devices can track a single live queue simultaneously (server-side preference).

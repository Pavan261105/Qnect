"""
Management command to seed the database with realistic demo data.

Usage:
    python manage.py seed_data
    python manage.py seed_data --clear   (clears existing data first)
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.hashers import make_password
import datetime
import random


class Command(BaseCommand):
    help = 'Seed the database with demo data for Qnect'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before seeding',
        )

    def handle(self, *args, **options):
        if options['clear']:
            self.stdout.write(self.style.WARNING('Clearing existing data...'))
            self._clear_data()

        self.stdout.write(self.style.SUCCESS('🌱 Seeding Qnect database...'))

        superadmin = self._create_superadmin()
        doctors = self._create_doctors()
        clinics = self._create_clinics(doctors)
        patients = self._create_patients()
        self._create_appointments(clinics, patients)
        self._create_subscriptions(clinics)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('✅ Seed complete!'))
        self.stdout.write('')
        self.stdout.write('─' * 50)
        self.stdout.write(self.style.SUCCESS('🔐 SUPER ADMIN LOGIN'))
        self.stdout.write('─' * 50)
        self.stdout.write(f'   Admin URL : http://127.0.0.1:8000/admin/')
        self.stdout.write(f'   Username  : admin')
        self.stdout.write(f'   Password  : admin123')
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('📱 DOCTOR TEST ACCOUNTS'))
        self.stdout.write('─' * 50)
        self.stdout.write(f'   Phone     : 9900000001')
        self.stdout.write(f'   Password  : doctor123')
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('👤 PATIENT TEST ACCOUNTS'))
        self.stdout.write('─' * 50)
        self.stdout.write(f'   Phone     : 9800000001')
        self.stdout.write(f'   Password  : patient123')
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('📖 API DOCUMENTATION'))
        self.stdout.write('─' * 50)
        self.stdout.write(f'   Swagger   : http://127.0.0.1:8000/api/docs/')
        self.stdout.write(f'   ReDoc     : http://127.0.0.1:8000/api/redoc/')
        self.stdout.write('─' * 50)

    def _clear_data(self):
        from apps.appointments.models import Appointment
        from apps.payments.models import Subscription, Payment
        from apps.clinics.models import Clinic, ClinicDoctor, ClinicTiming, ClinicReview
        from apps.notifications.models import Notification
        from apps.accounts.models import User, DoctorProfile, PatientProfile

        Appointment.objects.all().delete()
        Payment.objects.all().delete()
        Subscription.objects.all().delete()
        ClinicReview.objects.all().delete()
        ClinicDoctor.objects.all().delete()
        ClinicTiming.objects.all().delete()
        Clinic.objects.all().delete()
        Notification.objects.all().delete()
        DoctorProfile.objects.all().delete()
        PatientProfile.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()
        self.stdout.write(self.style.SUCCESS('  ✓ Cleared existing data'))

    def _create_superadmin(self):
        from apps.accounts.models import User
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'phone': '9000000000',
                'first_name': 'Super',
                'last_name': 'Admin',
                'email': 'admin@qnect.in',
                'role': User.ROLE_ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'is_verified': True,
            }
        )
        if created:
            admin.set_password('admin123')
            admin.save()
            self.stdout.write(self.style.SUCCESS('  ✓ Superadmin created'))
        return admin

    def _create_doctors(self):
        from apps.accounts.models import User, DoctorProfile

        doctor_data = [
            {
                'phone': '9900000001', 'first_name': 'Rajesh', 'last_name': 'Patel',
                'specialization': 'general', 'qualification': 'MBBS, MD',
                'registration_number': 'GUJ-12345', 'experience_years': 15,
                'consultation_fee': 300,
            },
            {
                'phone': '9900000002', 'first_name': 'Priya', 'last_name': 'Shah',
                'specialization': 'gynecologist', 'qualification': 'MBBS, MS (OBG)',
                'registration_number': 'GUJ-23456', 'experience_years': 12,
                'consultation_fee': 500,
            },
            {
                'phone': '9900000003', 'first_name': 'Amit', 'last_name': 'Desai',
                'specialization': 'cardiologist', 'qualification': 'MBBS, MD, DM (Cardiology)',
                'registration_number': 'GUJ-34567', 'experience_years': 20,
                'consultation_fee': 800,
            },
            {
                'phone': '9900000004', 'first_name': 'Sunita', 'last_name': 'Mehta',
                'specialization': 'pediatrician', 'qualification': 'MBBS, MD (Pediatrics)',
                'registration_number': 'GUJ-45678', 'experience_years': 10,
                'consultation_fee': 400,
            },
            {
                'phone': '9900000005', 'first_name': 'Vikram', 'last_name': 'Joshi',
                'specialization': 'orthopedic', 'qualification': 'MBBS, MS (Ortho)',
                'registration_number': 'GUJ-56789', 'experience_years': 18,
                'consultation_fee': 600,
            },
        ]

        doctors = []
        for d in doctor_data:
            user, created = User.objects.get_or_create(
                phone=d['phone'],
                defaults={
                    'username': d['phone'],
                    'first_name': d['first_name'],
                    'last_name': d['last_name'],
                    'email': f"{d['first_name'].lower()}@qnect.in",
                    'role': User.ROLE_DOCTOR,
                    'is_verified': True,
                }
            )
            if created:
                user.set_password('doctor123')
                user.save()
                DoctorProfile.objects.create(
                    user=user,
                    specialization=d['specialization'],
                    qualification=d['qualification'],
                    registration_number=d['registration_number'],
                    experience_years=d['experience_years'],
                    consultation_fee=d['consultation_fee'],
                    is_verified_doctor=True,
                )
            doctors.append(user)

        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(doctors)} doctors created'))
        return doctors

    def _create_clinics(self, doctors):
        from apps.clinics.models import Clinic, ClinicDoctor, ClinicTiming

        clinic_data = [
            {
                'name': 'Patel General Clinic',
                'category': 'general',
                'address': 'Shop 12, Navrangpura Complex, C.G. Road',
                'city': 'Ahmedabad', 'pincode': '380009',
                'phone': '07926540001',
                'latitude': 23.0395, 'longitude': 72.5603,
                'avg_consultation_minutes': 8,
                'doctor_index': 0,
            },
            {
                'name': 'Shah Maternity & Women Care',
                'category': 'women',
                'address': 'B-204, Satellite Road, Jodhpur',
                'city': 'Ahmedabad', 'pincode': '380015',
                'phone': '07926540002',
                'latitude': 23.0204, 'longitude': 72.5110,
                'avg_consultation_minutes': 15,
                'doctor_index': 1,
            },
            {
                'name': 'Desai Heart & Chest Hospital',
                'category': 'heart',
                'address': '3rd Floor, Medical Hub, Paldi',
                'city': 'Ahmedabad', 'pincode': '380007',
                'phone': '07926540003',
                'latitude': 23.0171, 'longitude': 72.5805,
                'avg_consultation_minutes': 20,
                'doctor_index': 2,
            },
            {
                'name': 'Mehta Children Hospital',
                'category': 'children',
                'address': 'Near Shyamal Cross Roads, Vastrapur',
                'city': 'Ahmedabad', 'pincode': '380054',
                'phone': '07926540004',
                'latitude': 23.0309, 'longitude': 72.5217,
                'avg_consultation_minutes': 10,
                'doctor_index': 3,
            },
            {
                'name': 'Joshi Ortho & Spine Clinic',
                'category': 'ortho',
                'address': 'Ground Floor, Iscon Mall Road, Prahlad Nagar',
                'city': 'Ahmedabad', 'pincode': '380015',
                'phone': '07926540005',
                'latitude': 23.0174, 'longitude': 72.5048,
                'avg_consultation_minutes': 12,
                'doctor_index': 4,
            },
        ]

        # Monday–Saturday timings
        default_timings = [
            {'day': 0, 'open': '09:00', 'close': '13:00', 'break_s': None, 'break_e': None},
            {'day': 0, 'open': '17:00', 'close': '20:00', 'break_s': None, 'break_e': None},
        ]

        clinics = []
        for cd in clinic_data:
            doctor = doctors[cd['doctor_index']]
            clinic, created = Clinic.objects.get_or_create(
                name=cd['name'],
                defaults={
                    'owner': doctor,
                    'category': cd['category'],
                    'address': cd['address'],
                    'city': cd['city'],
                    'state': 'Gujarat',
                    'pincode': cd['pincode'],
                    'phone': cd['phone'],
                    'latitude': cd['latitude'],
                    'longitude': cd['longitude'],
                    'avg_consultation_minutes': cd['avg_consultation_minutes'],
                    'max_daily_appointments': 60,
                    'status': Clinic.STATUS_ACTIVE,
                    'is_accepting_appointments': True,
                }
            )
            if created:
                # Add owner as doctor
                ClinicDoctor.objects.get_or_create(
                    clinic=clinic, doctor=doctor,
                    defaults={'is_primary': True, 'is_active': True}
                )
                # Add timings Mon–Sat morning + evening
                for day in range(6):  # Monday to Saturday
                    ClinicTiming.objects.get_or_create(
                        clinic=clinic, day_of_week=day,
                        defaults={
                            'open_time': '09:00',
                            'close_time': '20:00',
                            'break_start': '13:00',
                            'break_end': '17:00',
                            'is_closed': False,
                        }
                    )
                # Sunday closed
                ClinicTiming.objects.get_or_create(
                    clinic=clinic, day_of_week=6,
                    defaults={'open_time': '10:00', 'close_time': '13:00', 'is_closed': True}
                )

            clinics.append(clinic)

        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(clinics)} clinics created'))
        return clinics

    def _create_patients(self):
        from apps.accounts.models import User, PatientProfile

        patient_data = [
            {'phone': '9800000001', 'first_name': 'Arjun', 'last_name': 'Sharma', 'gender': 'male', 'city': 'Ahmedabad'},
            {'phone': '9800000002', 'first_name': 'Kavya', 'last_name': 'Patel', 'gender': 'female', 'city': 'Ahmedabad'},
            {'phone': '9800000003', 'first_name': 'Rohan', 'last_name': 'Mehta', 'gender': 'male', 'city': 'Ahmedabad'},
            {'phone': '9800000004', 'first_name': 'Nisha', 'last_name': 'Shah', 'gender': 'female', 'city': 'Surat'},
            {'phone': '9800000005', 'first_name': 'Deepak', 'last_name': 'Joshi', 'gender': 'male', 'city': 'Ahmedabad'},
            {'phone': '9800000006', 'first_name': 'Pooja', 'last_name': 'Desai', 'gender': 'female', 'city': 'Vadodara'},
            {'phone': '9800000007', 'first_name': 'Kiran', 'last_name': 'Rao', 'gender': 'male', 'city': 'Ahmedabad'},
            {'phone': '9800000008', 'first_name': 'Meera', 'last_name': 'Gupta', 'gender': 'female', 'city': 'Ahmedabad'},
        ]

        patients = []
        for p in patient_data:
            user, created = User.objects.get_or_create(
                phone=p['phone'],
                defaults={
                    'username': p['phone'],
                    'first_name': p['first_name'],
                    'last_name': p['last_name'],
                    'email': f"{p['first_name'].lower()}{p['phone'][-4:]}@gmail.com",
                    'role': User.ROLE_PATIENT,
                    'is_verified': True,
                }
            )
            if created:
                user.set_password('patient123')
                user.save()
                PatientProfile.objects.create(
                    user=user,
                    gender=p['gender'],
                    city=p['city'],
                    date_of_birth=datetime.date(
                        random.randint(1970, 2000),
                        random.randint(1, 12),
                        random.randint(1, 28)
                    ),
                    blood_group=random.choice(['A+', 'B+', 'O+', 'AB+']),
                )
            patients.append(user)

        self.stdout.write(self.style.SUCCESS(f'  ✓ {len(patients)} patients created'))
        return patients

    def _create_appointments(self, clinics, patients):
        from apps.appointments.models import Appointment

        today = timezone.now().date()
        yesterday = today - datetime.timedelta(days=1)

        count = 0
        for clinic in clinics:
            # Today's appointments — mix of completed and pending
            token = 1
            for i, patient in enumerate(patients):
                apt_status = 'completed' if i < 4 else 'confirmed'
                apt, created = Appointment.objects.get_or_create(
                    clinic=clinic,
                    patient=patient,
                    appointment_date=today,
                    defaults={
                        'token_number': token,
                        'status': apt_status,
                        'reason': random.choice([
                            'Fever and cold', 'Regular checkup', 'Back pain',
                            'Headache', 'Stomach ache', 'Follow-up',
                            'Vaccination', 'Blood pressure review',
                        ]),
                        'patient_name': patient.get_full_name(),
                        'patient_phone': patient.phone,
                        'completed_at': timezone.now() if apt_status == 'completed' else None,
                    }
                )
                token += 1
                if created:
                    count += 1

            # Yesterday's appointments — all completed
            token = 1
            for patient in patients[:5]:
                Appointment.objects.get_or_create(
                    clinic=clinic,
                    patient=patient,
                    appointment_date=yesterday,
                    defaults={
                        'token_number': token,
                        'status': 'completed',
                        'reason': 'Previous consultation',
                        'patient_name': patient.get_full_name(),
                        'patient_phone': patient.phone,
                        'completed_at': timezone.now() - datetime.timedelta(days=1),
                    }
                )
                token += 1

        self.stdout.write(self.style.SUCCESS(f'  ✓ {count} appointments created (today + yesterday)'))

    def _create_subscriptions(self, clinics):
        from apps.payments.models import Subscription

        today = timezone.now().date()
        count = 0
        for clinic in clinics:
            sub, created = Subscription.objects.get_or_create(
                clinic=clinic,
                defaults={
                    'plan': Subscription.PLAN_FREEMIUM,
                    'status': Subscription.STATUS_ACTIVE,
                    'start_date': today - datetime.timedelta(days=10),
                    'end_date': today + datetime.timedelta(days=50),
                    'is_freemium': True,
                }
            )
            if created:
                count += 1

        self.stdout.write(self.style.SUCCESS(f'  ✓ {count} freemium subscriptions created'))

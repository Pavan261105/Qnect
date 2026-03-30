# 🏥 Qnect — Smart Queue & Clinic Management Platform

> *"Queue karo, tension nahi"*

Qnect eliminates waiting-room chaos at Indian clinics and hospitals by providing real-time token-based queue management.

---

## ⚡ Setup in 5 Minutes

```bash
# 1. Create & activate virtual environment
python -m venv venv
source venv/bin/activate      # Mac/Linux
# venv\Scripts\activate       # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy env file
cp .env.example .env

# 4. Run migrations
python manage.py makemigrations
python manage.py migrate

# 5. Seed demo data
python manage.py seed_data

# 6. Start server
python manage.py runserver
```

## 🔗 URLs

| | URL |
|--|-----|
| **Admin Panel** | http://127.0.0.1:8000/admin/ |
| **Swagger API** | http://127.0.0.1:8000/api/docs/ |
| **ReDoc** | http://127.0.0.1:8000/api/redoc/ |

## 🔐 Test Credentials

| Role | Phone / Username | Password |
|------|-----------------|----------|
| Super Admin | `admin` | `admin123` |
| Doctor | `9900000001` | `doctor123` |
| Patient | `9800000001` | `patient123` |

## 📖 Full Documentation

See **[DOCUMENTATION.md](DOCUMENTATION.md)** for complete API reference.

---

*Qnect Technologies Pvt. Ltd. — Ahmedabad, Gujarat 🇮🇳*

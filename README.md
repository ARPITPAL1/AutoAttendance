# SOA Smart Attendance System

**Fingerprint-Based Automated Attendance Management System**  
Siksha 'O' Anusandhan University · Raspberry Pi Zero 2 W · Django · React

---

## Overview

A production-quality, full-stack attendance management platform that uses a **Raspberry Pi Zero 2 W + fingerprint sensor** to automate student attendance recording, with a professional web dashboard for teachers and a secure student portal.

```
┌─────────────────┐    REST API / WebSocket    ┌──────────────────────┐
│  Raspberry Pi   │◄──────────────────────────►│   Django Backend     │
│  - R307 Sensor  │                            │  - PostgreSQL DB     │
│  - 2 Buttons    │                            │  - Redis Channels    │
└─────────────────┘                            └──────────┬───────────┘
                                                          │  REST API
                                                ┌─────────▼───────────┐
                                                │   React Frontend     │
                                                │  - Teacher Dashboard │
                                                │  - Student Portal    │
                                                └─────────────────────┘
```

---

## Tech Stack

| Layer        | Technology                              |
|--------------|------------------------------------------|
| Frontend     | React 19 + Vite, Tailwind CSS v4, Recharts, Lucide Icons |
| Backend      | Python 3.14, Django 5.1, Django REST Framework |
| Real-time    | Django Channels, Redis, WebSockets        |
| Database     | PostgreSQL                               |
| Auth         | JWT (SimpleJWT) + Role-based access control |
| Hardware     | Raspberry Pi Zero 2 W, R307 Fingerprint Sensor |
| Reports      | ReportLab (PDF), openpyxl (Excel), CSV   |
| QR Codes     | qrcode (backend), qrcode.react (frontend) |

---

## Prerequisites

- **Windows / Linux / macOS** development machine
- **Python 3.10+**
- **Node.js 18+**
- **PostgreSQL 14+**
- **Redis 6+** (for WebSocket channel layer)

---

## Quick Start

### 1. Clone / Navigate to Project

```powershell
cd E:\Attendance
```

### 2. Backend Setup

```powershell
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1        # Windows PowerShell
# source venv/bin/activate          # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env — set your DB credentials, SECRET_KEY, etc.
```

**.env configuration:**
```
SECRET_KEY=your-very-secret-key-change-this
DEBUG=True
DB_NAME=attendance_db
DB_USER=postgres
DB_PASSWORD=yourpassword
DB_HOST=localhost
DB_PORT=5432
REDIS_URL=redis://localhost:6379/0
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173
```

```powershell
# Create PostgreSQL database
# (run in psql or pgAdmin)
# CREATE DATABASE attendance_db;

# Run migrations
python manage.py makemigrations core students attendance hardware notifications reports
python manage.py migrate

# Seed sample data (creates admin, teacher, students, attendance)
python manage.py seed_data

# Start the development server (with WebSocket support via Daphne)
daphne -b 0.0.0.0 -p 8000 attendance_system.asgi:application
# Or for plain HTTP only (no WebSockets):
# python manage.py runserver
```

**Seed credentials:**
| Role    | Username  | Password     |
|---------|-----------|--------------|
| Admin   | admin     | admin@123    |
| Teacher | teacher1  | teacher@123  |

### 3. Frontend Setup

```powershell
cd ..\frontend

npm install
npm run dev
# → Opens at http://localhost:5173
```

### 4. Raspberry Pi Setup

```bash
# On the Raspberry Pi:
cd /home/pi
git clone <repo-url> attendance
cd attendance/hardware

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Edit attendance_client.py:
#   BACKEND_URL = "http://<your-server-ip>:8000"
#   API_KEY     = "<from seed data output>"
#   DEVICE_ID   = "RPi-001"

python attendance_client.py

# (Optional) Install as a systemd service for auto-start:
sudo cp attendance.service /etc/systemd/system/
sudo systemctl enable attendance
sudo systemctl start attendance
```

---

## Project Structure

```
E:\Attendance\
├── backend/
│   ├── attendance_system/        Django project config
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── asgi.py               WebSocket routing
│   ├── apps/
│   │   ├── core/                 Users, Auth, Settings, AuditLog
│   │   ├── students/             Student & Section management
│   │   ├── attendance/           Attendance engine + views
│   │   │   └── engine.py         ★ Core IN/OUT business logic
│   │   ├── hardware/             Device & Registration request APIs
│   │   ├── notifications/        WebSocket consumers + notifications
│   │   └── reports/              PDF / Excel / CSV exports
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── LoginPage.jsx           Homepage + Login
│   │   │   ├── Dashboard.jsx           Admin dashboard + charts
│   │   │   ├── StudentsPage.jsx        Student CRUD + import/export
│   │   │   ├── RegistrationRequestsPage.jsx  Hardware reg requests
│   │   │   ├── LiveAttendancePage.jsx  Real-time attendance monitor
│   │   │   ├── SectionAttendancePage.jsx
│   │   │   ├── StudentAttendancePage.jsx     Individual history + QR
│   │   │   ├── QRAccessPage.jsx        QR code generation
│   │   │   ├── ReportsPage.jsx         Reports + exports
│   │   │   ├── NotificationsPage.jsx
│   │   │   ├── DevicesPage.jsx         Hardware status
│   │   │   ├── SettingsPage.jsx        System settings
│   │   │   └── StudentPortalPage.jsx   Student self-service portal
│   │   ├── components/
│   │   │   ├── layout/                 Sidebar, AppLayout
│   │   │   └── ui/                     Badge, StatCard, DataTable, Spinner
│   │   ├── contexts/AuthContext.jsx
│   │   ├── hooks/useWebSocket.js
│   │   └── lib/api.js
│   └── vite.config.js
└── hardware/
    ├── attendance_client.py      ★ Raspberry Pi main script
    ├── requirements.txt
    └── attendance.service        systemd unit file
```

---

## API Reference

### Hardware APIs (require `X-Device-API-Key` header)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/hardware/device/register/` | First-time device registration |
| POST | `/api/hardware/device/heartbeat/` | Keep-alive (every 30s) |
| POST | `/api/hardware/registration-request/` | Registration button pressed |
| POST | `/api/hardware/fingerprint-enrolled/` | Fingerprint enrollment confirmed |
| POST | `/api/hardware/attendance-scan/` | Fingerprint matched → record attendance |

### Auth APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login/` | Admin/teacher JWT login |
| POST | `/api/auth/token/refresh/` | Refresh access token |
| POST | `/api/auth/student/generate-code/` | Generate 4-digit verification code |
| POST | `/api/auth/student/verify-code/` | Student login with code |
| POST | `/api/auth/student/qr-login/` | QR token login |

### Student APIs (JWT required)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET/POST | `/api/students/` | List / create students |
| PATCH/DELETE | `/api/students/{id}/` | Update / deactivate |
| POST | `/api/students/{id}/regenerate-qr/` | Revoke & regenerate QR |
| POST | `/api/students/bulk-import/` | CSV import |
| GET | `/api/students/export/` | CSV export |

### Attendance APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/attendance/dashboard/` | Today's summary stats |
| GET | `/api/attendance/today/` | Today's records (live) |
| GET | `/api/attendance/` | All records with filters |
| PATCH | `/api/attendance/{id}/correct/` | Teacher correction (audit logged) |
| GET | `/api/attendance/student/{id}/` | Student full history |
| GET | `/api/attendance/section/{id}/` | Section attendance |
| GET | `/api/attendance/trend/` | Daily trend for charts |
| GET | `/api/attendance/my/` | Student's own attendance |
| GET | `/api/reports/attendance/` | Exportable reports (CSV/Excel/PDF) |

### WebSocket Channels

| Path | Description |
|------|-------------|
| `ws://host/ws/notifications/` | Real-time notifications |
| `ws://host/ws/attendance/` | Live attendance updates |

---

## Attendance Rules (IST — Asia/Kolkata)

| Condition | Action |
|-----------|--------|
| First scan ≤ 12:30 PM | Record **IN TIME** |
| First scan after 10:30 AM | Add **Late Comer** remark |
| Scan after 12:30 PM with existing IN | Record **OUT TIME** |
| OUT TIME before 4:00 PM | Add **Half Day** remark |
| Scan after 12:30 PM without IN | Flagged for teacher review |
| No attendance at day close | Auto-marked **Absent** |

All cutoff times are **configurable** from Settings → Attendance Settings.

---

## Features

### Teacher Dashboard
- ✅ Live attendance dashboard with real-time WebSocket updates
- ✅ Stat cards: Total, Present, Absent, Late, Half-Day, Percentage
- ✅ Section-wise attendance table with progress bars
- ✅ 14-day attendance trend chart (area + pie)
- ✅ Live activity feed auto-updating on new scans

### Student Management
- ✅ Full CRUD: add, edit, deactivate students
- ✅ CSV bulk import with error reporting
- ✅ CSV export of all student records
- ✅ Search by name/roll, filter by section
- ✅ Fingerprint status tracking

### Registration Flow
- ✅ Hardware button triggers pending request on dashboard
- ✅ Teacher fills form and completes fingerprint enrollment
- ✅ Idempotent request IDs prevent duplicates
- ✅ Real-time WebSocket notification on button press

### Attendance Engine
- ✅ Automatic IN/OUT determination (12:30 PM cutoff)
- ✅ Late Comer detection (after 10:30 AM)
- ✅ Half Day detection (before 4:00 PM checkout)
- ✅ One attendance record per student per day (enforced at DB level)
- ✅ Idempotency keys prevent duplicate scan processing
- ✅ Teacher correction with full audit trail
- ✅ Auto-generate absence records at day close

### Offline Resilience
- ✅ Raspberry Pi queues events locally on disconnect
- ✅ Automatic replay on reconnect
- ✅ Device heartbeat monitoring (online/offline status)

### Reports
- ✅ Daily, Weekly, Monthly reports
- ✅ Section-wise, Individual Student reports
- ✅ Late Comer, Half Day, Absentee filters
- ✅ Export: **PDF** (ReportLab), **Excel** (openpyxl), **CSV**

### Student Portal
- ✅ Secure 4-digit verification code (5-min expiry, 5 attempts max)
- ✅ QR code login (unique per-student revocable token)
- ✅ Personal attendance history, monthly stats, charts
- ✅ Attendance percentage warning if < 75%
- ✅ Read-only access — cannot modify records

### Security
- ✅ JWT auth with refresh token rotation + blacklist
- ✅ Role-based access: admin, teacher, student
- ✅ Device API key authentication for hardware endpoints
- ✅ Bcrypt password hashing
- ✅ Rate limiting on student login codes
- ✅ Audit log for all sensitive actions
- ✅ QR tokens never expose student PII

---

## Default Ports

| Service | Port |
|---------|------|
| Django (Daphne ASGI) | 8000 |
| React (Vite dev) | 5173 |
| PostgreSQL | 5432 |
| Redis | 6379 |

---

## License

MIT © SOA Smart Attendance System

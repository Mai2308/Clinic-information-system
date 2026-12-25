# Clinic Information System

## 1. Overview & Selected Scope

This Python 3.11, FastAPI, and MySQL course project models two seeded clinical departments: Emergency Department (ED) and Internal Medicine. Its workflows cover patient intake and vitals, appointments, payments and refunds, admissions, prescriptions, room reservations, upload metadata, contact requests, and reports. The sample records are entirely synthetic; use fictional data for any records entered during the demo.

Documents: [problem statement and use cases](PROBLEM_STATEMENT.md), [ERD](docs/ERD.png) ([source](docs/ERD.drawio)), [relational mapping](docs/Mapping.png) ([source](docs/Mapping.drawio)), [data dictionary](DATA_DICTIONARY.md), [reports](REPORTS.md), [test cases](Test_Cases.md), [user guide](USER_GUIDE.md), [presentation](docs/Clinic_Presentation.pptx), and [contributions](CONTRIBUTIONS.md).

## 2. Architecture & Schema

The application uses FastAPI, Jinja2, vanilla JavaScript, and parameterized `%s` SQL through `mysql-connector-python`; it has no ORM. `schema.sql` defines 20 InnoDB tables using `utf8mb4`, with primary, foreign, unique, and check constraints. `seed.sql` supplies synthetic demo data.

Departments own doctors, staff, rooms, and patients. Appointments link doctors and patients to payments and cancellations/refunds; prescriptions link doctors and patients to medication items; room reservations link rooms to optional doctors and patients. The patient portal resolves the logged-in account through the unique `PATIENT.user_id` foreign key and only returns that patient's records.

Writes run in explicit transactions in `db.py`. Room reservations lock the room row, reject `MAINTENANCE` rooms and mismatched room types, then check overlapping time ranges before inserting. Prescription header and item inserts share one transaction; failures call `rollback()` through the transaction context manager.

## 3. Setup & Run (PowerShell + venv)

Use Python 3.11 and MySQL 8.0.16+ (for enforced `CHECK` constraints). From the project directory:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\requirements.txt
Copy-Item .\.env.example .\.env
```

In a MySQL shell as an administrator, create the database and application account. The example account host matches the `.env.example` value `127.0.0.1`; adjust the host if your connection uses a different address.

```sql
CREATE DATABASE IF NOT EXISTS clinic_information
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'clinic_app'@'127.0.0.1' IDENTIFIED BY 'change-me';
GRANT SELECT, INSERT, UPDATE ON clinic_information.* TO 'clinic_app'@'127.0.0.1';
```

Load the schema and demo data from PowerShell. Run these against a new or empty schema because `seed.sql` inserts explicit demo IDs.

```powershell
Get-Content .\schema.sql | mysql -u root -p
Get-Content .\seed.sql | mysql -u root -p
```

Edit `.env` to match the MySQL account and database and choose a long random session signing key:

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=clinic_app
MYSQL_PASSWORD=change-me
MYSQL_DATABASE=clinic_information
SESSION_SECRET_KEY=replace-with-a-random-secret-before-deployment
```

The session cookie is signed, HTTP-only, `SameSite=Lax`, and expires after eight hours. If `SESSION_SECRET_KEY` is unset or still the example placeholder, the server generates a random key at startup; sessions will be invalidated on restart. Set it to a private random value for stable sessions and before use beyond a local synthetic demo. `/docs`, `/api/health`, `/`, patient registration, and the contact form stay public; protected API routes require the login cookie.

Start the server:

```powershell
python -m uvicorn app:app --reload
```

Verify the interactive API at <http://127.0.0.1:8000/docs>, sign in at <http://127.0.0.1:8000/login>, and open reports at <http://127.0.0.1:8000/reports>. The login page lists synthetic seed accounts. Their shared demo-only password is `ClinicDemo2026!`. For an existing seeded database, execute only the `USER_ACCOUNT` insert/upsert block from the updated `seed.sql`; do not rerun the full seed script on populated tables.

If your database was created before `DOCTOR.user_id` was added, run this once so that doctors can write prescriptions and reserve rooms:

```sql
ALTER TABLE DOCTOR
  ADD COLUMN user_id INT NULL UNIQUE,
  ADD CONSTRAINT fk_doctor_user FOREIGN KEY (user_id)
    REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL;
UPDATE DOCTOR SET user_id = (SELECT user_id FROM USER_ACCOUNT WHERE username = 'doctor.demo')
WHERE ssn = 'DOC-1001';
```

## 4. Endpoints Summary

| Method | Route | Purpose / parameters |
|---|---|---|
| GET | `/` | Home page |
| GET | `/login` | Login page; lists synthetic demo credentials |
| POST | `/login` | Authenticate with `USER_ACCOUNT.username` or email and password |
| GET | `/logout` | Clear the signed session cookie |
| GET | `/register` | Patient sign-up page; public |
| POST | `/api/register` | Create a `PATIENT` account with a new patient record in one transaction; public |
| GET | `/accounts/new` | Page to create an account for any role; admin |
| POST | `/api/accounts` | Create an account; doctor and patient accounts link to an existing record; admin |
| GET | `/appointments` | Book, record payments and cancel; doctors can only book; staff/admin/doctor |
| GET | `/api/appointments` | Latest 200 appointments with the doctor and patient lists; staff/admin/doctor |
| GET | `/contact` | Contact form; staff/admin also see the received messages; public |
| GET | `/patients/new` | Patient intake page; staff/admin |
| GET | `/reservations` | Room reservation page; doctor/admin |
| GET | `/prescriptions/new` | Prescription page; doctor/admin |
| GET | `/patient` | Patient portal; signed-in patient only |
| GET | `/reports` | Reports HTML shell; staff/admin/doctor; results come from `/api/reports/data` |
| GET | `/static/{path}` | Local static assets, including the dashboard stylesheet |
| GET | `/api/health` | Application health response |
| POST | `/api/patients` | Create patient, initial vitals, and optional admission; staff/admin |
| POST | `/api/appointments` | Book appointment and upsert doctor/patient treatment; doctor/staff/admin |
| GET | `/api/patient/portal` | Own patient profile, appointments, doctors, and prescription items; patient |
| POST | `/api/patient/appointments` | Book for the linked patient at the fixed $75 synthetic demo fee; patient |
| POST | `/api/patient/appointments/{appointment_id}/cancel` | Cancel own appointment without automatic refund; patient |
| POST | `/api/patient/appointments/{appointment_id}/refund-request` | Request a pending refund for a cancelled appointment with a paid payment; patient |
| POST | `/api/appointments/{appointment_id}/payments` | Record a payment equal to the fee, once per appointment; staff/admin |
| POST | `/api/appointments/{appointment_id}/cancel` | Cancel appointment and create refunds for paid payments; staff/admin |
| POST | `/api/prescriptions` | Create prescription and item rows atomically; doctor/admin |
| POST | `/api/room-reservations` | Reserve a room for a time range; doctor/admin |
| POST | `/api/uploads` | Save uploaded-file metadata; staff/admin |
| POST | `/api/contact-requests` | Create contact request; public |
| GET | `/api/reports/appointments` | Appointment report; optional `department_id`; staff/admin/doctor |
| GET | `/api/reports/unpaid-appointments` | Unpaid/pending report; optional `department_id`; staff/admin/doctor |
| GET | `/api/reports/department-kpis` | Department KPIs; optional `department_id`; staff/admin/doctor |
| GET | `/api/reports/top-medications` | Top medications; optional `department_id`; staff/admin/doctor |
| GET | `/api/reports/data` | Combined seven-section reports; optional `department_id`; staff/admin/doctor |
| GET | `/docs` | FastAPI interactive API documentation |

Protected JSON routes return HTTP 401 when no valid session cookie is supplied and HTTP 403 when the logged-in role is not allowed. Patient booking always uses the patient's linked `patient_no`, a $75.00 demo fee, and the existing doctor-overlap check. Patients cancel their own appointments and may then request a refund if a paid payment exists; this creates a `PENDING` refund, while existing staff/admin cancellation continues to record its paid-payment refunds as `PROCESSED`. The appointment and unpaid-appointment sections use the calendar-date window `DATE_SUB(CURDATE(), INTERVAL 30 DAY)` through (but not including) `DATE_ADD(CURDATE(), INTERVAL 1 DAY)`. Department KPIs and medication counts are all-time unless filtered by `department_id`; KPI revenue subtracts only `PROCESSED` refunds. The application currently defines no PUT or DELETE routes.

## 5. Verification & Edge Cases

**Happy path — patient intake and appointment booking** (uses seeded doctor `1` and department `1`; the patient number is returned by intake):

```powershell
$base = 'http://127.0.0.1:8000'
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest -Method Post -Uri "$base/login" -WebSession $session `
  -Body @{ username = 'staff.demo'; password = 'ClinicDemo2026!' } `
  -UseBasicParsing | Out-Null
$tag = [guid]::NewGuid().ToString('N').Substring(0, 24)
$patientBody = @{
  ssn = "DEMO-$tag"; name = 'Demo Patient'; birth_date = '1995-05-10'
  sex = 'X'; department_id = 1
  vitals = @{ temperature = 37.0; heart_rate = 76; systolic = 120; diastolic = 80 }
} | ConvertTo-Json -Depth 4
$patient = Invoke-RestMethod -Method Post -Uri "$base/api/patients" `
  -ContentType 'application/json' -Body $patientBody -WebSession $session
$when = (Get-Date).AddDays(10).ToString('yyyy-MM-ddTHH:mm:ss')
$appointmentBody = @{
  scheduled_at = $when; fee = 75; reason = 'Demo follow-up'
  doctor_id = 1; patient_no = $patient.patient_no; hours_per_week = 1
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/appointments" `
  -ContentType 'application/json' -Body $appointmentBody -WebSession $session
```

**Room overlap —** create a reservation, then repeat the same request. On the seeded database, room `1` is an `EXAM` room; the second request should return HTTP 409.

```powershell
$base = 'http://127.0.0.1:8000'
$doctorSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest -Method Post -Uri "$base/login" -WebSession $doctorSession `
  -Body @{ username = 'doctor.demo'; password = 'ClinicDemo2026!' } `
  -UseBasicParsing | Out-Null
$start = (Get-Date).AddDays(10)
$roomBody = @{
  start_datetime = $start.ToString('yyyy-MM-ddTHH:mm:ss')
  end_datetime = $start.AddHours(1).ToString('yyyy-MM-ddTHH:mm:ss')
  purpose = 'README overlap check'; room_type_needed = 'EXAM'
  room_id = 1; doctor_id = 1; patient_no = 1
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/room-reservations" `
  -ContentType 'application/json' -Body $roomBody -WebSession $doctorSession
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/room-reservations" `
    -ContentType 'application/json' -Body $roomBody -WebSession $doctorSession
  throw 'Expected overlapping reservation to fail.'
} catch {
  if ($null -eq $_.Exception.Response) { throw }
  $status = [int]$_.Exception.Response.StatusCode
  "Overlap response: HTTP $status"
  if ($status -ne 409) { throw "Expected 409; received $status." }
}
```

The successful reservation remains in the database. A room marked `MAINTENANCE` or a non-matching `room_type_needed` is also rejected with 409.

**Prescription rollback —** the invalid medication ID should cause HTTP 409 and roll back the header as well as the item:

```powershell
$base = 'http://127.0.0.1:8000'
$doctorSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest -Method Post -Uri "$base/login" -WebSession $doctorSession `
  -Body @{ username = 'doctor.demo'; password = 'ClinicDemo2026!' } `
  -UseBasicParsing | Out-Null
$marker = 'rollback-' + [guid]::NewGuid().ToString('N')
$badPrescription = @{
  doctor_id = 1; patient_no = 1; notes = $marker
  items = @(@{
    dose = '1 tablet'; frequency_per_day = 1
    start_date = (Get-Date).ToString('yyyy-MM-dd')
    medication_id = 2147483647
  })
} | ConvertTo-Json -Depth 5
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/prescriptions" `
    -ContentType 'application/json' -Body $badPrescription -WebSession $doctorSession
  throw 'Expected invalid medication reference to fail.'
} catch {
  if ($null -eq $_.Exception.Response) { throw }
  $status = [int]$_.Exception.Response.StatusCode
  "Prescription response: HTTP $status; SQL check marker: $marker"
  if ($status -ne 409) { throw "Expected 409; received $status." }
}
```

Paste the printed marker into this SQL check; both counts should be zero:

```sql
SELECT COUNT(DISTINCT p.prescription_id) AS prescription_rows,
       COUNT(pi.prescription_id) AS prescription_item_rows
FROM PRESCRIPTION p
LEFT JOIN PRESCRIPTION_ITEM pi ON pi.prescription_id = p.prescription_id
WHERE p.notes = 'PASTE_MARKER_HERE';
```

**Report filtering —** compare the combined JSON report for all departments and each seeded department:

```powershell
$base = 'http://127.0.0.1:8000'
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest -Method Post -Uri "$base/login" -WebSession $session `
  -Body @{ username = 'staff.demo'; password = 'ClinicDemo2026!' } `
  -UseBasicParsing | Out-Null
$all = Invoke-RestMethod "$base/api/reports/data" -WebSession $session
$ed = Invoke-RestMethod "$base/api/reports/data?department_id=1" -WebSession $session
$medicine = Invoke-RestMethod "$base/api/reports/data?department_id=2" -WebSession $session
$ed.department_kpis
$ed.top_medications
$medicine.department_kpis
$medicine.top_medications
```

Use the same `-WebSession $session` option for protected workflow API checks. For example, log in as `doctor.demo` to call prescription/reservation APIs; as `staff.demo` for patient intake, payments, cancellations, uploads, and reports. Roles are enforced by the server, not only hidden navigation links.

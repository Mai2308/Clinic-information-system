# Clinic Information System

## 1. Overview & Selected Scope

This Python 3.11, FastAPI, and MySQL course project models two seeded clinical departments: Emergency Department (ED) and Internal Medicine. Its workflows cover patient intake and vitals, appointments, payments and refunds, admissions, prescriptions, room reservations, upload metadata, contact requests, and reports. The sample records are entirely synthetic; use fictional data for any records entered during the demo.

## 2. Architecture & Schema

The application uses FastAPI, Jinja2, vanilla JavaScript, and parameterized `%s` SQL through `mysql-connector-python`; it has no ORM. `schema.sql` defines 20 InnoDB tables using `utf8mb4`, with primary, foreign, unique, and check constraints. `seed.sql` supplies synthetic demo data.

Departments own doctors, staff, rooms, and patients. Appointments link doctors and patients to payments and cancellations/refunds; prescriptions link doctors and patients to medication items; room reservations link rooms to optional doctors and patients.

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

Edit `.env` to match the MySQL account and database:

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=clinic_app
MYSQL_PASSWORD=change-me
MYSQL_DATABASE=clinic_information
```

Start the server:

```powershell
uvicorn app:app --reload
```

Verify the interactive API at <http://127.0.0.1:8000/docs> and the reports page at <http://127.0.0.1:8000/reports>.

## 4. Endpoints Summary

| Method | Route | Purpose / parameters |
|---|---|---|
| GET | `/` | Home page |
| GET | `/reports` | Reports HTML shell; interactive results come from `/api/reports/data` |
| GET | `/static/{path}` | Local static assets, including the dashboard stylesheet |
| GET | `/api/health` | Application health response |
| POST | `/api/patients` | Create patient, initial vitals, and optional admission |
| POST | `/api/appointments` | Book appointment and upsert doctor/patient treatment |
| POST | `/api/appointments/{appointment_id}/payments` | Record a payment |
| POST | `/api/appointments/{appointment_id}/cancel` | Cancel appointment and create refunds for paid payments |
| POST | `/api/prescriptions` | Create prescription and item rows atomically |
| POST | `/api/room-reservations` | Reserve a room for a time range |
| POST | `/api/uploads` | Save uploaded-file metadata |
| POST | `/api/contact-requests` | Create contact request |
| GET | `/api/reports/appointments` | Appointment report; optional `department_id` |
| GET | `/api/reports/unpaid-appointments` | Unpaid/pending report; optional `department_id` |
| GET | `/api/reports/department-kpis` | Department KPIs; optional `department_id` |
| GET | `/api/reports/top-medications` | Top medications; optional `department_id` |
| GET | `/api/reports/data` | Combined reports; optional `department_id` filters all four sections |
| GET | `/docs` | FastAPI interactive API documentation |

The appointment and unpaid-appointment sections use the calendar-date window `DATE_SUB(CURDATE(), INTERVAL 30 DAY)` through (but not including) `DATE_ADD(CURDATE(), INTERVAL 1 DAY)`. Department KPIs and medication counts are all-time unless filtered by `department_id`. The application currently defines no PUT or DELETE routes.

## 5. Verification & Edge Cases

**Happy path — patient intake and appointment booking** (uses seeded doctor `1` and department `1`; the patient number is returned by intake):

```powershell
$base = 'http://127.0.0.1:8000'
$tag = [guid]::NewGuid().ToString('N').Substring(0, 24)
$patientBody = @{
  ssn = "DEMO-$tag"; name = 'Demo Patient'; birth_date = '1995-05-10'
  sex = 'X'; department_id = 1
  vitals = @{ temperature = 37.0; heart_rate = 76; systolic = 120; diastolic = 80 }
} | ConvertTo-Json -Depth 4
$patient = Invoke-RestMethod -Method Post -Uri "$base/api/patients" `
  -ContentType 'application/json' -Body $patientBody
$when = (Get-Date).AddDays(10).ToString('yyyy-MM-ddTHH:mm:ss')
$appointmentBody = @{
  scheduled_at = $when; fee = 75; reason = 'Demo follow-up'
  doctor_id = 1; patient_no = $patient.patient_no; hours_per_week = 1
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/appointments" `
  -ContentType 'application/json' -Body $appointmentBody
```

**Room overlap —** create a reservation, then repeat the same request. On the seeded database, room `1` is an `EXAM` room; the second request should return HTTP 409.

```powershell
$start = (Get-Date).AddDays(10)
$roomBody = @{
  start_datetime = $start.ToString('yyyy-MM-ddTHH:mm:ss')
  end_datetime = $start.AddHours(1).ToString('yyyy-MM-ddTHH:mm:ss')
  purpose = 'README overlap check'; room_type_needed = 'EXAM'
  room_id = 1; doctor_id = 1; patient_no = 1
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$base/api/room-reservations" `
  -ContentType 'application/json' -Body $roomBody
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/room-reservations" `
    -ContentType 'application/json' -Body $roomBody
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
    -ContentType 'application/json' -Body $badPrescription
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
$all = Invoke-RestMethod "$base/api/reports/data"
$ed = Invoke-RestMethod "$base/api/reports/data?department_id=1"
$medicine = Invoke-RestMethod "$base/api/reports/data?department_id=2"
$ed.department_kpis
$ed.top_medications
$medicine.department_kpis
$medicine.top_medications
```

# SQL Reports

`GET /api/reports/data` returns seven read-only report sections and requires an authenticated `ADMIN`, `STAFF`, or `DOCTOR` session. An optional positive `department_id` filters each section. Queries use parameterized `%s` values; no report SQL interpolates user input.

| Response key | Joins and aggregation | Time scope |
|---|---|---|
| `appointments` | `APPOINTMENT` joins `PATIENT`, `DOCTOR`, and `DEPARTMENT`, with `PAYMENT` left-joined for payment details. | Last 30 calendar days: `DATE_SUB(CURDATE(), INTERVAL 30 DAY)` through, but excluding, `DATE_ADD(CURDATE(), INTERVAL 1 DAY)`. |
| `unpaid_appointments` | Joins appointments, patients, doctors, and departments; uses `NOT EXISTS` to identify appointments without a `PAID` payment, and excludes cancelled appointments. | Same 30-day calendar-date window. |
| `department_patients` | Joins `PATIENT` directly to `DEPARTMENT` by `PATIENT.department_id`; a pre-aggregated `ADMISSION` subquery supplies each patient's latest admission date in that same department. | All-time patient roster, optionally one department. |
| `department_kpis` | Counts total and cancelled appointments; sums paid payments and processed refunds in separate pre-aggregations to avoid join fan-out; derives net revenue. Pending refund requests are not subtracted from revenue. | All-time, optionally one department. |
| `top_medications` | Joins `PRESCRIPTION_ITEM`, `MEDICATION`, `PRESCRIPTION`, and `DOCTOR`; groups by medication and reports line count, daily doses, and distinct patients; requires `COUNT(*) >= 2`. | All-time, optionally scoped through the prescribing doctor's department. |
| `doctor_patient_activity` | Joins `TREATS`, `DOCTOR`, `PATIENT`, and `DEPARTMENT`; groups by doctor and department, counting distinct patients and summing `hours_per_week`. | All-time, optionally one department. |
| `room_allocation` | Starts from `DEPARTMENT` and left-joins separately pre-aggregated `ROOM` counts (rooms, plus beds in rooms that are not under maintenance as `total_beds`) and `ADMISSION` status counts, avoiding room/admission fan-out. A room counts as reserved while a `ROOM_RESERVATION` window covers `NOW()`. Admitted patients are split into `admitted_in_rooms` (with `ADMISSION.room_id`) and `unassigned_admitted` (without), so `admitted_in_rooms + unassigned_admitted = admitted_count`. | All-time, optionally one department. |

Room statuses are `AVAILABLE`, `RESERVED`, and `MAINTENANCE`; admission statuses are `ADMITTED`, `DISCHARGED`, and `TRANSFERRED`, as constrained by `schema.sql`.

### Patient report definition

The report attributes each patient using the single, non-null `PATIENT.department_id`; it does not infer department membership from appointments or treatments. Therefore each `patient_no` appears at most once and belongs to one department in this report. A patient's latest admission is `MAX(ADMISSION.admission_date)` for rows matching both that patient and assigned department; it is `NULL` if there is no such admission. Even if admission records exist in other departments, they do not create additional patient rows here.

## PowerShell verification

```powershell
$base = 'http://127.0.0.1:8000'
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
Invoke-WebRequest -Method Post -Uri "$base/login" -WebSession $session `
  -Body @{ username = 'staff.demo'; password = 'ClinicDemo2026!' } `
  -UseBasicParsing | Out-Null
$all = Invoke-RestMethod -Uri "$base/api/reports/data" -WebSession $session
$department1 = Invoke-RestMethod -Uri "$base/api/reports/data?department_id=1" -WebSession $session

$all.department_patients | Format-Table patient_no, name, department_id, department_name, current_status, latest_admission_at
$all.doctor_patient_activity | Format-Table department_id, doctor_name, patient_count, total_hours_per_week
$all.room_allocation | Format-Table department_id, total_rooms, available_rooms, reserved_rooms, maintenance_rooms, total_admissions

if (-not ($all.PSObject.Properties.Name -contains 'department_patients') -or
    -not ($all.PSObject.Properties.Name -contains 'doctor_patient_activity') -or
    -not ($all.PSObject.Properties.Name -contains 'room_allocation')) {
  throw 'The combined report response is missing a new report section.'
}
if (@($department1.department_patients | Where-Object { $_.department_id -ne 1 }).Count -gt 0 -or
    @($department1.doctor_patient_activity | Where-Object { $_.department_id -ne 1 }).Count -gt 0 -or
    @($department1.room_allocation | Where-Object { $_.department_id -ne 1 }).Count -gt 0) {
  throw 'A department 1 report row has an unexpected department_id.'
}

'All-departments and department 1 reports include both new sections.'
```

# Clinic Information System — Test Cases

This document captures the submission-ready test cases for the **Clinic Information System** (`FastAPI` + `mysql-connector-python` + MySQL `clinic_information`), covering happy paths, conflict handling, ACID rollbacks, edge cases, and report filtering.

## Test Matrix

| TC-ID | Scenario / Objective | Endpoint / Tool | Key Synthetic Inputs | Expected Result | Verification / Evidence | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | **Happy Path — Room reservation** | `POST /api/room-reservations` | `room_id=2`, `doctor_id=2`, `patient_no=2`, `room_type_needed="CONSULT"`, future non-overlapping window | **HTTP 200/201**; creates row in `ROOM_RESERVATION`, locks room row, updates status to `RESERVED` | JSON response with reservation ID + `SELECT` on `ROOM_RESERVATION` | Verified (Baseline) |
| **TC-02** | **Conflict — Overlapping room reservation** | `POST /api/room-reservations` | Same `room_id=2` and overlapping time window as `TC-01` | **HTTP 409 Conflict**; rejects booking with no new row in `ROOM_RESERVATION` | HTTP `409` in PowerShell + unchanged reservation row count | Verified |
| **TC-03** | **Validation — Reject `MAINTENANCE` room** | `POST /api/room-reservations` | Room with `ROOM.status = 'MAINTENANCE'` + valid time window | **HTTP 409** with a clear rejection message and transaction rollback | `reserve_room` locks and reads the room, rejects `MAINTENANCE`; shared transaction rolls back raised errors | Verified |
| **TC-04** | **Validation — Room type mismatch** | `POST /api/room-reservations` | `room_id` whose type differs from `room_type_needed` | **HTTP 409** with a clear rejection message and transaction rollback | Case-insensitive trimmed type comparison occurs inside the room transaction; raised error rolls back | Verified |
| **TC-05** | **Happy Path — Create prescription** | `POST /api/prescriptions` | `doctor_id`, `patient_no`, `notes`, and `items` with valid `medication_id`, dose, and dates | **HTTP 200/201**; commits header in `PRESCRIPTION` and lines in `PRESCRIPTION_ITEM` atomically | Returned `prescription_id` + matching row counts across both tables | Ready to capture |
| **TC-06** | **ACID Rollback — Invalid medication FK** | `POST /api/prescriptions` | `doctor_id=1`, `patient_no=1`, `notes="rollback-check-..."`, `medication_id=2147483647` | **HTTP 409** + full `rollback()`; zero rows saved in `PRESCRIPTION` or `PRESCRIPTION_ITEM` | HTTP `409` + SQL `COUNT` query returns `0` and `0` for the marker | Verified |
| **TC-07** | **Reporting — All departments report** | `GET /api/reports/data` | No `department_id` parameter | **HTTP 200**; returns `appointments` and `unpaid_appointments` (30-day calendar window) plus `department_kpis` and `top_medications` | JSON schema check + totals consistency check | Verified |
| **TC-08** | **Reporting — Department filter** | `GET /api/reports/data?department_id=1` and `?department_id=2` | `department_id=1`, then `department_id=2` | **HTTP 200**; all four sections are scoped to the selected department | Captured PowerShell output below: each requested department has one matching KPI row; no appointment/KPI rows belong to another department | Verified |
| **TC-09** | **Edge Case — Adjacent time slots** | `POST /api/room-reservations` | Reservation starting at the exact `end_datetime` of an existing reservation for the same room | Allows booking (`existing.start < end AND existing.end > start`) without a false `409` | Second request succeeds + both intervals present in `ROOM_RESERVATION` | Ready to capture |


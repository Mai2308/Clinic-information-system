"""FastAPI entry point for the clinic information system."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional

import mysql.connector
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

import queries

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app = FastAPI(title="Emergency Department / Clinic Information System", version="1.0.0")
app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)


class VitalsInput(BaseModel):
    temperature: Decimal = Field(gt=0, le=50)
    heart_rate: int = Field(gt=0, le=300)
    systolic: int = Field(gt=0, le=400)
    diastolic: int = Field(gt=0, le=300)
    recorded_by: Optional[int] = None
    recorded_at: Optional[datetime] = None


class AdmissionInput(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    admission_date: Optional[datetime] = None


class PatientInput(BaseModel):
    ssn: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=150)
    birth_date: date
    sex: str = Field(min_length=1, max_length=20)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = None
    current_status: str = "ACTIVE"
    medical_history: Optional[str] = None
    emerg_contact: Optional[str] = Field(default=None, max_length=255)
    department_id: int
    user_id: Optional[int] = None
    vitals: VitalsInput
    admission: Optional[AdmissionInput] = None


class AppointmentInput(BaseModel):
    scheduled_at: datetime
    fee: Decimal = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)
    doctor_id: int
    patient_no: int
    hours_per_week: Decimal = Field(default=0, ge=0)


class PaymentInput(BaseModel):
    method: str = Field(min_length=1, max_length=30)
    status: str = Field(default="PAID", pattern="^(PENDING|PAID|FAILED)$")
    amount: Decimal = Field(gt=0)
    appointment_id: int


class CancellationInput(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class PrescriptionItemInput(BaseModel):
    dose: str = Field(min_length=1, max_length=100)
    frequency_per_day: int = Field(gt=0, le=24)
    start_date: date
    end_date: Optional[date] = None
    medication_id: int


class PrescriptionInput(BaseModel):
    prescription_date: Optional[date] = None
    notes: Optional[str] = None
    doctor_id: int
    patient_no: int
    items: List[PrescriptionItemInput] = Field(min_length=1)


class ReservationInput(BaseModel):
    start_datetime: datetime
    end_datetime: datetime
    purpose: str = Field(min_length=1, max_length=500)
    room_type_needed: Optional[str] = Field(default=None, max_length=50)
    room_id: int
    doctor_id: Optional[int] = None
    patient_no: Optional[int] = None


class UploadInput(BaseModel):
    file_path: str = Field(min_length=1, max_length=500)
    description: Optional[str] = None
    file_type: str = Field(min_length=1, max_length=100)
    file_name: str = Field(min_length=1, max_length=255)
    size_kb: Decimal = Field(ge=0)
    user_id: int
    uploaded_at: Optional[datetime] = None


class ContactInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1)
    handled_by: Optional[int] = None
    handled_by_user_id: Optional[int] = None
    submitted_at: Optional[datetime] = None


@app.exception_handler(mysql.connector.Error)
async def mysql_error_handler(request: Request, exc: mysql.connector.Error):
    if isinstance(exc, mysql.connector.IntegrityError):
        status = 409
        detail = f"Database constraint failed: {exc.msg}"
    else:
        status = 503
        detail = f"Database operation failed: {exc.msg}"
    return JSONResponse(status_code=status, content={"detail": detail})


def execute_operation(operation, *args):
    try:
        return operation(*args)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(
        request=request, name="index.html", context={"title": "Clinic Information System"}
    )


@app.get("/reports", response_class=HTMLResponse)
def reports_page(request: Request):
    """HTML shell; report filtering is handled by /api/reports/data."""
    return templates.TemplateResponse(
        request=request, name="reports.html", context={"title": "Reports"}
    )


@app.get("/patients/new", response_class=HTMLResponse)
def patient_intake_page(request: Request):
    return templates.TemplateResponse(
        request=request, name="patient_intake.html", context={"title": "Patient intake"}
    )


@app.get("/reservations", response_class=HTMLResponse)
def room_reservation_page(request: Request):
    return templates.TemplateResponse(
        request=request, name="room_reservation.html", context={"title": "Room reservation"}
    )


@app.get("/prescriptions/new", response_class=HTMLResponse)
def prescription_page(request: Request):
    return templates.TemplateResponse(
        request=request, name="prescription.html", context={"title": "Prescription entry"}
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "database": "configured"}


@app.post("/api/patients", status_code=201)
def intake(data: PatientInput):
    return execute_operation(queries.create_patient, data)


@app.post("/api/appointments", status_code=201)
def booking(data: AppointmentInput):
    return execute_operation(queries.book_appointment, data)


@app.post("/api/appointments/{appointment_id}/payments", status_code=201)
def payment(appointment_id: int, data: PaymentInput):
    if data.appointment_id != appointment_id:
        raise HTTPException(status_code=422, detail="Path and body appointment_id must match.")
    return execute_operation(queries.record_payment, data)


@app.post("/api/appointments/{appointment_id}/cancel", status_code=201)
def cancellation(appointment_id: int, data: CancellationInput):
    return execute_operation(queries.cancel_appointment, appointment_id, data.reason)


@app.post("/api/prescriptions", status_code=201)
def prescription(data: PrescriptionInput):
    return execute_operation(queries.create_prescription, data)


@app.post("/api/room-reservations", status_code=201)
def room_reservation(data: ReservationInput):
    return execute_operation(queries.reserve_room, data)


@app.post("/api/uploads", status_code=201)
def upload(data: UploadInput):
    return execute_operation(queries.save_upload, data)


@app.post("/api/contact-requests", status_code=201)
def contact_request(data: ContactInput):
    return execute_operation(queries.create_contact_request, data)


@app.get("/api/reports/appointments")
def appointments_report(department_id: Optional[int] = Query(default=None, gt=0)):
    return jsonable_encoder(queries.appointment_report(department_id))


@app.get("/api/reports/unpaid-appointments")
def unpaid_report(department_id: Optional[int] = Query(default=None, gt=0)):
    return jsonable_encoder(queries.unpaid_appointment_report(department_id))


@app.get("/api/reports/department-kpis")
def kpis_report(department_id: Optional[int] = Query(default=None, gt=0)):
    return jsonable_encoder(queries.department_kpis(department_id))


@app.get("/api/reports/top-medications")
def medication_report(department_id: Optional[int] = Query(default=None, gt=0)):
    return jsonable_encoder(queries.top_medications(department_id))


@app.get("/api/reports/data")
def reports_data(department_id: Optional[int] = Query(default=None, gt=0)):
    try:
        return jsonable_encoder({
            "appointments": queries.appointment_report(department_id),
            "unpaid_appointments": queries.unpaid_appointment_report(department_id),
            "department_patients": queries.department_patient_report(department_id),
            "department_kpis": queries.department_kpis(department_id),
            "top_medications": queries.top_medications(department_id),
            "doctor_patient_activity": queries.doctor_patient_activity(department_id),
            "room_allocation": queries.room_allocation(department_id),
        })
    except mysql.connector.Error as exc:
        raise HTTPException(status_code=503, detail=f"Database operation failed: {exc.msg}") from exc

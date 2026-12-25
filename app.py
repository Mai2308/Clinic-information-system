"""FastAPI entry point for the clinic information system."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qs, urlencode

import mysql.connector
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from mysql.connector import errorcode
from pydantic import BaseModel, Field

from auth import (
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    create_session_token,
    hash_password,
    read_session_token,
    verify_password,
)
import queries

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app = FastAPI(title="Emergency Department / Clinic Information System", version="1.0.0")
app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)


@app.middleware("http")
async def load_current_user(request: Request, call_next):
    request.state.current_user = read_session_token(
        request.cookies.get(SESSION_COOKIE, "")
    )
    return await call_next(request)


def require_roles(*roles):
    def role_dependency(request: Request):
        user = request.state.current_user
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Login required. Use the /login page and retry with its session cookie.",
            )
        if user["role"] not in roles:
            raise HTTPException(
                status_code=403,
                detail=f"This action requires one of these roles: {', '.join(roles)}.",
            )
        return user

    return role_dependency


def html_access(request, *roles):
    user = request.state.current_user
    if user is None:
        destination = request.url.path
        if request.url.query:
            destination += "?" + request.url.query
        login_url = "/login?" + urlencode({"next": destination})
        return RedirectResponse(login_url, status_code=303)
    if user["role"] not in roles:
        raise HTTPException(
            status_code=403,
            detail=f"This page requires one of these roles: {', '.join(roles)}.",
        )
    return None


def template_response(request, name, title, **context):
    return templates.TemplateResponse(
        request=request,
        name=name,
        context={"title": title, "current_user": request.state.current_user, **context},
    )


def safe_next_path(value):
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/"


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
    room_id: Optional[int] = None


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
    hours_per_week: Optional[Decimal] = Field(default=None, ge=0)


class PatientAppointmentInput(BaseModel):
    scheduled_at: datetime
    reason: str = Field(min_length=1, max_length=500)
    doctor_id: int = Field(gt=0)


class PatientCancellationInput(BaseModel):
    reason: str = Field(
        default="Cancelled by patient through the patient portal",
        min_length=1,
        max_length=500,
    )


class PaymentInput(BaseModel):
    method: str = Field(pattern="^(CASH|CARD|INSURANCE)$")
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


class AccountInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    username: str = Field(min_length=3, max_length=80, pattern=r"^[A-Za-z0-9._-]+$")
    email: str = Field(max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class RegistrationInput(AccountInput):
    ssn: str = Field(min_length=1, max_length=32)
    birth_date: date
    sex: str = Field(pattern="^(F|M|X)$")
    phone: Optional[str] = Field(default=None, max_length=32)
    department_id: int


class StaffAccountInput(AccountInput):
    role: str = Field(pattern="^(ADMIN|DOCTOR|STAFF|PATIENT)$")
    record_id: Optional[int] = None


def database_error_detail(exc):
    if exc.errno in (errorcode.ER_BAD_FIELD_ERROR, errorcode.ER_NO_SUCH_TABLE):
        return f"The database is out of date ({exc.msg}). Run upgrade.sql once; see the README."
    return f"Database operation failed: {exc.msg}"


@app.exception_handler(mysql.connector.Error)
async def mysql_error_handler(request: Request, exc: mysql.connector.Error):
    if isinstance(exc, mysql.connector.IntegrityError):
        status = 409
        detail = f"Database constraint failed: {exc.msg}"
    else:
        status = 503
        detail = database_error_detail(exc)
    return JSONResponse(status_code=status, content={"detail": detail})


def execute_operation(operation, *args):
    try:
        return operation(*args)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if (
        request.state.current_user
        and request.state.current_user["role"] == "PATIENT"
    ):
        return RedirectResponse("/patient", status_code=303)
    return template_response(request, "index.html", "Clinic Information System")


@app.get("/reports", response_class=HTMLResponse)
def reports_page(request: Request):
    """HTML shell; report filtering is handled by /api/reports/data."""
    access = html_access(request, "ADMIN", "STAFF", "DOCTOR")
    if access:
        return access
    return template_response(request, "reports.html", "Reports")


@app.get("/patient", response_class=HTMLResponse)
def patient_portal_page(request: Request):
    access = html_access(request, "PATIENT")
    if access:
        return access
    return template_response(request, "patient_portal.html", "Patient portal")


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: Optional[str] = None):
    return template_response(
        request,
        "login.html",
        "Sign in",
        next_path=safe_next_path(next),
        error=None,
    )


@app.post("/login", response_class=HTMLResponse)
async def login(request: Request):
    fields = parse_qs((await request.body()).decode("utf-8", errors="replace"))
    identifier = fields.get("username", [""])[0].strip()
    password = fields.get("password", [""])[0]
    next_path = safe_next_path(fields.get("next", ["/"])[0])
    account = queries.user_for_login(identifier) if identifier else None
    if not account or not verify_password(password, account["password_hash"]):
        response = template_response(
            request,
            "login.html",
            "Sign in",
            next_path=next_path,
            error="Invalid username/email or password.",
        )
        response.status_code = 401
        return response

    response = RedirectResponse(next_path, status_code=303)
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(account),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/",
    )
    return response


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return template_response(
        request, "register.html", "Create account", departments=queries.departments()
    )


@app.post("/api/register", status_code=201)
def register(data: RegistrationInput):
    return execute_operation(
        queries.register_patient, data, hash_password(data.password)
    )


@app.get("/accounts/new", response_class=HTMLResponse)
def account_page(request: Request):
    access = html_access(request, "ADMIN")
    if access:
        return access
    return template_response(
        request, "account.html", "Create user account", options=queries.account_options()
    )


@app.post("/api/accounts", status_code=201)
def create_account(data: StaffAccountInput, user=Depends(require_roles("ADMIN"))):
    return execute_operation(
        queries.create_account, data, hash_password(data.password)
    )


@app.get("/appointments", response_class=HTMLResponse)
def appointments_page(request: Request):
    access = html_access(request, "ADMIN", "STAFF", "DOCTOR")
    if access:
        return access
    return template_response(request, "appointments.html", "Appointments")


@app.get("/api/appointments")
def appointment_desk(user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR"))):
    return jsonable_encoder(queries.appointment_desk())


@app.get("/contact", response_class=HTMLResponse)
def contact_page(request: Request):
    user = request.state.current_user
    messages = (
        queries.contact_requests()
        if user and user["role"] in ("ADMIN", "STAFF")
        else None
    )
    return template_response(request, "contact.html", "Contact us", messages=messages)


@app.get("/logout")
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return response


@app.get("/patients/new", response_class=HTMLResponse)
def patient_intake_page(request: Request):
    access = html_access(request, "ADMIN", "STAFF")
    if access:
        return access
    return template_response(request, "patient_intake.html", "Patient intake")


@app.get("/reservations", response_class=HTMLResponse)
def room_reservation_page(request: Request):
    access = html_access(request, "ADMIN", "DOCTOR")
    if access:
        return access
    return template_response(request, "room_reservation.html", "Room reservation")


@app.get("/prescriptions/new", response_class=HTMLResponse)
def prescription_page(request: Request):
    access = html_access(request, "ADMIN", "DOCTOR")
    if access:
        return access
    return template_response(request, "prescription.html", "Prescription entry")


@app.get("/api/health")
def health():
    return {"status": "ok", "database": "configured"}


@app.post("/api/patients", status_code=201)
def intake(data: PatientInput, user=Depends(require_roles("ADMIN", "STAFF"))):
    return execute_operation(queries.create_patient, data)


@app.post("/api/appointments", status_code=201)
def booking(data: AppointmentInput, user=Depends(require_roles("ADMIN", "STAFF"))):
    return execute_operation(queries.book_appointment, data)


@app.get("/api/patient/portal")
def patient_portal(user=Depends(require_roles("PATIENT"))):
    return jsonable_encoder(execute_operation(queries.patient_portal, user["user_id"]))


@app.post("/api/patient/appointments", status_code=201)
def patient_booking(
    data: PatientAppointmentInput,
    user=Depends(require_roles("PATIENT")),
):
    return jsonable_encoder(
        execute_operation(queries.book_patient_appointment, user["user_id"], data)
    )


@app.post("/api/patient/appointments/{appointment_id}/cancel", status_code=201)
def patient_cancellation(
    appointment_id: int,
    data: PatientCancellationInput,
    user=Depends(require_roles("PATIENT")),
):
    return execute_operation(
        queries.cancel_appointment,
        appointment_id,
        data.reason,
        user["user_id"],
        None,
    )


@app.post("/api/patient/appointments/{appointment_id}/refund-request", status_code=201)
def patient_refund_request(
    appointment_id: int,
    user=Depends(require_roles("PATIENT")),
):
    return execute_operation(
        queries.request_patient_refund, appointment_id, user["user_id"]
    )


@app.post("/api/appointments/{appointment_id}/payments", status_code=201)
def payment(
    appointment_id: int,
    data: PaymentInput,
    user=Depends(require_roles("ADMIN", "STAFF")),
):
    if data.appointment_id != appointment_id:
        raise HTTPException(status_code=422, detail="Path and body appointment_id must match.")
    return execute_operation(queries.record_payment, data)


@app.post("/api/appointments/{appointment_id}/cancel", status_code=201)
def cancellation(
    appointment_id: int,
    data: CancellationInput,
    user=Depends(require_roles("ADMIN", "STAFF")),
):
    return execute_operation(queries.cancel_appointment, appointment_id, data.reason)


@app.post("/api/prescriptions", status_code=201)
def prescription(data: PrescriptionInput, user=Depends(require_roles("ADMIN", "DOCTOR"))):
    return execute_operation(queries.create_prescription, data, user)


@app.post("/api/room-reservations", status_code=201)
def room_reservation(data: ReservationInput, user=Depends(require_roles("ADMIN", "DOCTOR"))):
    return execute_operation(queries.reserve_room, data, user)


@app.post("/api/uploads", status_code=201)
def upload(data: UploadInput, user=Depends(require_roles("ADMIN", "STAFF"))):
    return execute_operation(queries.save_upload, data)


@app.post("/api/contact-requests", status_code=201)
def contact_request(data: ContactInput):
    return execute_operation(queries.create_contact_request, data)


@app.get("/api/reports/appointments")
def appointments_report(
    department_id: Optional[int] = Query(default=None, gt=0),
    user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR")),
):
    return jsonable_encoder(queries.appointment_report(department_id))


@app.get("/api/reports/unpaid-appointments")
def unpaid_report(
    department_id: Optional[int] = Query(default=None, gt=0),
    user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR")),
):
    return jsonable_encoder(queries.unpaid_appointment_report(department_id))


@app.get("/api/reports/department-kpis")
def kpis_report(
    department_id: Optional[int] = Query(default=None, gt=0),
    user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR")),
):
    return jsonable_encoder(queries.department_kpis(department_id))


@app.get("/api/reports/top-medications")
def medication_report(
    department_id: Optional[int] = Query(default=None, gt=0),
    user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR")),
):
    return jsonable_encoder(queries.top_medications(department_id))


@app.get("/api/reports/data")
def reports_data(
    department_id: Optional[int] = Query(default=None, gt=0),
    user=Depends(require_roles("ADMIN", "STAFF", "DOCTOR")),
):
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
        raise HTTPException(status_code=503, detail=database_error_detail(exc)) from exc

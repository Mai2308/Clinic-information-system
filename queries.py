"""Parameterized application operations and reporting queries."""

from datetime import date, datetime
from decimal import Decimal

from db import fetch_all, fetch_one, transaction


def user_for_login(identifier):
    return fetch_one(
        """SELECT user_id, username, password_hash, role, full_name
           FROM USER_ACCOUNT
           WHERE username = %s OR email = %s
           LIMIT 1""",
        (identifier, identifier),
    )


def _require_not_past(value, label):
    # Compare by minute: the browser's date-time fields do not send seconds.
    now = datetime.now(value.tzinfo).replace(second=0, microsecond=0)
    if value < now:
        raise ValueError(f"{label} cannot be in the past.")


def _acting_doctor_id(cursor, doctor_id, user):
    """Return the doctor to record; a signed-in doctor may only act as themselves."""
    if user["role"] != "DOCTOR":
        return doctor_id
    cursor.execute(
        "SELECT doctor_id FROM DOCTOR WHERE user_id = %s", (user["user_id"],)
    )
    own = cursor.fetchone()
    if own is None:
        raise PermissionError("No doctor record is linked to this account.")
    if doctor_id is not None and doctor_id != own["doctor_id"]:
        raise PermissionError(
            f"Doctors can only act as themselves. Your doctor ID is {own['doctor_id']}."
        )
    return own["doctor_id"]


def _require_birth_date(value):
    if value > date.today():
        raise ValueError("Birth date cannot be in the future.")


def _insert_account(cursor, data, password_hash, role):
    cursor.execute(
        "SELECT user_id FROM USER_ACCOUNT WHERE username IN (%s, %s) OR email IN (%s, %s) LIMIT 1",
        (data.username, data.email, data.username, data.email),
    )
    if cursor.fetchone():
        raise ValueError("This username or email is already used.")
    cursor.execute(
        """INSERT INTO USER_ACCOUNT (username, password_hash, email, role, full_name)
           VALUES (%s, %s, %s, %s, %s)""",
        (data.username, password_hash, data.email, role, data.full_name),
    )
    return cursor.lastrowid


def departments():
    return fetch_all("SELECT department_id, name FROM DEPARTMENT ORDER BY name")


def register_patient(data, password_hash):
    """Public sign-up: always creates a PATIENT account with a new patient record."""
    _require_birth_date(data.birth_date)
    with transaction() as cursor:
        cursor.execute("SELECT patient_no FROM PATIENT WHERE ssn = %s", (data.ssn,))
        if cursor.fetchone():
            # Do not link by SSN alone: anyone who knows it could open the record.
            raise ValueError(
                "A patient record with this SSN already exists. Ask the clinic to create your account."
            )
        user_id = _insert_account(cursor, data, password_hash, "PATIENT")
        cursor.execute(
            """INSERT INTO PATIENT (ssn, name, birth_date, sex, phone, department_id, user_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                data.ssn, data.full_name, data.birth_date, data.sex, data.phone,
                data.department_id, user_id,
            ),
        )
        return {"user_id": user_id, "patient_no": cursor.lastrowid}


def account_options():
    """Doctor and patient records that do not have a login account yet."""
    return {
        "doctors": fetch_all(
            "SELECT doctor_id, name FROM DOCTOR WHERE user_id IS NULL ORDER BY name"
        ),
        "patients": fetch_all(
            "SELECT patient_no, name FROM PATIENT WHERE user_id IS NULL ORDER BY name"
        ),
    }


def create_account(data, password_hash):
    """Admin sign-up for any role; doctor and patient accounts link to an existing record."""
    with transaction() as cursor:
        user_id = _insert_account(cursor, data, password_hash, data.role)
        if data.role in ("DOCTOR", "PATIENT"):
            table, key = (
                ("DOCTOR", "doctor_id") if data.role == "DOCTOR" else ("PATIENT", "patient_no")
            )
            if data.record_id is None:
                raise ValueError(f"Choose the {data.role.lower()} record for this account.")
            cursor.execute(
                f"UPDATE {table} SET user_id = %s WHERE {key} = %s AND user_id IS NULL",
                (user_id, data.record_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("This record does not exist or already has an account.")
        return {"user_id": user_id}


def create_patient(data):
    _require_birth_date(data.birth_date)
    with transaction() as cursor:
        cursor.execute(
            """INSERT INTO PATIENT
               (ssn, name, birth_date, sex, phone, address, current_status,
                medical_history, emerg_contact, department_id, user_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                data.ssn, data.name, data.birth_date, data.sex, data.phone,
                data.address, data.current_status, data.medical_history,
                data.emerg_contact, data.department_id, data.user_id,
            ),
        )
        patient_no = cursor.lastrowid
        cursor.execute(
            """INSERT INTO VITALS
               (recorded_at, temperature, heart_rate, systolic, diastolic,
                recorded_by, patient_no)
               VALUES (COALESCE(%s, CURRENT_TIMESTAMP), %s, %s, %s, %s, %s, %s)""",
            (
                data.vitals.recorded_at, data.vitals.temperature,
                data.vitals.heart_rate, data.vitals.systolic,
                data.vitals.diastolic, data.vitals.recorded_by, patient_no,
            ),
        )
        admission_id = None
        if data.admission:
            if data.admission.room_id is not None:
                cursor.execute(
                    "SELECT department_id FROM ROOM WHERE room_id = %s",
                    (data.admission.room_id,),
                )
                room = cursor.fetchone()
                if room is None:
                    raise LookupError("Room not found.")
                if room["department_id"] != data.department_id:
                    raise ValueError("Room does not belong to the admission department.")
            cursor.execute(
                """INSERT INTO ADMISSION
                   (admission_date, status, reason, patient_no, department_id, room_id)
                   VALUES (COALESCE(%s, CURRENT_TIMESTAMP), 'ADMITTED', %s, %s, %s, %s)""",
                (
                    data.admission.admission_date, data.admission.reason,
                    patient_no, data.department_id, data.admission.room_id,
                ),
            )
            admission_id = cursor.lastrowid
        return {"patient_no": patient_no, "admission_id": admission_id}


def _insert_appointment(
    cursor,
    doctor_id,
    patient_no,
    scheduled_at,
    fee,
    reason,
    hours_per_week,
    patient_user_id=None,
    preserve_treatment_hours=False,
):
    _require_not_past(scheduled_at, "Appointment time")
    cursor.execute(
        "SELECT doctor_id FROM DOCTOR WHERE doctor_id = %s FOR UPDATE",
        (doctor_id,),
    )
    if cursor.fetchone() is None:
        raise LookupError("Doctor not found.")
    if patient_user_id is None:
        cursor.execute(
            "SELECT patient_no FROM PATIENT WHERE patient_no = %s FOR UPDATE",
            (patient_no,),
        )
    else:
        cursor.execute(
            """SELECT patient_no FROM PATIENT
               WHERE patient_no = %s AND user_id = %s FOR UPDATE""",
            (patient_no, patient_user_id),
        )
    if cursor.fetchone() is None:
        if patient_user_id is None:
            raise LookupError("Patient not found.")
        raise LookupError("No patient record is linked to this account.")
    cursor.execute(
        """SELECT appointment_id FROM APPOINTMENT
           WHERE doctor_id = %s AND status <> 'CANCELLED'
             AND scheduled_at < DATE_ADD(%s, INTERVAL 30 MINUTE)
             AND scheduled_at > DATE_SUB(%s, INTERVAL 30 MINUTE)
           LIMIT 1 FOR UPDATE""",
        (doctor_id, scheduled_at, scheduled_at),
    )
    if cursor.fetchone():
        raise TimeoutError("Doctor already has an appointment in this 30-minute slot.")
    cursor.execute(
        """SELECT appointment_id FROM APPOINTMENT
           WHERE patient_no = %s AND status <> 'CANCELLED'
             AND scheduled_at < DATE_ADD(%s, INTERVAL 30 MINUTE)
             AND scheduled_at > DATE_SUB(%s, INTERVAL 30 MINUTE)
           LIMIT 1 FOR UPDATE""",
        (patient_no, scheduled_at, scheduled_at),
    )
    if cursor.fetchone():
        raise TimeoutError("Patient already has an appointment in this 30-minute slot.")
    cursor.execute(
        """INSERT INTO APPOINTMENT (scheduled_at, fee, reason, status, doctor_id, patient_no)
           VALUES (%s, %s, %s, 'PENDING', %s, %s)""",
        (scheduled_at, fee, reason, doctor_id, patient_no),
    )
    appointment_id = cursor.lastrowid
    if preserve_treatment_hours:
        cursor.execute(
            """INSERT INTO TREATS (doctor_id, patient_no, hours_per_week)
               VALUES (%s, %s, 0)
               ON DUPLICATE KEY UPDATE patient_no = VALUES(patient_no)""",
            (doctor_id, patient_no),
        )
    else:
        cursor.execute(
            """INSERT INTO TREATS (doctor_id, patient_no, hours_per_week)
               VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE hours_per_week = VALUES(hours_per_week)""",
            (doctor_id, patient_no, hours_per_week),
        )
    return appointment_id


def book_appointment(data):
    with transaction() as cursor:
        appointment_id = _insert_appointment(
            cursor,
            data.doctor_id,
            data.patient_no,
            data.scheduled_at,
            data.fee,
            data.reason,
            data.hours_per_week,
            preserve_treatment_hours=data.hours_per_week is None,
        )
        return {"appointment_id": appointment_id}


PATIENT_DEMO_APPOINTMENT_FEE = Decimal("75.00")


def book_patient_appointment(user_id, data):
    with transaction() as cursor:
        cursor.execute(
            "SELECT patient_no FROM PATIENT WHERE user_id = %s",
            (user_id,),
        )
        patient = cursor.fetchone()
        if patient is None:
            raise LookupError("No patient record is linked to this account.")
        appointment_id = _insert_appointment(
            cursor,
            data.doctor_id,
            patient["patient_no"],
            data.scheduled_at,
            PATIENT_DEMO_APPOINTMENT_FEE,
            data.reason,
            Decimal("0"),
            patient_user_id=user_id,
            preserve_treatment_hours=True,
        )
        return {
            "appointment_id": appointment_id,
            "fee": PATIENT_DEMO_APPOINTMENT_FEE,
        }


def patient_portal(user_id):
    patient = fetch_one(
        """SELECT p.patient_no, p.name, p.current_status,
                  d.department_id, d.name AS department_name
           FROM PATIENT p
           JOIN DEPARTMENT d ON d.department_id = p.department_id
           WHERE p.user_id = %s""",
        (user_id,),
    )
    if patient is None:
        raise LookupError("No patient record is linked to this account.")

    doctors = fetch_all(
        """SELECT doc.doctor_id, doc.name AS doctor_name, doc.specialty,
                  dept.name AS department_name
           FROM DOCTOR doc
           JOIN DEPARTMENT dept ON dept.department_id = doc.department_id
           ORDER BY dept.name, doc.name"""
    )
    appointments = fetch_all(
        """SELECT a.appointment_id, a.scheduled_at, a.fee, a.reason, a.status,
                  doc.name AS doctor_name, dept.name AS department_name,
                  EXISTS (
                      SELECT 1 FROM PAYMENT pay
                      WHERE pay.appointment_id = a.appointment_id AND pay.status = 'PAID'
                  ) AS has_paid_payment,
                  (
                      SELECT r.status
                      FROM CANCELLATION c
                      JOIN REFUND r ON r.cancellation_id = c.cancellation_id
                      WHERE c.appointment_id = a.appointment_id
                      ORDER BY r.refund_id DESC
                      LIMIT 1
                  ) AS refund_status
           FROM APPOINTMENT a
           JOIN DOCTOR doc ON doc.doctor_id = a.doctor_id
           JOIN DEPARTMENT dept ON dept.department_id = doc.department_id
           WHERE a.patient_no = %s
           ORDER BY a.scheduled_at DESC, a.appointment_id DESC""",
        (patient["patient_no"],),
    )
    prescriptions = fetch_all(
        """SELECT pr.prescription_id, pr.prescription_date, pr.notes,
                  doc.name AS doctor_name, pi.line_no, med.name AS medication_name,
                  pi.dose, pi.frequency_per_day, pi.start_date, pi.end_date
           FROM PRESCRIPTION pr
           JOIN DOCTOR doc ON doc.doctor_id = pr.doctor_id
           JOIN PRESCRIPTION_ITEM pi ON pi.prescription_id = pr.prescription_id
           JOIN MEDICATION med ON med.medication_id = pi.medication_id
           WHERE pr.patient_no = %s
           ORDER BY pr.prescription_date DESC, pr.prescription_id DESC, pi.line_no""",
        (patient["patient_no"],),
    )
    return {
        "patient": patient,
        "doctors": doctors,
        "appointments": appointments,
        "prescriptions": prescriptions,
    }


def appointment_desk():
    return {
        "doctors": fetch_all("SELECT doctor_id, name, specialty FROM DOCTOR ORDER BY name"),
        "patients": fetch_all("SELECT patient_no, name FROM PATIENT ORDER BY name"),
        "appointments": fetch_all(
            """SELECT a.appointment_id, a.scheduled_at, a.fee, a.reason, a.status,
                      p.name AS patient_name, d.name AS doctor_name,
                      EXISTS (SELECT 1 FROM PAYMENT pay
                              WHERE pay.appointment_id = a.appointment_id
                                AND pay.status = 'PAID') AS is_paid,
                      (SELECT SUM(r.amount) FROM REFUND r
                       JOIN CANCELLATION c ON c.cancellation_id = r.cancellation_id
                       WHERE c.appointment_id = a.appointment_id) AS refund_total
               FROM APPOINTMENT a
               JOIN PATIENT p ON p.patient_no = a.patient_no
               JOIN DOCTOR d ON d.doctor_id = a.doctor_id
               ORDER BY a.scheduled_at DESC, a.appointment_id DESC
               LIMIT 200"""
        ),
    }


def record_payment(data):
    with transaction() as cursor:
        cursor.execute(
            "SELECT status, fee FROM APPOINTMENT WHERE appointment_id = %s FOR UPDATE",
            (data.appointment_id,),
        )
        appointment = cursor.fetchone()
        if appointment is None:
            raise LookupError("Appointment not found.")
        if appointment["status"] == "CANCELLED":
            raise ValueError("A cancelled appointment cannot be paid.")
        if data.amount != appointment["fee"]:
            raise ValueError(f"Payment amount must equal the appointment fee ({appointment['fee']}).")
        cursor.execute(
            "SELECT payment_id, status FROM PAYMENT WHERE appointment_id = %s FOR UPDATE",
            (data.appointment_id,),
        )
        payments = cursor.fetchall()
        if any(payment["status"] == "PAID" for payment in payments):
            raise ValueError("This appointment is already paid.")
        pending = next((p for p in payments if p["status"] == "PENDING"), None)
        if pending:
            # Complete the waiting payment instead of adding a second row for it.
            cursor.execute(
                "UPDATE PAYMENT SET method = %s, status = %s, amount = %s WHERE payment_id = %s",
                (data.method, data.status, data.amount, pending["payment_id"]),
            )
            return {"payment_id": pending["payment_id"]}
        cursor.execute(
            "INSERT INTO PAYMENT (method, status, amount, appointment_id) VALUES (%s, %s, %s, %s)",
            (data.method, data.status, data.amount, data.appointment_id),
        )
        return {"payment_id": cursor.lastrowid}


def cancel_appointment(
    appointment_id, reason, patient_user_id=None, refund_status="PROCESSED"
):
    with transaction() as cursor:
        if patient_user_id is None:
            cursor.execute(
                """SELECT status FROM APPOINTMENT
                   WHERE appointment_id = %s FOR UPDATE""",
                (appointment_id,),
            )
        else:
            cursor.execute(
                """SELECT a.status FROM APPOINTMENT a
                   JOIN PATIENT p ON p.patient_no = a.patient_no
                   WHERE a.appointment_id = %s AND p.user_id = %s
                   FOR UPDATE""",
                (appointment_id, patient_user_id),
            )
        appointment = cursor.fetchone()
        if appointment is None:
            if patient_user_id is None:
                raise LookupError("Appointment not found.")
            raise LookupError("Appointment not found for this patient.")
        if appointment["status"] == "CANCELLED":
            raise ValueError("Appointment is already cancelled.")
        cursor.execute(
            "INSERT INTO CANCELLATION (reason, cancel_datetime, appointment_id) VALUES (%s, CURRENT_TIMESTAMP, %s)",
            (reason, appointment_id),
        )
        cancellation_id = cursor.lastrowid
        cursor.execute(
            "UPDATE APPOINTMENT SET status = 'CANCELLED' WHERE appointment_id = %s",
            (appointment_id,),
        )
        cursor.execute(
            "SELECT payment_id, amount FROM PAYMENT WHERE appointment_id = %s AND status = 'PAID' FOR UPDATE",
            (appointment_id,),
        )
        refunds = []
        for payment in cursor.fetchall():
            if refund_status is not None:
                cursor.execute(
                    """INSERT INTO REFUND
                       (refund_date, amount, status, payment_id, cancellation_id)
                       VALUES (CURRENT_DATE, %s, %s, %s, %s)""",
                    (
                        payment["amount"], refund_status,
                        payment["payment_id"], cancellation_id,
                    ),
                )
                refunds.append(cursor.lastrowid)
        return {"cancellation_id": cancellation_id, "refund_ids": refunds}


def request_patient_refund(appointment_id, user_id):
    with transaction() as cursor:
        cursor.execute(
            """SELECT a.status FROM APPOINTMENT a
               JOIN PATIENT p ON p.patient_no = a.patient_no
               WHERE a.appointment_id = %s AND p.user_id = %s
               FOR UPDATE""",
            (appointment_id, user_id),
        )
        appointment = cursor.fetchone()
        if appointment is None:
            raise LookupError("Appointment not found for this patient.")
        if appointment["status"] != "CANCELLED":
            raise ValueError("Cancel this appointment before requesting a refund.")

        cursor.execute(
            "SELECT cancellation_id FROM CANCELLATION WHERE appointment_id = %s FOR UPDATE",
            (appointment_id,),
        )
        cancellation = cursor.fetchone()
        if cancellation is None:
            raise ValueError("No cancellation record exists for this appointment.")

        cursor.execute(
            "SELECT refund_id FROM REFUND WHERE cancellation_id = %s LIMIT 1 FOR UPDATE",
            (cancellation["cancellation_id"],),
        )
        if cursor.fetchone() is not None:
            raise ValueError("A refund has already been requested or recorded.")

        cursor.execute(
            """SELECT payment_id, amount FROM PAYMENT
               WHERE appointment_id = %s AND status = 'PAID'
               FOR UPDATE""",
            (appointment_id,),
        )
        payments = cursor.fetchall()
        if not payments:
            raise ValueError("No paid payment is available to refund.")

        refund_ids = []
        for payment in payments:
            cursor.execute(
                """INSERT INTO REFUND
                   (refund_date, amount, status, payment_id, cancellation_id)
                   VALUES (CURRENT_DATE, %s, 'PENDING', %s, %s)""",
                (
                    payment["amount"], payment["payment_id"],
                    cancellation["cancellation_id"],
                ),
            )
            refund_ids.append(cursor.lastrowid)
        return {"refund_ids": refund_ids, "status": "PENDING"}


def create_prescription(data, user):
    with transaction() as cursor:
        doctor_id = _acting_doctor_id(cursor, data.doctor_id, user)
        cursor.execute(
            """INSERT INTO PRESCRIPTION (prescription_date, notes, doctor_id, patient_no)
               VALUES (COALESCE(%s, CURRENT_DATE), %s, %s, %s)""",
            (data.prescription_date, data.notes, doctor_id, data.patient_no),
        )
        prescription_id = cursor.lastrowid
        for line_no, item in enumerate(data.items, start=1):
            cursor.execute(
                """INSERT INTO PRESCRIPTION_ITEM
                   (prescription_id, line_no, dose, frequency_per_day, start_date,
                    end_date, medication_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (
                    prescription_id, line_no, item.dose, item.frequency_per_day,
                    item.start_date, item.end_date, item.medication_id,
                ),
            )
        return {"prescription_id": prescription_id, "item_count": len(data.items)}


def reserve_room(data, user):
    with transaction() as cursor:
        doctor_id = _acting_doctor_id(cursor, data.doctor_id, user)
        _require_not_past(data.start_datetime, "Reservation start")
        if data.end_datetime <= data.start_datetime:
            raise ValueError("end_datetime must be later than start_datetime.")
        cursor.execute(
            "SELECT room_id, status, type FROM ROOM WHERE room_id = %s FOR UPDATE",
            (data.room_id,),
        )
        room = cursor.fetchone()
        if room is None:
            raise LookupError("Room not found.")
        if room["status"].strip().upper() == "MAINTENANCE":
            raise ValueError("Room is under maintenance and cannot be reserved.")
        requested_type = (data.room_type_needed or "").strip()
        if requested_type and requested_type.casefold() != room["type"].strip().casefold():
            raise ValueError("Requested room type does not match the selected room.")
        cursor.execute(
            """SELECT reservation_id FROM ROOM_RESERVATION
               WHERE room_id = %s AND start_datetime < %s AND end_datetime > %s
               LIMIT 1 FOR UPDATE""",
            (data.room_id, data.end_datetime, data.start_datetime),
        )
        if cursor.fetchone():
            raise TimeoutError("Room is already reserved during that time range.")
        cursor.execute(
            """INSERT INTO ROOM_RESERVATION
               (start_datetime, end_datetime, purpose, room_type_needed, room_id, doctor_id, patient_no)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                data.start_datetime, data.end_datetime, data.purpose,
                data.room_type_needed, data.room_id, doctor_id, data.patient_no,
            ),
        )
        reservation_id = cursor.lastrowid
        # ROOM.status is left alone here: a reservation covers a time range, so
        # room_allocation() derives occupancy from ROOM_RESERVATION instead.
        return {"reservation_id": reservation_id}


def save_upload(data):
    with transaction() as cursor:
        cursor.execute(
            """INSERT INTO UPLOADED_FILE
               (file_path, description, file_type, file_name, uploaded_at, size_kb, user_id)
               VALUES (%s, %s, %s, %s, COALESCE(%s, CURRENT_TIMESTAMP), %s, %s)""",
            (
                data.file_path, data.description, data.file_type, data.file_name,
                data.uploaded_at, data.size_kb, data.user_id,
            ),
        )
        return {"file_id": cursor.lastrowid}


def create_contact_request(data):
    with transaction() as cursor:
        cursor.execute(
            """INSERT INTO CONTACT_REQUEST
               (full_name, email, phone, subject, message)
               VALUES (%s, %s, %s, %s, %s)""",
            (data.full_name, data.email, data.phone, data.subject, data.message),
        )
        return {"request_id": cursor.lastrowid}


def contact_requests():
    return fetch_all(
        """SELECT request_id, full_name, email, phone, subject, message, submitted_at
           FROM CONTACT_REQUEST
           ORDER BY submitted_at DESC, request_id DESC
           LIMIT 100"""
    )


# Appointment lists cover [DATE_SUB(CURDATE(), INTERVAL 30 DAY),
# DATE_ADD(CURDATE(), INTERVAL 1 DAY)); KPI and medication aggregates are all-time
# unless a department filter is supplied.
def appointment_report(department_id=None):
    return fetch_all(
        """SELECT a.appointment_id, a.scheduled_at, a.fee, a.reason, a.status,
                  p.patient_no, p.name AS patient_name,
                  d.doctor_id, d.name AS doctor_name,
                  dept.department_id, dept.name AS department_name,
                  pay.payment_id, pay.status AS payment_status, pay.amount AS payment_amount
           FROM APPOINTMENT a
           JOIN PATIENT p ON p.patient_no = a.patient_no
           JOIN DOCTOR d ON d.doctor_id = a.doctor_id
           JOIN DEPARTMENT dept ON dept.department_id = d.department_id
           LEFT JOIN PAYMENT pay ON pay.appointment_id = a.appointment_id
           WHERE a.scheduled_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
             AND a.scheduled_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
             AND (%s IS NULL OR dept.department_id = %s)
           ORDER BY a.scheduled_at DESC""",
        (department_id, department_id),
    )


def unpaid_appointment_report(department_id=None):
    return fetch_all(
        """SELECT a.appointment_id, a.scheduled_at, a.status, a.fee,
                  p.patient_no, p.name AS patient_name, d.name AS doctor_name,
                  dept.department_id, dept.name AS department_name
           FROM APPOINTMENT a
           JOIN PATIENT p ON p.patient_no = a.patient_no
           JOIN DOCTOR d ON d.doctor_id = a.doctor_id
           JOIN DEPARTMENT dept ON dept.department_id = d.department_id
           WHERE a.scheduled_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
             AND a.scheduled_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
             AND a.status <> 'CANCELLED'
             AND NOT EXISTS (SELECT 1 FROM PAYMENT pmt
                             WHERE pmt.appointment_id = a.appointment_id AND pmt.status = 'PAID')
             AND (%s IS NULL OR dept.department_id = %s)
           ORDER BY a.scheduled_at DESC""",
        (department_id, department_id),
    )


def department_patient_report(department_id=None):
    return fetch_all(
        """SELECT DISTINCT p.patient_no, p.name, p.department_id,
                  dept.name AS department_name, p.current_status,
                  latest_admission.latest_admission_at
           FROM PATIENT p
           JOIN DEPARTMENT dept ON dept.department_id = p.department_id
           LEFT JOIN (
               SELECT patient_no, department_id,
                      MAX(admission_date) AS latest_admission_at
               FROM ADMISSION
               GROUP BY patient_no, department_id
           ) latest_admission
             ON latest_admission.patient_no = p.patient_no
            AND latest_admission.department_id = p.department_id
           WHERE (%s IS NULL OR p.department_id = %s)
           ORDER BY dept.name, p.name, p.patient_no""",
        (department_id, department_id),
    )


def department_kpis(department_id=None):
    query = """SELECT d.department_id, d.name AS department_name,
                  appt.total_appointments, appt.cancelled_count,
                  COALESCE(pay.gross_paid, 0) AS gross_paid,
                  COALESCE(ref.total_refunds, 0) AS total_refunds,
                  COALESCE(pay.gross_paid, 0) - COALESCE(ref.total_refunds, 0) AS net_revenue
           FROM DEPARTMENT d
           JOIN (
               SELECT doc.department_id, COUNT(DISTINCT a.appointment_id) AS total_appointments,
                      COUNT(DISTINCT CASE WHEN a.status = 'CANCELLED' THEN a.appointment_id END) AS cancelled_count
               FROM DOCTOR doc JOIN APPOINTMENT a ON a.doctor_id = doc.doctor_id
               GROUP BY doc.department_id
               HAVING COUNT(DISTINCT a.appointment_id) > 0
           ) appt ON appt.department_id = d.department_id
           LEFT JOIN (
               SELECT doc.department_id, SUM(p.amount) AS gross_paid
               FROM DOCTOR doc
               JOIN APPOINTMENT a ON a.doctor_id = doc.doctor_id
               JOIN PAYMENT p ON p.appointment_id = a.appointment_id AND p.status = 'PAID'
               GROUP BY doc.department_id
           ) pay ON pay.department_id = d.department_id
           LEFT JOIN (
               SELECT doc.department_id, SUM(r.amount) AS total_refunds
               FROM DOCTOR doc
               JOIN APPOINTMENT a ON a.doctor_id = doc.doctor_id
               JOIN PAYMENT p ON p.appointment_id = a.appointment_id
               JOIN REFUND r ON r.payment_id = p.payment_id AND r.status = 'PROCESSED'
               GROUP BY doc.department_id
           ) ref ON ref.department_id = d.department_id
           WHERE 1 = 1"""
    params = ()
    if department_id is not None:
        query += " AND d.department_id = %s"
        params = (department_id,)
    query += " ORDER BY net_revenue DESC"
    return fetch_all(query, params)


def top_medications(department_id=None):
    query = """SELECT m.medication_id, m.name, COUNT(*) AS line_count,
                  SUM(pi.frequency_per_day) AS total_daily_doses,
                  COUNT(DISTINCT pr.patient_no) AS distinct_patients
           FROM PRESCRIPTION_ITEM pi
           JOIN MEDICATION m ON m.medication_id = pi.medication_id
           JOIN PRESCRIPTION pr ON pr.prescription_id = pi.prescription_id
           JOIN DOCTOR d ON d.doctor_id = pr.doctor_id"""
    params = ()
    if department_id is not None:
        query += " WHERE d.department_id = %s"
        params = (department_id,)
    query += """ GROUP BY m.medication_id, m.name
                 HAVING COUNT(*) >= 2
                 ORDER BY line_count DESC, total_daily_doses DESC"""
    return fetch_all(query, params)


def doctor_patient_activity(department_id=None):
    query = """SELECT d.doctor_id, d.name AS doctor_name,
                      dept.department_id, dept.name AS department_name,
                      COUNT(DISTINCT p.patient_no) AS patient_count,
                      COALESCE(SUM(t.hours_per_week), 0) AS total_hours_per_week
               FROM TREATS t
               JOIN DOCTOR d ON d.doctor_id = t.doctor_id
               JOIN PATIENT p ON p.patient_no = t.patient_no
               JOIN DEPARTMENT dept ON dept.department_id = d.department_id"""
    params = ()
    if department_id is not None:
        query += " WHERE dept.department_id = %s"
        params = (department_id,)
    query += """ GROUP BY d.doctor_id, d.name, dept.department_id, dept.name
                 ORDER BY dept.name, d.name"""
    return fetch_all(query, params)


# Room availability is derived from the reservation time window rather than
# ROOM.status, because a reservation only blocks its own start/end range and a
# single status column could never be released back to 'AVAILABLE'.
# Each admission records the ROOM it occupies, so this report reconciles admitted
# patients against rooms: admitted_in_rooms + unassigned_admitted = admitted_count.
# ROOM.bed_count supplies capacity (total_beds); individual beds are not tracked.
def room_allocation(department_id=None):
    query = """SELECT dept.department_id, dept.name AS department_name,
                      COALESCE(rooms.total_rooms, 0) AS total_rooms,
                      COALESCE(rooms.total_beds, 0) AS total_beds,
                      COALESCE(rooms.available_rooms, 0) AS available_rooms,
                      COALESCE(rooms.reserved_rooms, 0) AS reserved_rooms,
                      COALESCE(rooms.maintenance_rooms, 0) AS maintenance_rooms,
                      COALESCE(admissions.total_admissions, 0) AS total_admissions,
                      COALESCE(admissions.admitted_count, 0) AS admitted_count,
                      COALESCE(admissions.admitted_in_rooms, 0) AS admitted_in_rooms,
                      COALESCE(admissions.unassigned_admitted, 0) AS unassigned_admitted,
                      COALESCE(admissions.discharged_count, 0) AS discharged_count,
                      COALESCE(admissions.transferred_count, 0) AS transferred_count
               FROM DEPARTMENT dept
               LEFT JOIN (
                   SELECT r.department_id,
                          COUNT(*) AS total_rooms,
                          SUM(CASE WHEN r.status = 'MAINTENANCE' THEN 0
                                   ELSE r.bed_count END) AS total_beds,
                          SUM(CASE WHEN r.status = 'MAINTENANCE' THEN 0
                                   WHEN busy.room_id IS NULL THEN 1
                                   ELSE 0 END) AS available_rooms,
                          SUM(CASE WHEN r.status <> 'MAINTENANCE'
                                    AND busy.room_id IS NOT NULL THEN 1 ELSE 0 END) AS reserved_rooms,
                          SUM(CASE WHEN r.status = 'MAINTENANCE' THEN 1 ELSE 0 END) AS maintenance_rooms
                   FROM ROOM r
                   LEFT JOIN (
                       SELECT DISTINCT room_id
                       FROM ROOM_RESERVATION
                       WHERE start_datetime <= NOW() AND end_datetime > NOW()
                   ) busy ON busy.room_id = r.room_id
                   GROUP BY r.department_id
               ) rooms ON rooms.department_id = dept.department_id
               LEFT JOIN (
                   SELECT department_id,
                          COUNT(*) AS total_admissions,
                          SUM(CASE WHEN status = 'ADMITTED' THEN 1 ELSE 0 END) AS admitted_count,
                          SUM(CASE WHEN status = 'ADMITTED' AND room_id IS NOT NULL THEN 1 ELSE 0 END) AS admitted_in_rooms,
                          SUM(CASE WHEN status = 'ADMITTED' AND room_id IS NULL THEN 1 ELSE 0 END) AS unassigned_admitted,
                          SUM(CASE WHEN status = 'DISCHARGED' THEN 1 ELSE 0 END) AS discharged_count,
                          SUM(CASE WHEN status = 'TRANSFERRED' THEN 1 ELSE 0 END) AS transferred_count
                   FROM ADMISSION
                   GROUP BY department_id
               ) admissions ON admissions.department_id = dept.department_id"""
    params = ()
    if department_id is not None:
        query += " WHERE dept.department_id = %s"
        params = (department_id,)
    query += " ORDER BY dept.name"
    return fetch_all(query, params)

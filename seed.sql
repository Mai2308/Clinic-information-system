USE clinic_information;

INSERT INTO DEPARTMENT (department_id, code, name, mgmt_start) VALUES
    (1, 'ED', 'Emergency Department', CURRENT_DATE),
    (2, 'IM', 'Internal Medicine', CURRENT_DATE);

INSERT INTO DEPARTMENT_LOCATION (department_id, code, building, floor_wing) VALUES
    (1, 'ED-MAIN', 'North Pavilion', 'Ground floor'),
    (2, 'IM-2A', 'North Pavilion', 'Second floor, East wing');

INSERT INTO USER_ACCOUNT (user_id, username, password_hash, email, role, full_name) VALUES
    (1, 'admin.demo', 'pbkdf2_sha256$260000$a7c19d4e2b6f8031d5e9a42c71f6083b$6339a4cf9eead6a4eb9a962a49c3adb837ba8539ed51b8374e3c503f39b20b8c', 'admin@example.test', 'ADMIN', 'Demo Administrator'),
    (2, 'staff.demo', 'pbkdf2_sha256$260000$b8d20e5f3c7a9142e6fab53d8207194c$4afda0b66a43c4630f7fc413b75ec9054ea15f1afb3d59a9e6157f98a0c4519d', 'staff@example.test', 'STAFF', 'Jordan Lee'),
    (3, 'patient.demo', 'pbkdf2_sha256$260000$c9e31f604d8ba253f70bc64e93182a5d$c386e99d15a4c84bd3845f98b9a20abd71e552c59b49287b63ce00ab07bcce73', 'patient@example.test', 'PATIENT', 'Alex Morgan'),
    (4, 'doctor.demo', 'pbkdf2_sha256$260000$daf420715e9cb364081cd75fa4293b6e$bff2c0b3de7df1b32cbe2439269e1e94d853d93533caa37e860c5a5b51809441', 'doctor@example.test', 'DOCTOR', 'Dr. Maya Chen')
ON DUPLICATE KEY UPDATE password_hash = VALUES(password_hash);

INSERT INTO DOCTOR
    (doctor_id, ssn, name, birth_date, sex, phone, specialty, degree, license_no, contract_hours, department_id, work_start_date, user_id)
VALUES
    (1, 'DOC-1001', 'Dr. Maya Chen', '1980-04-12', 'F', '555-0101', 'Emergency Medicine', 'MD', 'LIC-ED-001', 40, 1, '2015-06-01', 4),
    (2, 'DOC-2001', 'Dr. Omar Patel', '1977-09-23', 'M', '555-0201', 'Internal Medicine', 'MD', 'LIC-IM-001', 36, 2, '2012-03-15', NULL);

UPDATE DEPARTMENT SET chair_doctor_id = 1 WHERE department_id = 1;
UPDATE DEPARTMENT SET chair_doctor_id = 2 WHERE department_id = 2;

INSERT INTO STAFF (staff_id, ssn, name, job_title, phone, department_id) VALUES
    (1, 'STF-3001', 'Jordan Lee', 'Clinic Coordinator', '555-0301', 1),
    (2, 'STF-3002', 'Sam Rivera', 'Registered Nurse', '555-0302', 2);

INSERT INTO PATIENT
    (patient_no, ssn, name, birth_date, sex, phone, address, current_status, medical_history, emerg_contact, department_id, user_id)
VALUES
    (1, 'PAT-4001', 'Alex Morgan', '1992-07-19', 'X', '555-0401', '12 Cedar Street', 'ACTIVE', 'Seasonal allergies', 'Taylor Morgan, 555-0499', 1, 3),
    (2, 'PAT-4002', 'Jamie Brooks', '1968-02-04', 'F', '555-0402', '88 Lake Avenue', 'ACTIVE', 'Hypertension', 'Casey Brooks, 555-0498', 2, NULL);

INSERT INTO TREATS (doctor_id, patient_no, hours_per_week) VALUES
    (1, 1, 1.5), (2, 2, 1.0), (1, 2, 0.5);

INSERT INTO VITALS (recorded_at, temperature, heart_rate, systolic, diastolic, recorded_by, patient_no) VALUES
    (CURRENT_TIMESTAMP, 37.0, 78, 122, 80, 2, 1),
    (CURRENT_TIMESTAMP, 36.8, 84, 138, 88, 2, 2);

INSERT INTO ROOM (room_id, location, room_number, bed_count, status, type, department_id) VALUES
    (1, 'North Pavilion, ED', 'ED-01', 2, 'AVAILABLE', 'EXAM', 1),
    (2, 'North Pavilion, IM', 'IM-12', 1, 'AVAILABLE', 'CONSULT', 2);

INSERT INTO ROOM_RESERVATION
    (reservation_id, start_datetime, end_datetime, purpose, room_type_needed, room_id, doctor_id, patient_no)
VALUES
    (1, DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 2 DAY),
        DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 2 DAY) + INTERVAL 1 HOUR,
        'Demo examination', 'EXAM', 1, 1, 1);

INSERT INTO ADMISSION
    (admission_id, admission_date, status, reason, patient_no, department_id, room_id)
VALUES
    (1, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 1 DAY), 'ADMITTED', 'Observation after acute symptoms', 1, 1, 1),
    (2, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 10 DAY), 'DISCHARGED', 'Blood pressure monitoring', 2, 2, 2);
UPDATE ADMISSION SET discharge_date = DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 8 DAY) WHERE admission_id = 2;

INSERT INTO APPOINTMENT
    (appointment_id, scheduled_at, fee, reason, status, doctor_id, patient_no)
VALUES
    (1, DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 1 DAY), 150.00, 'Follow-up assessment', 'CONFIRMED', 1, 1),
    (2, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 2 DAY), 95.00, 'Routine consultation', 'COMPLETED', 2, 2),
    (3, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 5 DAY), 120.00, 'Urgent care visit', 'CANCELLED', 1, 2),
    (4, DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 1 DAY), 80.00, 'Pending review', 'PENDING', 2, 1);

INSERT INTO PAYMENT (payment_id, method, status, amount, appointment_id) VALUES
    (1, 'CARD', 'PAID', 150.00, 1),
    (2, 'INSURANCE', 'PAID', 95.00, 2),
    (3, 'CARD', 'PAID', 120.00, 3),
    (4, 'CASH', 'PENDING', 80.00, 4);

INSERT INTO CANCELLATION (cancellation_id, reason, cancel_datetime, appointment_id) VALUES
    (1, 'Patient requested rescheduling', CURRENT_TIMESTAMP, 3);
INSERT INTO REFUND (refund_id, refund_date, amount, status, payment_id, cancellation_id) VALUES
    (1, CURRENT_DATE, 120.00, 'PROCESSED', 3, 1);

INSERT INTO MEDICATION (medication_id, name, generic_name, form, strength) VALUES
    (1, 'Acetaminophen', 'Paracetamol', 'Tablet', '500 mg'),
    (2, 'Lisinopril', 'Lisinopril', 'Tablet', '10 mg'),
    (3, 'Cetirizine', 'Cetirizine', 'Tablet', '10 mg');

INSERT INTO PRESCRIPTION (prescription_id, prescription_date, notes, doctor_id, patient_no) VALUES
    (1, CURRENT_DATE, 'Take with water; review at follow-up.', 1, 1),
    (2, CURRENT_DATE, 'Continue blood pressure monitoring.', 2, 2);
INSERT INTO PRESCRIPTION_ITEM
    (prescription_id, line_no, dose, frequency_per_day, start_date, end_date, medication_id)
VALUES
    (1, 1, '1 tablet', 3, CURRENT_DATE, DATE_ADD(CURRENT_DATE, INTERVAL 5 DAY), 1),
    (1, 2, '1 tablet', 1, CURRENT_DATE, NULL, 3),
    (2, 1, '1 tablet', 1, CURRENT_DATE, NULL, 2),
    (2, 2, '1 tablet', 3, CURRENT_DATE, DATE_ADD(CURRENT_DATE, INTERVAL 5 DAY), 1);

INSERT INTO UPLOADED_FILE
    (file_id, file_path, description, file_type, file_name, size_kb, user_id)
VALUES
    (1, 'demo/alex-morgan-labs.pdf', 'Sample lab document metadata', 'application/pdf', 'labs.pdf', 128.50, 3);

INSERT INTO CONTACT_REQUEST
    (request_id, full_name, email, phone, subject, message, handled_by, handled_by_user_id)
VALUES
    (1, 'Avery Morgan', 'avery@example.test', '555-0450', 'Appointment question',
        'Please confirm the follow-up appointment time.', NULL, 2);

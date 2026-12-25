# Clinic Information System — Data Dictionary

Types, nullability, and constraints below are taken from `schema.sql`. Primary-key columns are `NOT NULL` by definition. The referenced file defines 20 InnoDB tables with the database/table character set `utf8mb4`.

## Organization & Users

### `DEPARTMENT`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `department_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Department identifier. |
| `code` | `VARCHAR(20)` | NOT NULL | UNIQUE | Short department code. |
| `name` | `VARCHAR(120)` | NOT NULL | UNIQUE | Department name. |
| `chair_doctor_id` | `INT` | NULL | FK → `DOCTOR.doctor_id`; `ON DELETE SET NULL` | Optional chair doctor; FK is added after `DOCTOR` is created. |
| `mgmt_start` | `DATE` | NULL | — | Department management start date. |

### `DEPARTMENT_LOCATION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `department_id` | `INT` | NOT NULL | Composite PK; FK → `DEPARTMENT.department_id`, `ON DELETE CASCADE` | Department containing this location. |
| `code` | `VARCHAR(30)` | NOT NULL | Composite PK with `department_id` | Location code within a department. |
| `building` | `VARCHAR(100)` | NOT NULL | — | Building name. |
| `floor_wing` | `VARCHAR(100)` | NOT NULL | — | Floor or wing description. |

### `USER_ACCOUNT`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `user_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | User account identifier. |
| `username` | `VARCHAR(80)` | NOT NULL | UNIQUE | Login name. |
| `password_hash` | `VARCHAR(255)` | NOT NULL | — | Stored password hash; hash algorithm is not specified in the schema. |
| `email` | `VARCHAR(255)` | NOT NULL | UNIQUE | Account email address. |
| `role` | `VARCHAR(30)` | NOT NULL | CHECK: `ADMIN`, `DOCTOR`, `STAFF`, or `PATIENT` | Account role. |
| `full_name` | `VARCHAR(150)` | NOT NULL | — | Account holder name. |

### `DOCTOR`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `doctor_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Doctor identifier. |
| `ssn` | `VARCHAR(32)` | NOT NULL | UNIQUE | Doctor SSN value. |
| `name` | `VARCHAR(150)` | NOT NULL | — | Doctor name. |
| `birth_date` | `DATE` | NOT NULL | — | Date of birth. |
| `sex` | `VARCHAR(20)` | NOT NULL | — | Sex value; allowed values are not constrained by the schema. |
| `phone` | `VARCHAR(32)` | NULL | — | Contact phone. |
| `specialty` | `VARCHAR(120)` | NOT NULL | — | Medical specialty. |
| `degree` | `VARCHAR(100)` | NULL | — | Degree. |
| `license_no` | `VARCHAR(80)` | NOT NULL | UNIQUE | Professional license number. |
| `contract_hours` | `DECIMAL(6,2)` | NOT NULL | DEFAULT `0`; CHECK `>= 0` | Contract hours. |
| `department_id` | `INT` | NOT NULL | FK → `DEPARTMENT.department_id` | Doctor's department. |
| `work_start_date` | `DATE` | NOT NULL | — | Work start date. |
| `user_id` | `INT` | NULL | UNIQUE; FK → `USER_ACCOUNT.user_id`, `ON DELETE SET NULL` | Login account of the doctor; `NULL` when the doctor has no account. |

### `STAFF`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `staff_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Staff identifier. |
| `ssn` | `VARCHAR(32)` | NOT NULL | UNIQUE | Staff SSN value. |
| `name` | `VARCHAR(150)` | NOT NULL | — | Staff name. |
| `job_title` | `VARCHAR(100)` | NOT NULL | — | Job title. |
| `phone` | `VARCHAR(32)` | NULL | — | Contact phone. |
| `department_id` | `INT` | NOT NULL | FK → `DEPARTMENT.department_id` | Staff department. |

## Clinical Records & Vitals

### `PATIENT`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `patient_no` | `INT AUTO_INCREMENT` | NOT NULL | PK | Patient identifier. |
| `ssn` | `VARCHAR(32)` | NOT NULL | UNIQUE | Patient SSN value. |
| `name` | `VARCHAR(150)` | NOT NULL | — | Patient name. |
| `birth_date` | `DATE` | NOT NULL | — | Date of birth. |
| `sex` | `VARCHAR(20)` | NOT NULL | — | Sex value; allowed values are not constrained by the schema. |
| `phone` | `VARCHAR(32)` | NULL | — | Contact phone. |
| `address` | `VARCHAR(500)` | NULL | — | Address. |
| `current_status` | `VARCHAR(30)` | NOT NULL | DEFAULT `ACTIVE`; CHECK: `ACTIVE`, `INACTIVE`, or `DECEASED` | Current patient status. |
| `medical_history` | `TEXT` | NULL | — | Medical-history text. |
| `emerg_contact` | `VARCHAR(255)` | NULL | — | Emergency-contact information. |
| `department_id` | `INT` | NOT NULL | FK → `DEPARTMENT.department_id` | Associated department. |
| `user_id` | `INT` | NULL | UNIQUE; FK → `USER_ACCOUNT.user_id`, `ON DELETE SET NULL` | Optional linked account; unique when non-NULL. |

### `TREATS`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `doctor_id` | `INT` | NOT NULL | Composite PK; FK → `DOCTOR.doctor_id`, `ON DELETE CASCADE` | Treating doctor. |
| `patient_no` | `INT` | NOT NULL | Composite PK; FK → `PATIENT.patient_no`, `ON DELETE CASCADE` | Treated patient. |
| `hours_per_week` | `DECIMAL(6,2)` | NOT NULL | DEFAULT `0`; CHECK `>= 0` | Treatment hours per week. |

### `VITALS`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `vital_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Vitals-record identifier. |
| `recorded_at` | `DATETIME` | NOT NULL | DEFAULT `CURRENT_TIMESTAMP`; INDEX `ix_vitals_patient_time` with `patient_no` | Recording timestamp. |
| `temperature` | `DECIMAL(4,1)` | NOT NULL | CHECK `> 0 AND <= 50` | Temperature reading. |
| `heart_rate` | `SMALLINT UNSIGNED` | NOT NULL | — | Heart-rate reading. |
| `systolic` | `SMALLINT UNSIGNED` | NOT NULL | — | Systolic blood-pressure reading. |
| `diastolic` | `SMALLINT UNSIGNED` | NOT NULL | — | Diastolic blood-pressure reading. |
| `recorded_by` | `INT` | NULL | FK → `USER_ACCOUNT.user_id`, `ON DELETE SET NULL` | Optional recording user. |
| `patient_no` | `INT` | NOT NULL | FK → `PATIENT.patient_no`, `ON DELETE CASCADE`; INDEX `ix_vitals_patient_time` with `recorded_at` | Patient associated with the reading. |

## Rooms & Admissions

### `ROOM`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `room_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Room identifier. |
| `location` | `VARCHAR(150)` | NOT NULL | — | Room location description. |
| `room_number` | `VARCHAR(30)` | NOT NULL | UNIQUE with `department_id` | Room number within its department. |
| `bed_count` | `SMALLINT UNSIGNED` | NOT NULL | DEFAULT `1`; CHECK `> 0` | Number of beds. |
| `status` | `VARCHAR(30)` | NOT NULL | DEFAULT `AVAILABLE`; CHECK: `AVAILABLE`, `RESERVED`, or `MAINTENANCE` | Room status. |
| `type` | `VARCHAR(50)` | NOT NULL | — | Room type. |
| `department_id` | `INT` | NOT NULL | FK → `DEPARTMENT.department_id`; UNIQUE with `room_number` | Owning department. |

### `ROOM_RESERVATION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `reservation_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Reservation identifier. |
| `start_datetime` | `DATETIME` | NOT NULL | INDEX `ix_reservation_room_time` with `room_id`, `end_datetime` | Reservation start. |
| `end_datetime` | `DATETIME` | NOT NULL | CHECK `> start_datetime`; INDEX `ix_reservation_room_time` with `room_id`, `start_datetime` | Reservation end. |
| `purpose` | `VARCHAR(500)` | NOT NULL | — | Reservation purpose. |
| `room_type_needed` | `VARCHAR(50)` | NULL | — | Requested room type. |
| `room_id` | `INT` | NOT NULL | FK → `ROOM.room_id`; INDEX `ix_reservation_room_time` with date columns | Reserved room. |
| `doctor_id` | `INT` | NULL | FK → `DOCTOR.doctor_id`, `ON DELETE SET NULL` | Optional associated doctor. |
| `patient_no` | `INT` | NULL | FK → `PATIENT.patient_no`, `ON DELETE SET NULL` | Optional associated patient. |

### `ADMISSION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `admission_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Admission identifier. |
| `admission_date` | `DATETIME` | NOT NULL | DEFAULT `CURRENT_TIMESTAMP` | Admission timestamp. |
| `discharge_date` | `DATETIME` | NULL | CHECK: NULL or `>= admission_date` | Discharge timestamp. |
| `status` | `VARCHAR(30)` | NOT NULL | DEFAULT `ADMITTED`; CHECK: `ADMITTED`, `DISCHARGED`, or `TRANSFERRED` | Admission status. |
| `reason` | `VARCHAR(500)` | NOT NULL | — | Admission reason. |
| `patient_no` | `INT` | NOT NULL | FK → `PATIENT.patient_no` | Admitted patient. |
| `department_id` | `INT` | NOT NULL | FK → `DEPARTMENT.department_id` | Admission department. |
| `room_id` | `INT` | NULL | FK → `ROOM.room_id`, `ON DELETE SET NULL`; INDEX `ix_admission_room` with `status` | Room the patient occupies during the admission; `NULL` when no room is assigned. |

## Appointments & Billing

### `APPOINTMENT`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `appointment_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Appointment identifier. |
| `scheduled_at` | `DATETIME` | NOT NULL | INDEX `ix_appointment_doctor_time` with `doctor_id`, `status` | Scheduled date and time. |
| `fee` | `DECIMAL(10,2)` | NOT NULL | CHECK `>= 0` | Appointment fee. |
| `reason` | `VARCHAR(500)` | NOT NULL | — | Appointment reason. |
| `status` | `VARCHAR(30)` | NOT NULL | DEFAULT `PENDING`; CHECK: `PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`, or `FAILED`; INDEX `ix_appointment_doctor_time` | Appointment status. |
| `doctor_id` | `INT` | NOT NULL | FK → `DOCTOR.doctor_id`; INDEX `ix_appointment_doctor_time` with date/status | Assigned doctor. |
| `patient_no` | `INT` | NOT NULL | FK → `PATIENT.patient_no`; INDEX `ix_appointment_patient` | Appointment patient. |

### `CANCELLATION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `cancellation_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Cancellation identifier. |
| `reason` | `VARCHAR(500)` | NOT NULL | — | Cancellation reason. |
| `cancel_datetime` | `DATETIME` | NOT NULL | DEFAULT `CURRENT_TIMESTAMP` | Cancellation timestamp. |
| `appointment_id` | `INT` | NOT NULL | UNIQUE; FK → `APPOINTMENT.appointment_id` | Cancelled appointment; at most one cancellation row per appointment. |

### `PAYMENT`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `payment_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Payment identifier. |
| `method` | `VARCHAR(30)` | NOT NULL | — | Payment method. The application accepts `CASH`, `CARD` or `INSURANCE`; the schema does not constrain it. |
| `status` | `VARCHAR(30)` | NOT NULL | CHECK: `PENDING`, `PAID`, `FAILED`, or `REFUNDED`; INDEX `ix_payment_appointment_status` with `appointment_id` | Payment status. |
| `amount` | `DECIMAL(10,2)` | NOT NULL | CHECK `> 0` | Payment amount. |
| `appointment_id` | `INT` | NOT NULL | FK → `APPOINTMENT.appointment_id`; INDEX `ix_payment_appointment_status` with `status` | Payment appointment. |

### `REFUND`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `refund_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Refund identifier. |
| `refund_date` | `DATE` | NOT NULL | — | Refund date. |
| `amount` | `DECIMAL(10,2)` | NOT NULL | CHECK `> 0` | Refund amount. |
| `status` | `VARCHAR(30)` | NOT NULL | CHECK: `PENDING`, `PROCESSED`, or `FAILED` | Refund status. |
| `payment_id` | `INT` | NOT NULL | FK → `PAYMENT.payment_id` | Refunded payment. |
| `cancellation_id` | `INT` | NOT NULL | FK → `CANCELLATION.cancellation_id` | Associated cancellation. |

## Prescriptions & Medications

### `MEDICATION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `medication_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Medication identifier. |
| `name` | `VARCHAR(150)` | NOT NULL | UNIQUE with `strength`, `form` | Medication name. |
| `generic_name` | `VARCHAR(150)` | NULL | — | Generic name. |
| `form` | `VARCHAR(80)` | NOT NULL | UNIQUE with `name`, `strength` | Medication form. |
| `strength` | `VARCHAR(80)` | NOT NULL | UNIQUE with `name`, `form` | Medication strength. |

### `PRESCRIPTION`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `prescription_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Prescription identifier. |
| `prescription_date` | `DATE` | NOT NULL | DEFAULT `(CURRENT_DATE)` | Prescription date. |
| `notes` | `TEXT` | NULL | — | Prescription notes. |
| `doctor_id` | `INT` | NOT NULL | FK → `DOCTOR.doctor_id` | Prescribing doctor. |
| `patient_no` | `INT` | NOT NULL | FK → `PATIENT.patient_no`; INDEX `ix_prescription_patient` | Prescription patient. |

### `PRESCRIPTION_ITEM`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `prescription_id` | `INT` | NOT NULL | Composite PK; FK → `PRESCRIPTION.prescription_id`, `ON DELETE CASCADE` | Parent prescription. |
| `line_no` | `SMALLINT UNSIGNED` | NOT NULL | Composite PK with `prescription_id` | Line number within the prescription. |
| `dose` | `VARCHAR(100)` | NOT NULL | — | Prescribed dose text. |
| `frequency_per_day` | `TINYINT UNSIGNED` | NOT NULL | CHECK `> 0` | Doses per day. |
| `start_date` | `DATE` | NOT NULL | CHECK with `end_date` | Medication start date. |
| `end_date` | `DATE` | NULL | CHECK: NULL or `>= start_date` | Optional medication end date. |
| `medication_id` | `INT` | NOT NULL | FK → `MEDICATION.medication_id`; INDEX `ix_prescription_item_medication` | Prescribed medication. |

## Uploads & Requests

### `UPLOADED_FILE`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `file_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Uploaded-file metadata identifier. |
| `file_path` | `VARCHAR(500)` | NOT NULL | — | File path value. |
| `description` | `TEXT` | NULL | — | File description. |
| `file_type` | `VARCHAR(100)` | NOT NULL | — | File-type value; allowed values are not constrained by the schema. |
| `file_name` | `VARCHAR(255)` | NOT NULL | — | File name. |
| `uploaded_at` | `DATETIME` | NOT NULL | DEFAULT `CURRENT_TIMESTAMP`; INDEX `ix_upload_user_time` with `user_id` | Upload timestamp. |
| `size_kb` | `DECIMAL(12,2)` | NOT NULL | CHECK `>= 0` | File size in kilobytes. |
| `user_id` | `INT` | NOT NULL | FK → `USER_ACCOUNT.user_id`; INDEX `ix_upload_user_time` with `uploaded_at` | Uploading account. |

### `CONTACT_REQUEST`

| Column | Type | Nullability | Key / Constraint | Description |
|---|---|---|---|---|
| `request_id` | `INT AUTO_INCREMENT` | NOT NULL | PK | Contact-request identifier. |
| `full_name` | `VARCHAR(150)` | NOT NULL | — | Requester's name. |
| `email` | `VARCHAR(255)` | NOT NULL | — | Requester's email value; format is not constrained by the schema. |
| `phone` | `VARCHAR(32)` | NULL | — | Requester's phone. |
| `subject` | `VARCHAR(200)` | NOT NULL | — | Request subject. |
| `message` | `TEXT` | NOT NULL | — | Request message. |
| `submitted_at` | `DATETIME` | NOT NULL | DEFAULT `CURRENT_TIMESTAMP`; INDEX `ix_contact_submitted` | Submission timestamp. |
| `handled_by` | `INT` | NULL | FK → `STAFF.staff_id`, `ON DELETE SET NULL` | Optional linked staff handler. |
| `handled_by_user_id` | `INT` | NULL | FK → `USER_ACCOUNT.user_id`, `ON DELETE SET NULL` | Optional linked account handler; its relation to `handled_by` is not specified. |

## Normalization & Integrity

The schema separates departments, people/accounts, clinical events, billing, and medication records into related InnoDB tables using `utf8mb4`. `TREATS` is a doctor–patient junction table; `DEPARTMENT_LOCATION` has a department-scoped composite key; and `PRESCRIPTION_ITEM` is a prescription-line table with a composite `(prescription_id, line_no)` key. Foreign keys and unique keys prevent orphaned references and duplicate identifiers; checks enforce the listed status domains, positive/nonnegative amounts or counts, and date/temperature rules.

Some business rules are implemented in `queries.py` rather than declared as database constraints: room-row locking, room maintenance/type validation and reservation overlap checks; doctor and patient appointment-overlap checks; rejecting appointments and reservations in the past; accepting one paid payment per appointment, equal to its fee, and none for a cancelled appointment; letting a signed-in doctor act only as their own `DOCTOR` row; and atomic prescription writes. The schema has no reservation-overlap constraint or appointment-duration column; the 30-minute appointment interval is an application rule. The application also limits prescription frequency to 24 per day, while the database check only requires a positive value. The schema does not specify allowed `sex`, payment-method, or file-type values; confirm the meaning of fields before imposing additional domains. It does not require a payment to equal its appointment fee, a refund's cancellation to reference the same appointment as its payment, an appointment's status to agree with its cancellation row, or the doctor's department to match the patient's department. It also does not define a relationship between the two contact-handler columns. Those rules are not inferred here.

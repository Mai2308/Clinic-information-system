CREATE DATABASE IF NOT EXISTS clinic_information
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE clinic_information;

CREATE TABLE DEPARTMENT (
    department_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL UNIQUE,
    chair_doctor_id INT NULL,
    mgmt_start DATE NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE DEPARTMENT_LOCATION (
    department_id INT NOT NULL,
    code VARCHAR(30) NOT NULL,
    building VARCHAR(100) NOT NULL,
    floor_wing VARCHAR(100) NOT NULL,
    PRIMARY KEY (department_id, code),
    CONSTRAINT fk_location_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE USER_ACCOUNT (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    role VARCHAR(30) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    CONSTRAINT chk_user_role CHECK (role IN ('ADMIN', 'DOCTOR', 'STAFF', 'PATIENT'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE DOCTOR (
    doctor_id INT AUTO_INCREMENT PRIMARY KEY,
    ssn VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    birth_date DATE NOT NULL,
    sex VARCHAR(20) NOT NULL,
    phone VARCHAR(32),
    specialty VARCHAR(120) NOT NULL,
    degree VARCHAR(100),
    license_no VARCHAR(80) NOT NULL UNIQUE,
    contract_hours DECIMAL(6,2) NOT NULL DEFAULT 0,
    department_id INT NOT NULL,
    work_start_date DATE NOT NULL,
    user_id INT NULL UNIQUE,
    CONSTRAINT chk_doctor_contract_hours CHECK (contract_hours >= 0),
    CONSTRAINT fk_doctor_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id),
    CONSTRAINT fk_doctor_user FOREIGN KEY (user_id)
        REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE DEPARTMENT
    ADD CONSTRAINT fk_department_chair FOREIGN KEY (chair_doctor_id)
    REFERENCES DOCTOR(doctor_id) ON DELETE SET NULL;

CREATE TABLE STAFF (
    staff_id INT AUTO_INCREMENT PRIMARY KEY,
    ssn VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    job_title VARCHAR(100) NOT NULL,
    phone VARCHAR(32),
    department_id INT NOT NULL,
    CONSTRAINT fk_staff_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE PATIENT (
    patient_no INT AUTO_INCREMENT PRIMARY KEY,
    ssn VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    birth_date DATE NOT NULL,
    sex VARCHAR(20) NOT NULL,
    phone VARCHAR(32),
    address VARCHAR(500),
    current_status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
    medical_history TEXT,
    emerg_contact VARCHAR(255),
    department_id INT NOT NULL,
    user_id INT NULL UNIQUE,
    CONSTRAINT chk_patient_status CHECK (current_status IN ('ACTIVE', 'INACTIVE', 'DECEASED')),
    CONSTRAINT fk_patient_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id),
    CONSTRAINT fk_patient_user FOREIGN KEY (user_id)
        REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE TREATS (
    doctor_id INT NOT NULL,
    patient_no INT NOT NULL,
    hours_per_week DECIMAL(6,2) NOT NULL DEFAULT 0,
    PRIMARY KEY (doctor_id, patient_no),
    CONSTRAINT chk_treats_hours CHECK (hours_per_week >= 0),
    CONSTRAINT fk_treats_doctor FOREIGN KEY (doctor_id)
        REFERENCES DOCTOR(doctor_id) ON DELETE CASCADE,
    CONSTRAINT fk_treats_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE VITALS (
    vital_id INT AUTO_INCREMENT PRIMARY KEY,
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    temperature DECIMAL(4,1) NOT NULL,
    heart_rate SMALLINT UNSIGNED NOT NULL,
    systolic SMALLINT UNSIGNED NOT NULL,
    diastolic SMALLINT UNSIGNED NOT NULL,
    recorded_by INT NULL,
    patient_no INT NOT NULL,
    CONSTRAINT chk_vitals_temperature CHECK (temperature > 0 AND temperature <= 50),
    CONSTRAINT fk_vitals_user FOREIGN KEY (recorded_by)
        REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL,
    CONSTRAINT fk_vitals_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no) ON DELETE CASCADE,
    INDEX ix_vitals_patient_time (patient_no, recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE ROOM (
    room_id INT AUTO_INCREMENT PRIMARY KEY,
    location VARCHAR(150) NOT NULL,
    room_number VARCHAR(30) NOT NULL,
    bed_count SMALLINT UNSIGNED NOT NULL DEFAULT 1,
    status VARCHAR(30) NOT NULL DEFAULT 'AVAILABLE',
    type VARCHAR(50) NOT NULL,
    department_id INT NOT NULL,
    UNIQUE KEY uq_room_department_number (department_id, room_number),
    CONSTRAINT chk_room_status CHECK (status IN ('AVAILABLE', 'RESERVED', 'MAINTENANCE')),
    CONSTRAINT chk_room_beds CHECK (bed_count > 0),
    CONSTRAINT fk_room_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE ROOM_RESERVATION (
    reservation_id INT AUTO_INCREMENT PRIMARY KEY,
    start_datetime DATETIME NOT NULL,
    end_datetime DATETIME NOT NULL,
    purpose VARCHAR(500) NOT NULL,
    room_type_needed VARCHAR(50),
    room_id INT NOT NULL,
    doctor_id INT NULL,
    patient_no INT NULL,
    CONSTRAINT chk_reservation_range CHECK (end_datetime > start_datetime),
    CONSTRAINT fk_reservation_room FOREIGN KEY (room_id)
        REFERENCES ROOM(room_id),
    CONSTRAINT fk_reservation_doctor FOREIGN KEY (doctor_id)
        REFERENCES DOCTOR(doctor_id) ON DELETE SET NULL,
    CONSTRAINT fk_reservation_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no) ON DELETE SET NULL,
    INDEX ix_reservation_room_time (room_id, start_datetime, end_datetime)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE ADMISSION (
    admission_id INT AUTO_INCREMENT PRIMARY KEY,
    admission_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    discharge_date DATETIME NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ADMITTED',
    reason VARCHAR(500) NOT NULL,
    patient_no INT NOT NULL,
    department_id INT NOT NULL,
    room_id INT NULL,
    CONSTRAINT chk_admission_dates CHECK (discharge_date IS NULL OR discharge_date >= admission_date),
    CONSTRAINT chk_admission_status CHECK (status IN ('ADMITTED', 'DISCHARGED', 'TRANSFERRED')),
    CONSTRAINT fk_admission_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no),
    CONSTRAINT fk_admission_department FOREIGN KEY (department_id)
        REFERENCES DEPARTMENT(department_id),
    CONSTRAINT fk_admission_room FOREIGN KEY (room_id)
        REFERENCES ROOM(room_id) ON DELETE SET NULL,
    INDEX ix_admission_room (room_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE APPOINTMENT (
    appointment_id INT AUTO_INCREMENT PRIMARY KEY,
    scheduled_at DATETIME NOT NULL,
    fee DECIMAL(10,2) NOT NULL,
    reason VARCHAR(500) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    doctor_id INT NOT NULL,
    patient_no INT NOT NULL,
    CONSTRAINT chk_appointment_fee CHECK (fee >= 0),
    CONSTRAINT chk_appointment_status CHECK (status IN ('PENDING', 'CONFIRMED', 'COMPLETED', 'CANCELLED', 'FAILED')),
    CONSTRAINT fk_appointment_doctor FOREIGN KEY (doctor_id)
        REFERENCES DOCTOR(doctor_id),
    CONSTRAINT fk_appointment_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no),
    INDEX ix_appointment_doctor_time (doctor_id, scheduled_at, status),
    INDEX ix_appointment_patient (patient_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE CANCELLATION (
    cancellation_id INT AUTO_INCREMENT PRIMARY KEY,
    reason VARCHAR(500) NOT NULL,
    cancel_datetime DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    appointment_id INT NOT NULL UNIQUE,
    CONSTRAINT fk_cancellation_appointment FOREIGN KEY (appointment_id)
        REFERENCES APPOINTMENT(appointment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE PAYMENT (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    method VARCHAR(30) NOT NULL,
    status VARCHAR(30) NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    appointment_id INT NOT NULL,
    CONSTRAINT chk_payment_status CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'REFUNDED')),
    CONSTRAINT chk_payment_amount CHECK (amount > 0),
    CONSTRAINT fk_payment_appointment FOREIGN KEY (appointment_id)
        REFERENCES APPOINTMENT(appointment_id),
    INDEX ix_payment_appointment_status (appointment_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE REFUND (
    refund_id INT AUTO_INCREMENT PRIMARY KEY,
    refund_date DATE NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    payment_id INT NOT NULL,
    cancellation_id INT NOT NULL,
    CONSTRAINT chk_refund_amount CHECK (amount > 0),
    CONSTRAINT chk_refund_status CHECK (status IN ('PENDING', 'PROCESSED', 'FAILED')),
    CONSTRAINT fk_refund_payment FOREIGN KEY (payment_id)
        REFERENCES PAYMENT(payment_id),
    CONSTRAINT fk_refund_cancellation FOREIGN KEY (cancellation_id)
        REFERENCES CANCELLATION(cancellation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE MEDICATION (
    medication_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    generic_name VARCHAR(150),
    form VARCHAR(80) NOT NULL,
    strength VARCHAR(80) NOT NULL,
    UNIQUE KEY uq_medication_details (name, strength, form)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE PRESCRIPTION (
    prescription_id INT AUTO_INCREMENT PRIMARY KEY,
    prescription_date DATE NOT NULL DEFAULT (CURRENT_DATE),
    notes TEXT,
    doctor_id INT NOT NULL,
    patient_no INT NOT NULL,
    CONSTRAINT fk_prescription_doctor FOREIGN KEY (doctor_id)
        REFERENCES DOCTOR(doctor_id),
    CONSTRAINT fk_prescription_patient FOREIGN KEY (patient_no)
        REFERENCES PATIENT(patient_no),
    INDEX ix_prescription_patient (patient_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE PRESCRIPTION_ITEM (
    prescription_id INT NOT NULL,
    line_no SMALLINT UNSIGNED NOT NULL,
    dose VARCHAR(100) NOT NULL,
    frequency_per_day TINYINT UNSIGNED NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    medication_id INT NOT NULL,
    PRIMARY KEY (prescription_id, line_no),
    CONSTRAINT chk_prescription_frequency CHECK (frequency_per_day > 0),
    CONSTRAINT chk_prescription_item_dates CHECK (end_date IS NULL OR end_date >= start_date),
    CONSTRAINT fk_item_prescription FOREIGN KEY (prescription_id)
        REFERENCES PRESCRIPTION(prescription_id) ON DELETE CASCADE,
    CONSTRAINT fk_item_medication FOREIGN KEY (medication_id)
        REFERENCES MEDICATION(medication_id),
    INDEX ix_prescription_item_medication (medication_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE UPLOADED_FILE (
    file_id INT AUTO_INCREMENT PRIMARY KEY,
    file_path VARCHAR(500) NOT NULL,
    description TEXT,
    file_type VARCHAR(100) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    size_kb DECIMAL(12,2) NOT NULL,
    user_id INT NOT NULL,
    CONSTRAINT chk_upload_size CHECK (size_kb >= 0),
    CONSTRAINT fk_upload_user FOREIGN KEY (user_id)
        REFERENCES USER_ACCOUNT(user_id),
    INDEX ix_upload_user_time (user_id, uploaded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE CONTACT_REQUEST (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL,
    phone VARCHAR(32),
    subject VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handled_by INT NULL,
    handled_by_user_id INT NULL,
    CONSTRAINT fk_contact_staff FOREIGN KEY (handled_by)
        REFERENCES STAFF(staff_id) ON DELETE SET NULL,
    CONSTRAINT fk_contact_user FOREIGN KEY (handled_by_user_id)
        REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL,
    INDEX ix_contact_submitted (submitted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

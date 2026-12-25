# User Guide

This guide explains how to use the Clinic Information System. To install and start it, follow [README.md](README.md) first.

## 1. Sign in

1. Open <http://127.0.0.1:8000/login>.
2. Enter a username and password. The demo accounts are listed on the login page.
3. Select **Sign in**. The menu shows only the pages your role can use.

To leave, select **Sign out**. You are signed out automatically after 8 hours.

| Role | Demo account | Pages |
|---|---|---|
| Patient | `patient.demo` | Patient portal |
| Doctor | `doctor.demo` | Reports, Appointments, Rooms, Prescriptions |
| Staff | `staff.demo` | Reports, Appointments, Patient intake |
| Admin | `admin.demo` | Reports, Appointments, Patient intake, Rooms, Prescriptions, Accounts |

The home page and **Contact** are open to everyone.

### Create an account

- **New patient:** on the login page, select **Create an account**, fill in the form, then sign in. If the clinic already has your record, ask the clinic to create your account.
- **Doctor, staff, admin or existing patient:** an admin opens **Accounts**, fills in the details and chooses the role. For a doctor or a patient, the admin also chooses their record.

### Send a message to the clinic

Open **Contact**, write your message and select **Send message**. Staff and admins see the received messages on the same page.

## 2. Patient

### Book an appointment

1. Open **Patient portal**.
2. Choose a doctor, a date and time, and write the reason. Fill in the whole time, including AM or PM.
3. Select **Book appointment**.

The result appears in a message at the top of the page. The new appointment is listed with the status **PENDING** and a fee of $75.

### Cancel an appointment and ask for a refund

1. Find the appointment in the **Appointments** table.
2. Select **Cancel** and confirm.
3. If the appointment was paid, select **Request refund**. The refund status becomes **PENDING**.

### See your prescriptions

They are in the **Prescriptions** table at the bottom of the portal, with the dose, the frequency and the dates.

## 3. Staff

### Register a new patient

1. Open **Patient intake**.
2. Fill in the patient details and the vitals: temperature, heart rate, and systolic and diastolic blood pressure.
3. If the patient is being admitted, tick **Create an admission**, write the reason, and choose a room if needed. The room must belong to the patient's department.
4. Select **Create patient**, and keep the patient number that appears.

### Book, take a payment or cancel for a patient

Open **Appointments**.

- **Book:** choose the patient, the doctor, the date and time, the fee and the reason, then select **Book appointment**.
- **Take a payment:** in the table, choose the method and select **Record payment**. The full fee is recorded, and an appointment can be paid only once.
- **Cancel:** select **Cancel** and write the reason. If the appointment was paid, the refund is recorded automatically.

## 4. Doctor

The **Appointments** page shows doctors the scheduled visits. Patients and staff do the booking.

### Write a prescription

1. Open **Prescriptions**.
2. Enter your doctor ID and the patient number. The demo doctor's ID is `1`.
3. Add each medicine: medication ID, dose, times per day, start date, and an optional end date. Select **Add item** for another medicine.
4. Select **Create prescription**.

If one medicine is not valid, nothing is saved. The demo medicines are `1` Acetaminophen, `2` Lisinopril and `3` Cetirizine.

### Reserve a room

1. Open **Rooms**.
2. Choose a room, the start and end times, and write the purpose.
3. Select **Reserve room**.

## 5. Reports

Staff, doctors and admins can open **Reports**.

1. Enter a department ID (`1` Emergency, `2` Internal Medicine), or leave it empty for all departments.
2. Select **Load reports**.

The appointment lists cover the last 30 days up to today, so future appointments do not appear there. The page shows all seven reports.

## 6. Messages you may see

| Message | What to do |
|---|---|
| Appointment time cannot be in the past | Choose a later date or time |
| Doctor already has an appointment in this 30-minute slot | Choose another time or doctor |
| Patient already has an appointment in this 30-minute slot | Choose another time |
| Room is already reserved during that time range | Choose another time or room |
| Room is under maintenance and cannot be reserved | Choose another room |
| Requested room type does not match the selected room | Change the type or the room |
| Doctors can only act as themselves | Use your own doctor ID |
| Payment amount must equal the appointment fee | Enter the exact fee |
| This appointment is already paid | No second payment is needed |
| This username or email is already used | Choose another username or email |
| A patient record with this SSN already exists | Ask the clinic to create your account |

All data in the system is synthetic. Do not enter real patient information.

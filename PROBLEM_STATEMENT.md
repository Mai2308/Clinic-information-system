# Problem Statement, Scope and Use Cases

## 1. Problem

A clinic works with patients, doctors, rooms, prescriptions and payments every day. When these records are kept in separate places:

- the same patient details are repeated and stop matching;
- two people can be given the same doctor or the same room at the same time;
- questions such as "which appointments are unpaid?" need manual counting.

This project stores the records in one relational database and gives each user a web page for their own work.

## 2. Scope

**Included:** patient records and vitals, doctors and departments, doctor-patient treatment, appointments, simulated payments, cancellations and refunds, admissions, prescriptions, room reservations, sign-up and role-based sign-in, a contact form, and seven reports.

**Departments:** the sample data contains the Emergency Department and Internal Medicine. The selected department is the **Emergency Department**, because it uses most parts of the database: rooms, admissions, prescriptions and payments. Internal Medicine is included to show that the design supports more than one department.

**Not included:** real payments, storing uploaded files (only their details are saved), and pages for editing or deleting saved records.

## 3. User roles

| Role | Main work |
|---|---|
| Visitor | Opens the home page, creates a patient account and sends a contact message |
| Patient | Books and cancels own appointments, requests refunds, views own prescriptions |
| Staff | Registers patients, books appointments, records payments and cancellations, views reports |
| Doctor | Writes prescriptions, reserves rooms, books appointments, views reports |
| Admin | Does everything staff and doctors do, for any doctor, and creates user accounts |

## 4. Assumptions

1. All data is synthetic, and payments and refunds are simulated.
2. An appointment takes 30 minutes.
3. An appointment is paid once, in full.
4. An appointment booked by a patient costs a fixed $75.
5. A patient belongs to one department at a time.
6. A room reservation blocks the room only between its start and end times. Another reservation may start exactly when it ends.
7. One cancellation can lead to more than one refund, one for each paid payment.
8. A patient or doctor may exist without a login account.

## 5. Use cases

| ID | Use case | Actor | Main steps | If something is wrong |
|---|---|---|---|---|
| UC-01 | Sign in | All users | Enter username and password; the system opens the pages for that role | Wrong details: sign-in is refused |
| UC-02 | Register a patient | Staff | Enter details and vitals; add an admission if needed; save | Repeated SSN: nothing is saved |
| UC-03 | Book an appointment | Patient, staff, doctor | Choose doctor, time and reason; save as PENDING | Past time, or doctor or patient is busy: refused |
| UC-04 | Record a payment | Staff | Choose the appointment; enter the method and amount | Wrong amount, already paid or cancelled: refused |
| UC-05 | Cancel and refund | Patient, staff | Cancel the appointment. Staff cancellation refunds paid payments; a patient requests the refund | Another patient's appointment: not found |
| UC-06 | Write a prescription | Doctor | Choose the patient; add one or more medicines; save together | Medicine does not exist: the whole prescription is rolled back |
| UC-07 | Reserve a room | Doctor | Choose room, start and end times, and purpose | Overlap, maintenance or wrong type: refused |
| UC-08 | View reports | Staff, doctor, admin | Choose a department; load the reports | Patient account: access is refused |
| UC-09 | Create a patient account | Visitor | Enter details, username and password; the system creates the account and the patient record together | Username, email or SSN already used: nothing is saved |
| UC-10 | Create a user account | Admin | Enter details and role; choose the doctor or patient record | Record already has an account: refused |
| UC-11 | Send a contact message | Visitor | Write the message; staff read it on the Contact page | Missing field: not sent |

The tests for these cases are in [Test_Cases.md](Test_Cases.md).

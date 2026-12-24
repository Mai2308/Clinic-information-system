(() => {
  const message = document.getElementById("portal-message");
  const bookingForm = document.getElementById("patient-booking-form");
  const doctorSelect = document.getElementById("patient-doctor");
  const currency = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD"
  });
  const dateTime = new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short"
  });
  const dateOnly = new Intl.DateTimeFormat("en", { dateStyle: "medium" });

  function setMessage(text, kind) {
    message.textContent = text;
    message.className = `alert alert--${kind}`;
  }

  async function request(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: { Accept: "application/json", ...(options.headers || {}) }
    });
    let body = {};
    try {
      body = await response.json();
    } catch {
      body = {};
    }
    if (!response.ok) {
      const detail = Array.isArray(body.detail)
        ? body.detail.map((error) => error.msg).join("; ")
        : body.detail || response.statusText;
      throw new Error(`Request failed (${response.status}): ${detail}`);
    }
    return body;
  }

  function addCell(row, content, className) {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    if (content instanceof Node) cell.append(content);
    else cell.textContent = content == null || content === "" ? "—" : String(content);
    row.append(cell);
  }

  function formatDate(value, formatter) {
    if (!value) return "—";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : formatter.format(parsed);
  }

  function badge(value) {
    const text = value || "—";
    const tone = {
      pending: "amber",
      failed: "red",
      cancelled: "red",
      confirmed: "blue",
      completed: "green",
      paid: "green",
      refunded: "teal",
      processed: "green"
    }[String(text).toLowerCase()] || "slate";
    const element = document.createElement("span");
    element.className = `status-badge status-badge--${tone}`;
    element.textContent = text;
    return element;
  }

  function emptyRow(body, columns, text) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = columns;
    cell.className = "empty-cell";
    cell.textContent = text;
    row.append(cell);
    body.replaceChildren(row);
  }

  function actionButton(label, className, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.textContent = label;
    button.addEventListener("click", handler);
    return button;
  }

  async function performAppointmentAction(button, appointmentId, action) {
    button.disabled = true;
    try {
      let successMessage;
      if (action === "cancel") {
        await request(`/api/patient/appointments/${appointmentId}/cancel`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({})
        });
        successMessage = "Appointment cancelled. If it has a paid payment, you can now request a refund.";
      } else {
        await request(`/api/patient/appointments/${appointmentId}/refund-request`, {
          method: "POST"
        });
        successMessage = "Refund request submitted. Its status is pending clinic review.";
      }
      await loadPortal();
      setMessage(successMessage, "success");
    } catch (error) {
      setMessage(error.message, "error");
      button.disabled = false;
    }
  }

  function renderAppointments(appointments) {
    const body = document.getElementById("patient-appointments-body");
    if (!appointments.length) {
      emptyRow(body, 8, "You do not have any appointments yet.");
      return;
    }
    body.replaceChildren();
    appointments.forEach((appointment) => {
      const row = document.createElement("tr");
      addCell(row, formatDate(appointment.scheduled_at, dateTime), "cell-nowrap");
      addCell(row, appointment.doctor_name);
      addCell(row, appointment.department_name);
      addCell(row, appointment.reason);
      addCell(row, badge(appointment.status));
      const payment = document.createElement("div");
      payment.className = "payment-cell";
      payment.append(badge(appointment.has_paid_payment ? "PAID" : "UNPAID"));
      const fee = document.createElement("span");
      fee.textContent = currency.format(Number(appointment.fee || 0));
      payment.append(fee);
      addCell(row, payment, "cell-nowrap");
      addCell(row, appointment.refund_status
        ? badge(appointment.refund_status)
        : (appointment.status === "CANCELLED" && !appointment.has_paid_payment
          ? "Not eligible"
          : "—"));

      const actions = document.createElement("div");
      actions.className = "portal-actions";
      if (appointment.status !== "CANCELLED") {
        actions.append(actionButton(
          "Cancel",
          "button button--secondary portal-action-button",
          (event) => {
            if (window.confirm("Cancel this appointment?")) {
              performAppointmentAction(event.currentTarget, appointment.appointment_id, "cancel");
            }
          }
        ));
      } else if (appointment.has_paid_payment && !appointment.refund_status) {
        actions.append(actionButton(
          "Request refund",
          "button button--primary portal-action-button",
          (event) => {
            if (window.confirm("Submit a refund request for this paid appointment?")) {
              performAppointmentAction(event.currentTarget, appointment.appointment_id, "refund");
            }
          }
        ));
      }
      addCell(row, actions);
      body.append(row);
    });
  }

  function renderPrescriptions(prescriptions) {
    const body = document.getElementById("patient-prescriptions-body");
    if (!prescriptions.length) {
      emptyRow(body, 7, "No prescriptions are recorded for your account.");
      return;
    }
    body.replaceChildren();
    prescriptions.forEach((prescription) => {
      const row = document.createElement("tr");
      addCell(row, formatDate(prescription.prescription_date, dateOnly), "cell-nowrap");
      addCell(row, prescription.doctor_name);
      addCell(row, prescription.medication_name);
      addCell(row, prescription.dose);
      addCell(row, `${prescription.frequency_per_day} per day`);
      addCell(row, formatDate(prescription.start_date, dateOnly), "cell-nowrap");
      addCell(row, formatDate(prescription.end_date, dateOnly), "cell-nowrap");
      body.append(row);
    });
  }

  async function loadPortal() {
    try {
      const data = await request("/api/patient/portal");
      document.getElementById("patient-number").textContent = data.patient.patient_no;
      const selectedDoctor = doctorSelect.value;
      doctorSelect.replaceChildren(new Option("Choose a doctor…", ""));
      data.doctors.forEach((doctor) => {
        doctorSelect.add(new Option(
          `${doctor.doctor_name} · ${doctor.specialty} · ${doctor.department_name}`,
          doctor.doctor_id
        ));
      });
      if (selectedDoctor) doctorSelect.value = selectedDoctor;
      renderAppointments(data.appointments);
      renderPrescriptions(data.prescriptions);
      setMessage(`Showing appointments and prescriptions for ${data.patient.name}.`, "info");
    } catch (error) {
      setMessage(error.message, "error");
      emptyRow(
        document.getElementById("patient-appointments-body"),
        8,
        "Unable to load appointments."
      );
      emptyRow(
        document.getElementById("patient-prescriptions-body"),
        7,
        "Unable to load prescriptions."
      );
    }
  }

  bookingForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!bookingForm.reportValidity()) return;
    const button = bookingForm.querySelector('[type="submit"]');
    const values = new FormData(bookingForm);
    button.disabled = true;
    setMessage("Booking your appointment…", "info");
    try {
      const result = await request("/api/patient/appointments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          doctor_id: Number(values.get("doctor_id")),
          scheduled_at: values.get("scheduled_at"),
          reason: values.get("reason").trim()
        })
      });
      bookingForm.reset();
      await loadPortal();
      setMessage(
        `Appointment ${result.appointment_id} booked for ${currency.format(Number(result.fee))}; status is pending.`,
        "success"
      );
    } catch (error) {
      setMessage(error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  loadPortal();
})();

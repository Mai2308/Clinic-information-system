// Registration, user accounts, contact form and the appointment desk.
(() => {
  const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

  async function request(url, payload) {
    const response = await fetch(url, payload === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(body.detail)
        ? body.detail.map((item) => `${item.loc[item.loc.length - 1]}: ${item.msg}`).join("; ")
        : body.detail || response.statusText;
      throw new Error(`Request failed (${response.status}): ${detail}`);
    }
    return body;
  }

  function show(element, text, kind) {
    element.textContent = text;
    element.classList.remove("alert--info", "alert--success", "alert--error");
    element.classList.add("alert", `alert--${kind}`);
    element.hidden = false;
  }

  function handleForm(id, submit) {
    const form = document.getElementById(id);
    if (!form) return;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const button = form.querySelector('[type="submit"]');
      const result = form.querySelector(".form-result");
      button.disabled = true;
      try {
        const message = await submit(Object.fromEntries(new FormData(form)));
        form.reset();
        form.dispatchEvent(new Event("cleared"));
        show(result, message, "success");
      } catch (error) {
        show(result, error.message, "error");
      } finally {
        button.disabled = false;
      }
    });
  }

  handleForm("register-form", async (values) => {
    if (values.password !== values.password_confirm) throw new Error("The two passwords do not match.");
    delete values.password_confirm;
    const body = await request("/api/register", {
      ...values,
      phone: values.phone || null,
      department_id: Number(values.department_id)
    });
    return `Account created. Your patient number is ${body.patient_no}. You can now sign in.`;
  });

  handleForm("contact-form", async (values) => {
    await request("/api/contact-requests", { ...values, phone: values.phone || null });
    return "Message sent. The clinic will contact you.";
  });

  const role = document.getElementById("acc-role");
  if (role) {
    const showRecord = () => {
      for (const [name, value] of [["doctor", "DOCTOR"], ["patient", "PATIENT"]]) {
        const active = role.value === value;
        document.getElementById(`${name}-record`).hidden = !active;
        document.getElementById(`acc-${name}`).required = active;
      }
    };
    role.addEventListener("change", showRecord);
    document.getElementById("account-form").addEventListener("cleared", showRecord);
    showRecord();
  }
  handleForm("account-form", async ({ doctor_record, patient_record, ...values }) => {
    const record = { DOCTOR: doctor_record, PATIENT: patient_record }[values.role];
    await request("/api/accounts", { ...values, record_id: record ? Number(record) : null });
    // The linked record is no longer available for another account.
    const select = { DOCTOR: "acc-doctor", PATIENT: "acc-patient" }[values.role];
    if (select) document.querySelector(`#${select} option[value="${record}"]`).remove();
    return `Account ${values.username} created.`;
  });

  const deskBody = document.getElementById("desk-body");
  if (!deskBody) return;
  const deskMessage = document.getElementById("desk-message");
  const canManage = deskBody.dataset.canManage === "yes";
  const tones = { PENDING: "amber", CONFIRMED: "blue", COMPLETED: "green", CANCELLED: "red", FAILED: "red", PAID: "green", UNPAID: "slate" };

  function badge(text) {
    const element = document.createElement("span");
    element.className = `status-badge status-badge--${tones[text] || "slate"}`;
    element.textContent = text;
    return element;
  }

  function addCell(row, ...content) {
    const cell = document.createElement("td");
    cell.append(...content);
    row.append(cell);
    return cell;
  }

  function actionButton(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button--secondary portal-action-button";
    button.textContent = label;
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const message = await action();
        if (message) {
          await loadDesk();
          show(deskMessage, message, "success");
        }
      } catch (error) {
        show(deskMessage, error.message, "error");
      } finally {
        button.disabled = false;
      }
    });
    return button;
  }

  function fillSelect(id, rows, value, label) {
    const select = document.getElementById(id);
    const current = select.value;
    select.replaceChildren(new Option("Select…", ""), ...rows.map((row) => new Option(label(row), row[value])));
    select.value = current;
  }

  function renderAppointment(item) {
    const id = item.appointment_id;
    const row = document.createElement("tr");
    addCell(row, String(id));
    addCell(row, dateTime.format(new Date(item.scheduled_at))).className = "cell-nowrap";
    addCell(row, item.patient_name);
    addCell(row, item.doctor_name);
    addCell(row, item.reason);
    addCell(row, badge(item.status));
    const fee = document.createElement("span");
    fee.textContent = currency.format(Number(item.fee));
    const payment = document.createElement("div");
    payment.className = "payment-cell";
    payment.append(badge(item.is_paid ? "PAID" : "UNPAID"), fee);
    addCell(row, payment);
    addCell(row, item.refund_total == null ? "—" : currency.format(Number(item.refund_total)));
    if (canManage) {
      const actions = document.createElement("div");
      actions.className = "portal-actions";
      if (item.status !== "CANCELLED") {
        if (!item.is_paid && Number(item.fee) > 0) {
          const method = document.createElement("select");
          method.setAttribute("aria-label", `Payment method for appointment ${id}`);
          method.append(...["CASH", "CARD", "INSURANCE"].map((name) => new Option(name)));
          actions.append(method, actionButton("Record payment", async () => {
            await request(`/api/appointments/${id}/payments`, { method: method.value, amount: item.fee, appointment_id: id });
            return `Payment of ${currency.format(Number(item.fee))} recorded for appointment ${id}.`;
          }));
        }
        actions.append(actionButton("Cancel", async () => {
          const reason = window.prompt(`Reason for cancelling appointment ${id}`);
          if (!reason || !reason.trim()) return "";
          const body = await request(`/api/appointments/${id}/cancel`, { reason: reason.trim() });
          return `Appointment ${id} cancelled. Refunds recorded: ${body.refund_ids.length}.`;
        }));
      } else {
        actions.append("—");
      }
      addCell(row, actions);
    }
    return row;
  }

  async function loadDesk() {
    const data = await request("/api/appointments");
    if (canManage) {
      fillSelect("desk-patient", data.patients, "patient_no", (row) => `${row.patient_no} · ${row.name}`);
      fillSelect("desk-doctor", data.doctors, "doctor_id", (row) => `${row.name} · ${row.specialty}`);
    }
    if (data.appointments.length) {
      deskBody.replaceChildren(...data.appointments.map(renderAppointment));
    } else {
      deskBody.querySelector("td").textContent = "No appointments yet.";
    }
  }

  handleForm("desk-form", async (values) => {
    const body = await request("/api/appointments", {
      patient_no: Number(values.patient_no),
      doctor_id: Number(values.doctor_id),
      scheduled_at: values.scheduled_at,
      fee: values.fee,
      reason: values.reason.trim(),
      hours_per_week: values.hours_per_week || null
    });
    await loadDesk();
    return `Appointment ${body.appointment_id} booked. Status: PENDING.`;
  });

  loadDesk().catch((error) => show(deskMessage, error.message, "error"));
})();

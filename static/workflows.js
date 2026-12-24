(() => {
  const form = (name) => document.querySelector(`[data-workflow="${name}"]`);

  function displayError(body, status) {
    const detail = body && body.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => {
          const location = Array.isArray(item.loc) ? item.loc.join(".") : "";
          return location ? `${location}: ${item.msg}` : item.msg;
        }).join("; ")
      : typeof detail === "string" ? detail : "";
    const prefix = status === 409 ? "Conflict (409)" : `Request failed (${status})`;
    return message ? `${prefix}: ${message}` : prefix;
  }

  function showResult(targetForm, message, kind) {
    const result = targetForm.querySelector(".form-result");
    result.textContent = message;
    result.className = `form-result alert alert--${kind}`;
    result.hidden = false;
  }

  async function submitJson(targetForm, endpoint, payload, successMessage) {
    const button = targetForm.querySelector('[type="submit"]');
    button.disabled = true;
    showResult(targetForm, "Submitting securely…", "info");
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      let body = {};
      try {
        body = await response.json();
      } catch {
        body = {};
      }
      if (!response.ok) {
        showResult(targetForm, displayError(body, response.status), "error");
        return;
      }
      showResult(targetForm, successMessage(body), "success");
    } catch (error) {
      showResult(targetForm, `Unable to reach the API: ${error.message}`, "error");
    } finally {
      button.disabled = false;
    }
  }

  function numberOrNull(value) {
    return value === "" ? null : Number(value);
  }

  function patientIntake() {
    const targetForm = form("patient");
    if (!targetForm) return;
    const admissionToggle = document.getElementById("include-admission");
    const admissionReason = document.getElementById("admission-reason");
    const admissionFields = document.getElementById("admission-fields");
    admissionToggle.addEventListener("change", () => {
      admissionFields.hidden = !admissionToggle.checked;
      admissionReason.required = admissionToggle.checked;
    });

    targetForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!targetForm.reportValidity()) return;
      const values = new FormData(targetForm);
      const payload = {
        ssn: values.get("ssn").trim(),
        name: values.get("name").trim(),
        birth_date: values.get("birth_date"),
        sex: values.get("sex"),
        phone: values.get("phone") || null,
        address: values.get("address") || null,
        current_status: values.get("current_status"),
        medical_history: values.get("medical_history") || null,
        emerg_contact: values.get("emerg_contact") || null,
        department_id: Number(values.get("department_id")),
        user_id: numberOrNull(values.get("user_id")),
        vitals: {
          temperature: Number(values.get("temperature")),
          heart_rate: Number(values.get("heart_rate")),
          systolic: Number(values.get("systolic")),
          diastolic: Number(values.get("diastolic")),
          recorded_by: numberOrNull(values.get("recorded_by")),
          recorded_at: values.get("recorded_at") || null
        }
      };
      if (admissionToggle.checked) {
        payload.admission = {
          reason: values.get("admission_reason").trim(),
          admission_date: values.get("admission_date") || null,
          room_id: numberOrNull(values.get("admission_room_id"))
        };
      }
      submitJson(targetForm, "/api/patients", payload, (body) => {
        const admission = body.admission_id ? ` Admission ID: ${body.admission_id}.` : "";
        return `Patient created successfully. Patient number: ${body.patient_no}.${admission}`;
      });
    });
  }

  function roomReservation() {
    const targetForm = form("reservation");
    if (!targetForm) return;
    targetForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!targetForm.reportValidity()) return;
      const values = new FormData(targetForm);
      const payload = {
        room_id: Number(values.get("room_id")),
        start_datetime: values.get("start_datetime"),
        end_datetime: values.get("end_datetime"),
        purpose: values.get("purpose").trim(),
        room_type_needed: values.get("room_type_needed") || null,
        doctor_id: numberOrNull(values.get("doctor_id")),
        patient_no: numberOrNull(values.get("patient_no"))
      };
      submitJson(targetForm, "/api/room-reservations", payload, (body) =>
        `Room reserved successfully. Reservation ID: ${body.reservation_id}.`
      );
    });
  }

  function prescriptionEntry() {
    const targetForm = form("prescription");
    if (!targetForm) return;
    const itemContainer = document.getElementById("prescription-items");
    const itemTemplate = document.getElementById("prescription-item-template");
    let itemSequence = 0;

    function updateItemControls() {
      const items = [...itemContainer.querySelectorAll(".prescription-item")];
      items.forEach((item, index) => {
        item.querySelector(".item-label").textContent = `Medication item ${index + 1}`;
        item.querySelector(".remove-item-button").disabled = items.length === 1;
      });
    }

    function addItem() {
      const item = itemTemplate.content.firstElementChild.cloneNode(true);
      const sequence = itemSequence++;
      item.querySelectorAll(".form-field").forEach((field) => {
        const input = field.querySelector("input");
        input.id = `prescription-item-${sequence}-${input.name}`;
        field.querySelector("label").htmlFor = input.id;
      });
      item.querySelector(".remove-item-button").addEventListener("click", () => {
        item.remove();
        updateItemControls();
      });
      itemContainer.append(item);
      updateItemControls();
    }

    document.getElementById("add-prescription-item").addEventListener("click", addItem);
    addItem();

    targetForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!targetForm.reportValidity()) return;
      const values = new FormData(targetForm);
      const items = [...itemContainer.querySelectorAll(".prescription-item")].map((item) => {
        const get = (name) => item.querySelector(`[name="${name}"]`).value;
        return {
          dose: get("dose").trim(),
          medication_id: Number(get("medication_id")),
          frequency_per_day: Number(get("frequency_per_day")),
          start_date: get("start_date"),
          end_date: get("end_date") || null
        };
      });
      const payload = {
        doctor_id: Number(values.get("doctor_id")),
        patient_no: Number(values.get("patient_no")),
        prescription_date: values.get("prescription_date") || null,
        notes: values.get("notes") || null,
        items
      };
      submitJson(targetForm, "/api/prescriptions", payload, (body) =>
        `Prescription created successfully. Prescription ID: ${body.prescription_id}; items: ${body.item_count}.`
      );
    });
  }

  patientIntake();
  roomReservation();
  prescriptionEntry();
})();

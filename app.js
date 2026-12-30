(() => {
  const ZONES = ["Zone A", "Zone B", "Zone C"];
  let highlightedSlotId = null;

  const statTotal = document.getElementById("stat-total");
  const statVacant = document.getElementById("stat-vacant");
  const statOccupied = document.getElementById("stat-occupied");
  const statOccupancy = document.getElementById("stat-occupancy");
  const zonesContainer = document.getElementById("zones-container");
  const slotTableBody = document.getElementById("slot-table-body");
  const stateVectorGrid = document.getElementById("state-vector-grid");
  const activityLogEl = document.getElementById("activity-log");

  const parkForm = document.getElementById("park-form");
  const parkPlateInput = document.getElementById("park-plate");
  const parkTypeSelect = document.getElementById("park-type");
  const btnPark = document.getElementById("btn-park");

  const exitForm = document.getElementById("exit-form");
  const exitIdInput = document.getElementById("exit-identifier");
  const btnExit = document.getElementById("btn-exit");

  const btnSearchFirst = document.getElementById("btn-search-first");
  const btnRefresh = document.getElementById("btn-refresh");
  const btnDemo = document.getElementById("btn-demo");
  const btnReset = document.getElementById("btn-reset");

  const resultBanner = document.getElementById("result-banner");
  const feeBox = document.getElementById("fee-box");
  const feeDuration = document.getElementById("fee-duration");
  const feeAmount = document.getElementById("fee-amount");
  const traceSection = document.getElementById("trace-section");
  const traceOutput = document.getElementById("trace-output");
  const rulesSection = document.getElementById("rules-section");
  const rulesList = document.getElementById("rules-list");

  const demoModal = document.getElementById("demo-modal");
  const demoOutput = document.getElementById("demo-output");
  const btnCloseDemo = document.getElementById("btn-close-demo");
  const demoBackdrop = document.getElementById("demo-modal-backdrop");

  const resetModal = document.getElementById("reset-modal");
  const btnCloseReset = document.getElementById("btn-close-reset");
  const btnCancelReset = document.getElementById("btn-cancel-reset");
  const btnConfirmReset = document.getElementById("btn-confirm-reset");
  const resetBackdrop = document.getElementById("reset-modal-backdrop");

  function renderState(state) {
    // Summary cards
    statTotal.textContent = state.summary.total;
    statVacant.textContent = state.summary.vacant;
    statOccupied.textContent = state.summary.occupied;
    statOccupancy.textContent = `${state.summary.occupancy_pct.toFixed(1)}%`;

    // Zones & slot bays
    zonesContainer.innerHTML = "";
    ZONES.forEach((zoneName) => {
      const zoneSlots = state.slots.filter((s) => s.zone === zoneName);
      const zoneBlock = document.createElement("div");
      zoneBlock.className = "zone-block";

      const title = document.createElement("h3");
      title.className = "zone-title";
      title.textContent = zoneName;
      zoneBlock.appendChild(title);

      const row = document.createElement("div");
      row.className = "slots-row";

      zoneSlots.forEach((slot) => {
        const card = document.createElement("div");
        const classes = ["slot-card", slot.is_vacant ? "vacant" : "occupied"];
        if (slot.slot_id === highlightedSlotId) {
          classes.push("highlighted");
        }
        card.className = classes.join(" ");
        card.dataset.slotId = slot.slot_id;

        if (!slot.is_vacant) {
          card.title = `Click to enter ${slot.slot_id} in Exit Vehicle`;
          card.addEventListener("click", () => {
            exitIdInput.value = slot.slot_id;
            exitIdInput.focus();
          });
        }

        const top = document.createElement("div");
        top.className = "slot-top";

        const idEl = document.createElement("span");
        idEl.className = "slot-id";
        idEl.textContent = slot.slot_id;

        const pill = document.createElement("span");
        pill.className = "status-pill";
        pill.textContent = slot.status;

        top.appendChild(idEl);
        top.appendChild(pill);

        const meta = document.createElement("div");
        meta.className = "slot-meta";

        const typeBadge = document.createElement("span");
        typeBadge.className = `type-badge type-${slot.slot_type}`;
        typeBadge.textContent = slot.slot_type;

        const dist = document.createElement("span");
        dist.className = "slot-dist";
        dist.textContent = `${slot.distance_m}m`;

        meta.appendChild(typeBadge);
        meta.appendChild(dist);

        const vehicle = document.createElement("div");
        vehicle.className = "slot-vehicle";
        if (slot.is_vacant) {
          const vacantSpan = document.createElement("span");
          vacantSpan.className = "vacant-label";
          vacantSpan.textContent = "Available";
          vehicle.appendChild(vacantSpan);
        } else {
          const plate = document.createElement("span");
          plate.className = "plate-text";
          plate.textContent = slot.vehicle_number;

          const vtype = document.createElement("span");
          vtype.className = "vtype-sub";
          vtype.textContent = slot.vehicle_type;

          vehicle.appendChild(plate);
          vehicle.appendChild(vtype);
        }

        card.appendChild(top);
        card.appendChild(meta);
        card.appendChild(vehicle);
        row.appendChild(card);
      });

      zoneBlock.appendChild(row);
      zonesContainer.appendChild(zoneBlock);
    });

    // Detailed Table
    slotTableBody.innerHTML = "";
    state.slots.forEach((slot) => {
      const tr = document.createElement("tr");
      const cells = [
        { text: slot.slot_id },
        { text: slot.zone },
        { text: `${slot.distance_m}m` },
        { text: slot.slot_type },
        {
          text: slot.status,
          cls: slot.is_vacant ? "status-vacant" : "status-occupied",
        },
        { text: slot.vehicle_number || "-" },
        { text: slot.vehicle_type || "-" },
      ];
      cells.forEach((cell) => {
        const td = document.createElement("td");
        td.textContent = cell.text;
        if (cell.cls) td.className = cell.cls;
        tr.appendChild(td);
      });
      slotTableBody.appendChild(tr);
    });

    // State Vector
    stateVectorGrid.innerHTML = "";
    state.slots.forEach((slot, idx) => {
      const bit = state.state_vector[idx];
      const cell = document.createElement("div");
      cell.className = `vector-cell bit-${bit}`;

      const sid = document.createElement("span");
      sid.className = "vec-id";
      sid.textContent = slot.slot_id;

      const bitEl = document.createElement("span");
      bitEl.className = "vec-bit";
      bitEl.textContent = String(bit);

      cell.appendChild(sid);
      cell.appendChild(bitEl);
      stateVectorGrid.appendChild(cell);
    });

    // Activity Log (latest 15, matching smart_parking.py)
    activityLogEl.innerHTML = "";
    const recent = state.activity_log.slice(-15).reverse();
    if (recent.length === 0) {
      const li = document.createElement("li");
      li.textContent = "(No events yet.)";
      activityLogEl.appendChild(li);
    } else {
      recent.forEach((entry) => {
        const li = document.createElement("li");
        li.textContent = entry;
        activityLogEl.appendChild(li);
      });
    }
  }

  function showDecision({ variant, message, trace = [], rules = [], fee = null, durationMinutes = null }) {
    resultBanner.className = `result-banner result-${variant}`;
    resultBanner.textContent = message;

    if (fee !== null && fee !== undefined && durationMinutes !== null && durationMinutes !== undefined) {
      feeDuration.textContent = `${durationMinutes} min`;
      feeAmount.textContent = `Rs. ${fee}`;
      feeBox.classList.remove("hidden");
    } else {
      feeBox.classList.add("hidden");
    }

    if (trace && trace.length > 0) {
      traceOutput.textContent = trace.join("\n");
      traceSection.classList.remove("hidden");
    } else {
      traceOutput.textContent = "";
      traceSection.classList.add("hidden");
    }

    if (rules && rules.length > 0) {
      rulesList.innerHTML = "";
      rules.forEach((rule) => {
        const li = document.createElement("li");
        li.textContent = rule;
        rulesList.appendChild(li);
      });
      rulesSection.classList.remove("hidden");
    } else {
      rulesList.innerHTML = "";
      rulesSection.classList.add("hidden");
    }
  }

  async function fetchState() {
    const res = await fetch("/api/state");
    if (!res.ok) throw new Error("Failed to load parking lot state.");
    const state = await res.json();
    renderState(state);
    return state;
  }

  // Park Vehicle
  parkForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    btnPark.disabled = true;
    try {
      const res = await fetch("/api/park", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vehicle_number: parkPlateInput.value,
          vehicle_type: parkTypeSelect.value,
        }),
      });
      const data = await res.json();
      highlightedSlotId = data.slot ? data.slot.slot_id : null;
      renderState(data.state);
      showDecision({
        variant: data.success ? "success" : "error",
        message: `${data.success ? "SUCCESS" : "NOT COMPLETED"}: ${data.message}`,
        trace: data.search_trace,
        rules: data.rules_fired,
      });
      if (data.success) {
        parkPlateInput.value = "";
      }
    } catch (err) {
      showDecision({ variant: "error", message: `Error: ${err.message}` });
    } finally {
      btnPark.disabled = false;
    }
  });

  // Exit Vehicle
  exitForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    btnExit.disabled = true;
    try {
      const res = await fetch("/api/exit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          identifier: exitIdInput.value,
        }),
      });
      const data = await res.json();
      highlightedSlotId = data.slot ? data.slot.slot_id : null;
      renderState(data.state);
      showDecision({
        variant: data.success ? "success" : "error",
        message: `${data.success ? "SUCCESS" : "NOT COMPLETED"}: ${data.message}`,
        rules: data.rules_fired,
        fee: data.fee,
        durationMinutes: data.duration_minutes,
      });
      if (data.success) {
        exitIdInput.value = "";
      }
    } catch (err) {
      showDecision({ variant: "error", message: `Error: ${err.message}` });
    } finally {
      btnExit.disabled = false;
    }
  });

  // Search First Available Slot
  btnSearchFirst.addEventListener("click", async () => {
    btnSearchFirst.disabled = true;
    try {
      const res = await fetch("/api/search-first");
      const data = await res.json();
      highlightedSlotId = data.slot ? data.slot.slot_id : null;
      await fetchState();
      showDecision({
        variant: data.found ? "info" : "error",
        message: `${data.found ? "FOUND" : "FULL"}: ${data.message}`,
        trace: data.search_trace,
      });
    } catch (err) {
      showDecision({ variant: "error", message: `Error: ${err.message}` });
    } finally {
      btnSearchFirst.disabled = false;
    }
  });

  // Refresh Availability
  btnRefresh.addEventListener("click", async () => {
    btnRefresh.disabled = true;
    try {
      highlightedSlotId = null;
      await fetchState();
      showDecision({
        variant: "info",
        message: "Parking lot availability refreshed.",
      });
    } catch (err) {
      showDecision({ variant: "error", message: `Error: ${err.message}` });
    } finally {
      btnRefresh.disabled = false;
    }
  });

  // Automated Demo
  btnDemo.addEventListener("click", async () => {
    btnDemo.disabled = true;
    try {
      const res = await fetch("/api/demo", { method: "POST" });
      const data = await res.json();
      demoOutput.textContent = data.output;
      demoModal.classList.remove("hidden");
    } catch (err) {
      showDecision({ variant: "error", message: `Error running demo: ${err.message}` });
    } finally {
      btnDemo.disabled = false;
    }
  });

  function closeDemoModal() {
    demoModal.classList.add("hidden");
  }
  btnCloseDemo.addEventListener("click", closeDemoModal);
  demoBackdrop.addEventListener("click", closeDemoModal);

  // Reset Modal
  btnReset.addEventListener("click", () => {
    resetModal.classList.remove("hidden");
  });

  function closeResetModal() {
    resetModal.classList.add("hidden");
  }
  btnCloseReset.addEventListener("click", closeResetModal);
  btnCancelReset.addEventListener("click", closeResetModal);
  resetBackdrop.addEventListener("click", closeResetModal);

  btnConfirmReset.addEventListener("click", async () => {
    btnConfirmReset.disabled = true;
    try {
      const res = await fetch("/api/reset", { method: "POST" });
      const data = await res.json();
      highlightedSlotId = null;
      renderState(data.state);
      closeResetModal();
      showDecision({
        variant: "info",
        message: `DONE: ${data.message}`,
      });
    } catch (err) {
      closeResetModal();
      showDecision({ variant: "error", message: `Error: ${err.message}` });
    } finally {
      btnConfirmReset.disabled = false;
    }
  });

  // Escape key closes modals
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDemoModal();
      closeResetModal();
    }
  });

  // Initial load
  fetchState().catch((err) => {
    showDecision({ variant: "error", message: `Failed to connect to server: ${err.message}` });
  });
})();

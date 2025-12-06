// static/js/build_orders_v2.js

(function () {
  const apiUrl = "/build-orders/simulate";

  const state = {
    maxTime: 180,
    startingState: {
      food: 200,
      wood: 200,
      gold: 100,
      stone: 200,
      villagers: 3,
      scout: true,
      tc: true,
    },
    units: {},
    actions: {},
    simResult: null,
    selectedUnits: new Set(),
    originalUnitIds: new Set(), // Track which units are original (not created during simulation)
  };

  let resourceChart = null;

  const CELL_SECONDS = 2; // each grid cell = N seconds for display

  const COLORS = {
    idle: "#aa0000",
    blank: "transparent",       // transparent - unit being produced
    gather_sheep: "#005a00",    // dark green
    gather_hunt: "#2e8b57",     // lighter green
    gather_berries: "#9acd32",  // lightest green
    gather_wood: "#8b4513",     // brown
    gather_gold: "#ffd700",
    gather_stone: "#aaa",
    build: "#0040ff",           // blue
    walk: "#808080",            // grey
    tc_produce: "#ff8c00",      // orange
    tc_research: "#800080",     // purple
    scout: "#ffff66",           // yellow-ish
    lure: "#ff1493",            // pink
  };

  function init() {
    const maxTimeInput = document.getElementById("sim-max-time");
    if (maxTimeInput) {
      const updateMax = () => {
        state.maxTime = parseInt(maxTimeInput.value || "180", 10);
      };
      maxTimeInput.addEventListener("change", updateMax);
      updateMax();
    }

    initDefaultUnits();
    attachRowAndButtonHandlers();
    
    // Sync timeline width on window resize
    let resizeTimeout;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimeout);
      resizeTimeout = setTimeout(() => {
        if (resourceChart && state.simResult) {
          renderTimelineGrid();
        }
      }, 250);
    });
    
    runSimulation(); // initial sim with no actions
  }

  function initDefaultUnits() {
    state.units = {};
    state.actions = {};
    state.selectedUnits.clear();
    state.originalUnitIds.clear();

    const vils = state.startingState.villagers;
    for (let i = 1; i <= vils; i++) {
      const id = `vil-${i}`;
      state.units[id] = { type: "villager" };
      state.actions[id] = [];
      state.originalUnitIds.add(id);
    }
    if (state.startingState.scout) {
      state.units["scout-1"] = { type: "scout" };
      state.actions["scout-1"] = [];
      state.originalUnitIds.add("scout-1");
    }
    if (state.startingState.tc) {
      state.units["tc-1"] = { type: "tc" };
      state.actions["tc-1"] = [];
      state.originalUnitIds.add("tc-1");
    }
  }

  function attachRowAndButtonHandlers() {
    const runBtn = document.getElementById("run-sim");
    if (runBtn) runBtn.addEventListener("click", runSimulation);

    const resetBtn = document.getElementById("reset-plan");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        initDefaultUnits();
        runSimulation();
      });
    }

    const backdrop = document.getElementById("actions-modal-backdrop");
    const closeBtn = document.getElementById("actions-modal-close");
    const cancelBtn = document.getElementById("actions-modal-cancel");

    if (closeBtn) closeBtn.addEventListener("click", hideActionsModal);
    if (cancelBtn) cancelBtn.addEventListener("click", hideActionsModal);
    if (backdrop) {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) hideActionsModal();
      });
    }
  }

  function attachRowClickHandlers() {
    const container = document.getElementById("timeline-container");
    if (!container) return;

    const rows = container.querySelectorAll("[data-unit-row]");
    rows.forEach((row) => {
      row.addEventListener("click", (e) => {
        const unitId = row.getAttribute("data-unit-row");
        handleRowClick(unitId, e.shiftKey);
      });
    });
  }

  function handleRowClick(unitId, shiftHeld) {
    if (!unitId) return;

    if (shiftHeld) {
      if (state.selectedUnits.has(unitId)) {
        state.selectedUnits.delete(unitId);
      } else {
        state.selectedUnits.add(unitId);
      }
      renderTimelineGrid(); // refresh selection highlighting
      return;
    }

    // no shift: open modal with current selection
    if (!state.selectedUnits.size) {
      state.selectedUnits.add(unitId);
    } else if (!state.selectedUnits.has(unitId)) {
      state.selectedUnits = new Set([unitId]);
    }

    renderTimelineGrid();
    openActionsModal();
  }

  function openActionsModal() {
    const backdrop = document.getElementById("actions-modal-backdrop");
    const titleEl = document.getElementById("actions-modal-title");
    const subtitleEl = document.getElementById("actions-modal-subtitle");
    const btnContainer = document.getElementById("actions-modal-buttons");
    if (!backdrop || !titleEl || !subtitleEl || !btnContainer) return;

    const ids = Array.from(state.selectedUnits);
    if (!ids.length) return;

    const unitTypes = new Set(ids.map((id) => state.units[id]?.type || "unknown"));
    let label = "";
    if (unitTypes.size === 1) {
      const ut = unitTypes.values().next().value;
      label = `${ids.length} × ${ut}`;
    } else {
      label = `${ids.length} units (mixed)`;
    }

    titleEl.textContent = "Select action";
    subtitleEl.textContent = label;

    btnContainer.innerHTML = "";

    const actions = buildAvailableActions(unitTypes);
    actions.forEach((a) => {
      const btn = document.createElement("button");
      btn.textContent = a.label;
      btn.style.padding = "8px 10px";
      btn.style.background = "#cc0000";
      btn.style.color = "#fff";
      btn.style.border = "none";
      btn.style.borderRadius = "4px";
      btn.style.cursor = "pointer";
      btn.style.fontSize = "12px";
      btn.addEventListener("click", () => {
        applyChosenActionToSelection(a);
        hideActionsModal();
      });
      btnContainer.appendChild(btn);
    });

    backdrop.style.display = "flex";
  }

  function hideActionsModal() {
    const backdrop = document.getElementById("actions-modal-backdrop");
    if (backdrop) backdrop.style.display = "none";
  }

  function buildAvailableActions(unitTypesSet) {
    const unitTypes = Array.from(unitTypesSet);
    const villagerOnly = unitTypes.length === 1 && unitTypes[0] === "villager";
    const tcOnly = unitTypes.length === 1 && unitTypes[0] === "tc";
    const scoutOnly = unitTypes.length === 1 && unitTypes[0] === "scout";

    const actions = [];

    if (villagerOnly) {
      actions.push(
        { kind: "gather", params: { resource: "sheep" }, label: "Gather Sheep" },
        { kind: "gather", params: { resource: "hunt" }, label: "Hunt (Deer)" },
        { kind: "gather", params: { resource: "berries" }, label: "Gather Berries" },
        { kind: "gather", params: { resource: "wood" }, label: "Gather Wood" },
        { kind: "gather", params: { resource: "gold" }, label: "Gather Gold" },
        { kind: "gather", params: { resource: "stone" }, label: "Gather Stone" },
        { kind: "build", params: { building_type: "House" }, label: "Build House" },
        { kind: "build", params: { building_type: "Mill" }, label: "Build Mill" },
        { kind: "build", params: { building_type: "LumberCamp" }, label: "Build Lumber Camp" },
        { kind: "build", params: { building_type: "MiningCamp" }, label: "Build Mining Camp" },
        { kind: "build", params: { building_type: "Barracks" }, label: "Build Barracks" },
      );
    }

    if (tcOnly) {
      actions.push(
        { kind: "produce", params: { unit_type: "Villager" }, label: "Queue Villager" },
        { kind: "research", params: { tech: "Loom" }, label: "Research Loom" },
        { kind: "research", params: { tech: "Feudal" }, label: "Click Feudal" },
      );
    }

    if (scoutOnly) {
      actions.push(
        { kind: "lure_deer", params: {}, label: "Lure Deer" },
        { kind: "lure_boar", params: {}, label: "Lure Boar" },
      );
    }

    return actions;
  }

  function applyChosenActionToSelection(actionDef) {
    const ids = Array.from(state.selectedUnits);
    if (!ids.length) return;

    ids.forEach((unitId) => {
      const unitType = state.units[unitId]?.type;
      if (!unitType) return;

      const params = { ...(actionDef.params || {}) };

      // Add action without start/end times - backend will calculate them
      const action = {
        action_type: actionDef.kind,
        params: params,
      };

      // Add target for gather actions
      if (actionDef.kind === "gather") {
        const res = params.resource;
        action.target = defaultResourceTarget(res);
      }

      state.actions[unitId].push(action);
    });

    runSimulation();
  }

  function defaultResourceTarget(res) {
    switch (res) {
      case "sheep": return "sheep-1";
      case "hunt": return "hunt-1";
      case "berries": return "berries-1";
      case "wood": return "wood-1";
      case "gold": return "gold-1";
      case "stone": return "stone-1";
      default: return null;
    }
  }

  function guessBuildDuration(btype) {
    switch (btype) {
      case "House": return 25;
      case "Mill":
      case "LumberCamp":
      case "MiningCamp": return 35;
      case "Barracks": return 50;
      default: return 30;
    }
  }

  function guessProduceDuration(unitType) {
    if (unitType === "Villager") return 25;
    return 25;
  }

  function guessResearchDuration(tech) {
    if (tech === "Loom") return 25;
    if (tech === "Feudal") return 130;
    return 60;
  }

  function buildPayload() {
    // Use the returned payload as the base if available
    // Otherwise use the initial state
    let basePayload = null;
    if (state.simResult && state.simResult.payload) {
      basePayload = JSON.parse(JSON.stringify(state.simResult.payload));
    } else {
      // First simulation - build initial payload
      basePayload = {
        starting_state: {
          food: state.startingState.food,
          wood: state.startingState.wood,
          gold: state.startingState.gold,
          stone: state.startingState.stone,
          villagers: state.startingState.villagers,
          scout: state.startingState.scout,
          tc: state.startingState.tc,
        },
        map_data: {},
        units: {},
        actions: {},
        max_time: state.maxTime,
      };
      // Add initial units
      state.originalUnitIds.forEach((unitId) => {
        if (state.units[unitId]) {
          basePayload.units[unitId] = state.units[unitId];
        }
      });
    }
    
    // Merge in any new units created during simulation
    if (state.simResult && state.simResult.units) {
      Object.keys(state.simResult.units).forEach((unitId) => {
        if (!basePayload.units[unitId]) {
          // New unit created during simulation - add to payload
          basePayload.units[unitId] = {
            type: state.simResult.units[unitId].type,
          };
        }
      });
    }
    
    // Update actions from state.actions (which may have new actions added)
    basePayload.actions = {};
    Object.keys(state.actions).forEach((unitId) => {
      if (state.actions[unitId] && state.actions[unitId].length > 0) {
        basePayload.actions[unitId] = state.actions[unitId];
      }
    });
    
    // Always use current max_time from the input field
    basePayload.max_time = state.maxTime;
    
    return basePayload;
  }

  async function runSimulation() {
    const payload = buildPayload();
    const resultsBox = document.getElementById("sim-json");
    const resultsContainer = document.getElementById("sim-results");
    if (resultsBox && resultsContainer) {
      resultsContainer.style.display = "block";
      resultsBox.textContent = "Running simulation...";
    }

    try {
      const res = await fetch(apiUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const text = await res.text();
        if (resultsBox) resultsBox.textContent = `Error: ${res.status} ${text}`;
        return;
      }
      const data = await res.json();
      state.simResult = data;
      
      // Merge units from simulation result into state.units
      // This ensures newly created units (like produced villagers) appear in the timeline
      if (data.units) {
        Object.keys(data.units).forEach((unitId) => {
          if (!state.units[unitId]) {
            // New unit created during simulation
            state.units[unitId] = { type: data.units[unitId].type };
            // Initialize actions array - will be updated from payload below
            if (!state.actions[unitId]) {
              state.actions[unitId] = [];
            }
          }
        });
      }
      
      // Update state.actions from the returned payload
      // This is the source of truth - actions without start/end times
      if (data.payload && data.payload.actions) {
        Object.keys(data.payload.actions).forEach((unitId) => {
          state.actions[unitId] = data.payload.actions[unitId] || [];
        });
      }
      
      if (resultsBox) resultsBox.textContent = JSON.stringify(data, null, 2);
      renderTimelineGrid();
      renderResourceChart();
    } catch (err) {
      console.error(err);
      if (resultsBox) resultsBox.textContent = "Error contacting server.";
    }
  }

  // --- NEW: normalise backend timelines into a common "actions" shape ---
  function getActionsForUnitFromResult(unitId) {
    const r = state.simResult;
    if (!r) return [];

    // 1) current shape: units: { "vil-1": { type, timeline:[...] }, ... }
    if (r.units && r.units[unitId]) {
      const tl = r.units[unitId].timeline || [];
      return tl.map((t) => ({
        kind: t.kind,
        start_time: t.start,
        end_time: t.end,
        data: t.data || {},
        target: t.target || null,
      }));
    }

    // 2) optional: villagers array [{id, tasks:[...]}]
    if (Array.isArray(r.villagers)) {
      const v = r.villagers.find((v) => {
        if (v.id === unitId) return true;
        const num = parseInt(String(v.id), 10);
        const suffix = parseInt(unitId.split("-")[1] || "", 10);
        return !Number.isNaN(num) && num === suffix;
      });
      if (v && Array.isArray(v.tasks)) {
        return v.tasks.map((t) => ({
          kind: t.kind,
          start_time: t.start_time,
          end_time: t.end_time,
          data: t.data || {},
          target: t.target || null,
        }));
      }
    }

    // 3) optional: villager_timelines map
    if (r.villager_timelines) {
      if (Array.isArray(r.villager_timelines[unitId])) {
        return r.villager_timelines[unitId].map((t) => ({
          kind: t.kind,
          start_time: t.start_time,
          end_time: t.end_time,
          data: t.data || {},
          target: t.target || null,
        }));
      }
      const suffix = parseInt(unitId.split("-")[1] || "", 10);
      if (!Number.isNaN(suffix) && Array.isArray(r.villager_timelines[suffix])) {
        return r.villager_timelines[suffix].map((t) => ({
          kind: t.kind,
          start_time: t.start_time,
          end_time: t.end_time,
          data: t.data || {},
          target: t.target || null,
        }));
      }
    }

    return [];
  }

  function renderTimelineGrid() {
    const container = document.getElementById("timeline-container");
    if (!container) return;
    container.innerHTML = "";

    const unitsOrdered = Object.keys(state.units).sort((a, b) => {
      if (a === "tc-1") return -1;
      if (b === "tc-1") return 1;
      if (a === "scout-1") return -1;
      if (b === "scout-1") return 1;
      return a.localeCompare(b);
    });

    // Get max time from chart's x-axis scale if available, otherwise from data
    let maxTime = state.maxTime;
    if (resourceChart) {
      const xScale = resourceChart.scales.x;
      if (xScale) {
        maxTime = xScale.max;
      }
    } else {
      maxTime = state.simResult?.time?.slice(-1)[0] ?? state.maxTime;
    }
    
    const cols = Math.ceil(maxTime / CELL_SECONDS);

    // Calculate cell width to match resource chart time scale
    let cellWidth = null;
    if (resourceChart && maxTime > 0) {
      // Get chart's plot area width (actual chart area, excluding padding)
      const chartArea = resourceChart.chartArea;
      if (chartArea) {
        const plotWidth = chartArea.right - chartArea.left;
        if (plotWidth > 0) {
          // Calculate width per second, then per cell
          const widthPerSecond = plotWidth / maxTime;
          cellWidth = widthPerSecond * CELL_SECONDS;
        }
      }
    }

    unitsOrdered.forEach((id) => {
      const u = state.units[id];
      const row = document.createElement("div");
      row.setAttribute("data-unit-row", id);
      row.style.display = "grid";
      row.style.gridTemplateColumns = "140px 1fr";
      row.style.borderTop = "1px solid rgba(255,255,255,0.06)";
      row.style.cursor = "pointer";
      row.style.background = state.selectedUnits.has(id)
        ? "rgba(255,255,255,0.04)"
        : "rgba(0,0,0,0.6)";

      const label = document.createElement("div");
      label.style.padding = "6px 10px";
      label.style.color = "#fff";
      label.style.fontSize = "13px";
      label.textContent = prettyUnitName(id, u.type);
      row.appendChild(label);

      const grid = document.createElement("div");
      grid.style.display = "grid";
      if (cellWidth && cellWidth > 0) {
        // Use fixed cell width to match chart time scale
        grid.style.gridTemplateColumns = `repeat(${cols}, ${cellWidth}px)`;
      } else {
        // Fallback to flexible columns if chart not available
        grid.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
      }
      grid.style.gap = "1px";
      grid.style.padding = "4px 4px 4px 2px";
      grid.style.background = "#333";

      const acts = getActionsForUnitFromResult(id);

      for (let c = 0; c < cols; c++) {
        const cellStart = c * CELL_SECONDS;
        const cellEnd = cellStart + CELL_SECONDS;
        const kind = getActionKindForInterval(acts, cellStart, cellEnd);
        const cell = document.createElement("div");
        cell.style.height = "10px";
        cell.style.background = colorForKind(kind);
        grid.appendChild(cell);
      }

      row.appendChild(grid);
      container.appendChild(row);
    });

    attachRowClickHandlers();
  }

  function prettyUnitName(id, type) {
    if (id.startsWith("vil-")) {
      const num = id.split("-")[1];
      return `Vil ${num}`;
    }
    if (id === "tc-1") return "TC";
    if (id === "scout-1") return "Scout";
    return id;
  }

  function getActionKindForInterval(actions, start, end) {
    for (const a of actions) {
      const aStart = a.start_time ?? a.start ?? 0;
      const aEnd = a.end_time ?? a.end ?? Infinity;
      if (aEnd <= start || aStart >= end) continue;

      const k = a.kind || a.action_type;
      if (k === "gather") {
        const r = a.data?.resource || a.data?.resource_type;
        if (r === "Sheep" || r === "sheep") return "gather_sheep";
        if (r === "Hunt" || r === "hunt" || r === "Deer") return "gather_hunt";
        if (r === "Berries" || r === "berries") return "gather_berries";
        if (r === "Wood" || r === "wood") return "gather_wood";
        if (r === "Gold" || r === "gold") return "gather_gold";
        if (r === "Stone" || r === "stone") return "gather_stone";
        return "gather";
      }
      if (k === "build") return "build";
      if (k === "walk") return "walk";
      if (k === "idle") return "idle";
      if (k === "blank") return "blank";
      if (k === "produce") return "tc_produce";
      if (k === "research") return "tc_research";
      if (k === "lure_deer" || k === "lure_boar") return "lure";
      if (k === "scout") return "scout";
      return k;
    }
    return "idle";
  }

  function colorForKind(kind) {
    return COLORS[kind] || "#202020";
  }

  function renderResourceChart() {
    const res = state.simResult;
    if (!res) return;

    const time = res.time || [];
       const food = res.resources?.food || [];
    const wood = res.resources?.wood || [];
    const gold = res.resources?.gold || [];
    const stone = res.resources?.stone || [];

    const container = document.getElementById("sim-results");
    const canvas = document.getElementById("resource-chart");
    if (!container || !canvas) return;

    container.style.display = "block";

    if (resourceChart) {
      resourceChart.destroy();
      resourceChart = null;
    }

    resourceChart = new Chart(canvas, {
      type: "line",
      data: {
        labels: time,
        datasets: [
          { label: "Food", data: food, fill: false },
          { label: "Wood", data: wood, fill: false },
          { label: "Gold", data: gold, fill: false },
          { label: "Stone", data: stone, fill: false },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { title: { display: true, text: "Time (s)" } },
          y: { title: { display: true, text: "Amount" } },
        },
      },
    });

    // After chart renders, re-render timeline to match time scale
    setTimeout(() => {
      renderTimelineGrid();
    }, 100);
  }

  document.addEventListener("DOMContentLoaded", init);
})();

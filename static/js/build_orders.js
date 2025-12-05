// static/js/build_orders.js

(function () {
    const apiUrl = "/build-orders/simulate";
  
    const state = {
      startingState: {
        food: 200,
        wood: 200,
        gold: 100,
        stone: 200,
        villagers: 3,
        scout: true,
        tc: true,
      },
      maxTime: 600,
      units: {},   // { "vil-1": { type: "villager" }, ... }
      actions: {}, // { "vil-1": [ { action_type, start, end, target, params }, ... ], ... }
    };
  
    let resourceChart = null;
  
    const DURATION_HINTS = {
      build: {
        House: 25,
        Mill: 35,
        LumberCamp: 35,
        MiningCamp: 35,
        Barracks: 50,
      },
      produce: {
        Villager: 25,
      },
      research: {
        Loom: 25,
        Feudal: 130,
      },
      lure: {
        Deer: 40,
        Boar: 30,
      },
    };
  
    function init() {
      readStartingControls();
      initDefaultUnits();
      attachEventHandlers();
      renderUnitTimelines();
    }
  
    function readStartingControls() {
      const $food = document.getElementById("start-food");
      const $wood = document.getElementById("start-wood");
      const $gold = document.getElementById("start-gold");
      const $stone = document.getElementById("start-stone");
      const $vils = document.getElementById("start-villagers");
      const $scout = document.getElementById("start-scout");
      const $tc = document.getElementById("start-tc");
      const $maxTime = document.getElementById("sim-max-time");
  
      function updateStarting() {
        state.startingState.food = parseInt($food.value || "0", 10);
        state.startingState.wood = parseInt($wood.value || "0", 10);
        state.startingState.gold = parseInt($gold.value || "0", 10);
        state.startingState.stone = parseInt($stone.value || "0", 10);
        state.startingState.villagers = parseInt($vils.value || "1", 10);
        state.startingState.scout = $scout.checked;
        state.startingState.tc = $tc.checked;
        state.maxTime = parseInt($maxTime.value || "600", 10);
      }
  
      [$food, $wood, $gold, $stone, $vils, $scout, $tc, $maxTime].forEach((el) => {
        if (el) el.addEventListener("change", updateStarting);
      });
  
      updateStarting();
    }
  
    function initDefaultUnits() {
      state.units = {};
      state.actions = {};
  
      const vils = state.startingState.villagers;
      for (let i = 1; i <= vils; i++) {
        const id = `vil-${i}`;
        state.units[id] = { type: "villager" };
        state.actions[id] = [];
      }
  
      if (state.startingState.scout) {
        state.units["scout-1"] = { type: "scout" };
        state.actions["scout-1"] = [];
      }
  
      if (state.startingState.tc) {
        state.units["tc-1"] = { type: "tc" };
        state.actions["tc-1"] = [];
      }
    }
  
    function attachEventHandlers() {
      const actionButtons = document.querySelectorAll(".action-button");
      actionButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
          const category = btn.getAttribute("data-category");
          const action = btn.getAttribute("data-action");
          handleActionClick(category, action);
        });
      });
  
      const runSimBtn = document.getElementById("run-sim");
      if (runSimBtn) {
        runSimBtn.addEventListener("click", runSimulation);
      }
  
      const resetBtn = document.getElementById("reset-plan");
      if (resetBtn) {
        resetBtn.addEventListener("click", () => {
          initDefaultUnits();
          renderUnitTimelines();
          hideResults();
        });
      }
    }
  
    function handleActionClick(category, action) {
      if (category === "gather") {
        addGatherAction(action);
      } else if (category === "build") {
        addBuildAction(action);
      } else if (category === "tc") {
        addTCAction(action);
      } else if (category === "scout") {
        addScoutAction(action);
      }
  
      renderUnitTimelines();
    }
  
    function pickVillagerId() {
      const villIds = Object.keys(state.units).filter((id) => state.units[id].type === "villager");
      if (villIds.length === 0) return null;
  
      let bestId = villIds[0];
      let bestEnd = getUnitLastEnd(bestId);
  
      for (const id of villIds) {
        const end = getUnitLastEnd(id);
        if (end < bestEnd) {
          bestEnd = end;
          bestId = id;
        }
      }
      return bestId;
    }
  
    function getUnitLastEnd(unitId) {
      const acts = state.actions[unitId] || [];
      if (acts.length === 0) return 0;
      const last = acts[acts.length - 1];
      return last.end != null ? last.end : last.start;
    }
  
    function addGatherAction(resourceKey) {
      const unitId = pickVillagerId();
      if (!unitId) return;
  
      const start = getUnitLastEnd(unitId);
      const act = {
        action_type: "gather",
        start,
        end: null,
        target: getDefaultResourceTarget(resourceKey),
        params: { resource: resourceKey },
      };
  
      state.actions[unitId].push(act);
    }
  
    function getDefaultResourceTarget(resourceKey) {
      switch (resourceKey) {
        case "sheep":
          return "sheep-1";
        case "hunt":
          return "hunt-1";   // if you create one later, else null
        case "berries":
          return "berries-1";
        case "wood":
          return "wood-1";
        case "gold":
          return "gold-1";
        case "stone":
          return "stone-1";
        default:
          return null;
      }
    }
  
    function addBuildAction(buildingType) {
      const unitId = pickVillagerId();
      if (!unitId) return;
  
      const start = getUnitLastEnd(unitId);
      const duration = DURATION_HINTS.build[buildingType] || 30;
  
      const act = {
        action_type: "build",
        start,
        end: start + duration,
        target: null,
        params: { building_type: buildingType },
      };
  
      state.actions[unitId].push(act);
    }
  
    function addTCAction(tcAction) {
      const unitId = "tc-1";
      if (!state.units[unitId]) return;
  
      const start = getUnitLastEnd(unitId);
  
      if (tcAction === "villager") {
        const duration = DURATION_HINTS.produce.Villager || 25;
        state.actions[unitId].push({
          action_type: "produce",
          start,
          end: start + duration,
          target: null,
          params: { unit_type: "Villager" },
        });
      } else if (tcAction === "loom") {
        const duration = DURATION_HINTS.research.Loom || 25;
        state.actions[unitId].push({
          action_type: "research",
          start,
          end: start + duration,
          target: null,
          params: { tech: "Loom" },
        });
      } else if (tcAction === "feudal") {
        const duration = DURATION_HINTS.research.Feudal || 130;
        state.actions[unitId].push({
          action_type: "research",
          start,
          end: start + duration,
          target: null,
          params: { tech: "Feudal" },
        });
      }
    }
  
    function addScoutAction(scoutAction) {
      const unitId = "scout-1";
      if (!state.units[unitId]) return;
  
      const start = getUnitLastEnd(unitId);
  
      if (scoutAction === "lure-deer") {
        const duration = DURATION_HINTS.lure.Deer || 40;
        state.actions[unitId].push({
          action_type: "lure_deer",
          start,
          end: start + duration,
          target: null,
          params: {},
        });
      } else if (scoutAction === "lure-boar") {
        const duration = DURATION_HINTS.lure.Boar || 30;
        state.actions[unitId].push({
          action_type: "lure_boar",
          start,
          end: start + duration,
          target: null,
          params: {},
        });
      }
    }
  
    function renderUnitTimelines() {
      const container = document.getElementById("unit-timelines");
      if (!container) return;
      container.innerHTML = "";
  
      const unitIds = Object.keys(state.units).sort();
  
      unitIds.forEach((id) => {
        const u = state.units[id];
        const row = document.createElement("div");
        row.style.display = "flex";
        row.style.marginBottom = "4px";
  
        const label = document.createElement("div");
        label.style.width = "90px";
        label.style.fontWeight = "bold";
        label.textContent = `${id} (${u.type})`;
  
        const timeline = document.createElement("div");
        timeline.style.flex = "1";
        timeline.style.display = "flex";
        timeline.style.flexWrap = "wrap";
        timeline.style.gap = "4px";
  
        const acts = state.actions[id] || [];
        acts.forEach((a) => {
          const pill = document.createElement("div");
          pill.style.padding = "2px 6px";
          pill.style.borderRadius = "4px";
          pill.style.backgroundColor = "rgba(255,255,255,0.1)";
          pill.style.border = "1px solid rgba(255,255,255,0.15)";
          pill.style.fontSize = "11px";
  
          let label = a.action_type;
          if (a.action_type === "gather") {
            label = `gather ${a.params.resource}`;
          } else if (a.action_type === "build") {
            label = `build ${a.params.building_type}`;
          } else if (a.action_type === "produce") {
            label = `train ${a.params.unit_type}`;
          } else if (a.action_type === "research") {
            label = `research ${a.params.tech}`;
          } else if (a.action_type === "lure_deer") {
            label = "lure deer";
          } else if (a.action_type === "lure_boar") {
            label = "lure boar";
          }
  
          pill.textContent = `${label} [${a.start}→${a.end ?? "∞"}]`;
          timeline.appendChild(pill);
        });
  
        row.appendChild(label);
        row.appendChild(timeline);
        container.appendChild(row);
      });
    }
  
    function buildPayload() {
      return {
        starting_state: {
          food: state.startingState.food,
          wood: state.startingState.wood,
          gold: state.startingState.gold,
          stone: state.startingState.stone,
          villagers: state.startingState.villagers,
          scout: state.startingState.scout,
          tc: state.startingState.tc,
        },
        map_data: {}, // hook up later if you want map presets
        units: state.units,
        actions: state.actions,
        max_time: state.maxTime,
      };
    }
  
    async function runSimulation() {
      const payload = buildPayload();
      showResultsPlaceholder("Running simulation...");
  
      try {
        const res = await fetch(apiUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
  
        if (!res.ok) {
          const text = await res.text();
          showResultsPlaceholder(`Error: ${res.status} ${text}`);
          return;
        }
  
        const data = await res.json();
        renderResults(data);
      } catch (err) {
        console.error(err);
        showResultsPlaceholder("Error contacting server.");
      }
    }
  
    function showResultsPlaceholder(msg) {
      const container = document.getElementById("sim-results");
      const pre = document.getElementById("sim-json");
      if (!container || !pre) return;
      container.style.display = "block";
      pre.textContent = msg;
    }
  
    function hideResults() {
      const container = document.getElementById("sim-results");
      const pre = document.getElementById("sim-json");
      if (container) container.style.display = "none";
      if (pre) pre.textContent = "";
      if (resourceChart) {
        resourceChart.destroy();
        resourceChart = null;
      }
    }
  
    function renderResults(data) {
      const container = document.getElementById("sim-results");
      const pre = document.getElementById("sim-json");
      if (!container || !pre) return;
  
      container.style.display = "block";
      pre.textContent = JSON.stringify(data, null, 2);
  
      const time = data.time || [];
      const food = data.resources?.food || [];
      const wood = data.resources?.wood || [];
      const gold = data.resources?.gold || [];
      const stone = data.resources?.stone || [];
  
      const ctx = document.getElementById("resource-chart");
      if (!ctx) return;
  
      if (resourceChart) {
        resourceChart.destroy();
      }
  
      resourceChart = new Chart(ctx, {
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
          scales: {
            x: {
              title: { display: true, text: "Time (s)" },
            },
            y: {
              title: { display: true, text: "Amount" },
            },
          },
        },
      });
    }
  
    document.addEventListener("DOMContentLoaded", init);
  })();
  
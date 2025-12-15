// static/js/build_orders_v2.js

(function () {
  const apiUrl = "/tools/build-orders/simulate";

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
    actions: {}, // Old format - will be migrated to steps
    steps: {}, // New format: unitId -> array of steps
    simResult: null,
    selectedUnits: new Set(),
    originalUnitIds: new Set(), // Track which units are original (not created during simulation)
    nextActionId: 1, // Counter for generating unique action IDs
    nextStepId: 1, // Counter for generating unique step IDs
    mapData: null, // Current map data loaded from server
  };

  let resourceChart = null;
  let populationChart = null;

  function setupCopyButton() {
    const copyBtn = document.getElementById("copy-json-btn");
    const jsonBox = document.getElementById("sim-json");
    if (!copyBtn || !jsonBox) return;

    copyBtn.onclick = async () => {
      const text = jsonBox.textContent;
      if (!text || text === "Running simulation..." || text.startsWith("Error")) {
        return;
      }
      try {
        await navigator.clipboard.writeText(text);
        const originalText = copyBtn.textContent;
        copyBtn.textContent = "Copied!";
        copyBtn.style.background = "#2196F3";
        setTimeout(() => {
          copyBtn.textContent = originalText;
          copyBtn.style.background = "#4caf50";
        }, 2000);
      } catch (err) {
        // Fallback for older browsers
        const textArea = document.createElement("textarea");
        textArea.value = text;
        textArea.style.position = "fixed";
        textArea.style.left = "-999999px";
        document.body.appendChild(textArea);
        textArea.select();
        try {
          document.execCommand("copy");
          const originalText = copyBtn.textContent;
          copyBtn.textContent = "Copied!";
          copyBtn.style.background = "#2196F3";
          setTimeout(() => {
            copyBtn.textContent = originalText;
            copyBtn.style.background = "#4caf50";
          }, 2000);
        } catch (fallbackErr) {
          console.error("Failed to copy:", fallbackErr);
        }
        document.body.removeChild(textArea);
      }
    };
  }

  const CELL_SECONDS = 2; // each grid cell = N seconds for display

  const COLORS = {
    idle: "#aa0000",
    blank: "transparent",       // transparent - unit being produced
    gather_sheep: "#005a00",    // dark green
    gather_farm: "#003d00",     // darker green than sheep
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

    // Load map data
    const mapSelect = document.getElementById("map-select");
    if (mapSelect) {
      const loadMap = async () => {
        const mapName = mapSelect.value;
        try {
          const response = await fetch(`/tools/build-orders/api/map/${mapName}`);
          if (response.ok) {
            state.mapData = await response.json();
            console.log("Loaded map data:", state.mapData);
            // Re-run simulation with new map data
            runSimulation();
          } else {
            console.error("Failed to load map data:", response.status);
            state.mapData = null;
          }
        } catch (err) {
          console.error("Error loading map data:", err);
          state.mapData = null;
        }
      };
      mapSelect.addEventListener("change", loadMap);
      // Load initial map
      loadMap();
    }

    // Load pre-loaded build orders
    const buildOrderSelect = document.getElementById("build-order-select");
    if (buildOrderSelect) {
      const loadBuildOrders = async () => {
        try {
          const response = await fetch("/tools/build-orders/api/pre-loaded/list");
          if (response.ok) {
            const buildOrders = await response.json();
            // Clear existing options except "Clean Start"
            buildOrderSelect.innerHTML = '<option value="">Clean Start</option>';
            // Add build orders
            buildOrders.forEach(bo => {
              const option = document.createElement("option");
              option.value = bo.id;
              option.textContent = bo.name;
              buildOrderSelect.appendChild(option);
            });
          } else {
            console.error("Failed to load build orders:", response.status);
          }
        } catch (err) {
          console.error("Error loading build orders:", err);
        }
      };

      const loadBuildOrder = async (buildOrderId) => {
        if (!buildOrderId) {
          // Clean Start - reset to default
          initDefaultUnits();
          renderTimelineGrid();
          runSimulation();
          return;
        }

        try {
          const response = await fetch(`/tools/build-orders/api/pre-loaded/${buildOrderId}`);
          if (response.ok) {
            const buildOrder = await response.json();
            const payload = buildOrder.payload || {};
            const actions = payload.actions || {};

            // Initialize dropdown values from build order metadata
            if (buildOrder.sim_length !== undefined) {
              const maxTimeInput = document.getElementById("sim-max-time");
              if (maxTimeInput) {
                maxTimeInput.value = buildOrder.sim_length;
                state.maxTime = buildOrder.sim_length;
              }
            }
            if (buildOrder.civ) {
              const civSelect = document.getElementById("civ-select");
              if (civSelect) {
                civSelect.value = buildOrder.civ;
              }
            }

            // Load map data if specified (before applying actions)
            const loadMapData = async () => {
              if (buildOrder.map_name) {
                const mapSelect = document.getElementById("map-select");
                if (mapSelect) {
                  mapSelect.value = buildOrder.map_name;
                }
                try {
                  const mapResponse = await fetch(`/tools/build-orders/api/map/${buildOrder.map_name}`);
                  if (mapResponse.ok) {
                    state.mapData = await mapResponse.json();
                    console.log("Loaded map data:", state.mapData);
                  } else {
                    console.error("Failed to load map data:", mapResponse.status);
                    state.mapData = null;
                  }
                } catch (err) {
                  console.error("Error loading map data:", err);
                  state.mapData = null;
                }
              }
              
              // Reset to default units first
              // Note: Don't create units from startingUnits metadata - 
              // the backend will handle initial units from create_default_state()
              // and the simulation result will include the correct units
              initDefaultUnits();

              // Apply actions from build order
              Object.keys(actions).forEach(unitId => {
                // Only set steps for this unit - don't create placeholder units
                // Units that don't exist yet will be handled by the backend as
                // pending actions, which will be applied when the unit is created
                if (Array.isArray(actions[unitId])) {
                  state.steps[unitId] = actions[unitId];
                } else {
                  state.steps[unitId] = [];
                }
              });

              // Re-render timeline and run simulation
              renderTimelineGrid();
              runSimulation();
            };
            
            await loadMapData();
          } else {
            console.error("Failed to load build order:", response.status);
          }
        } catch (err) {
          console.error("Error loading build order:", err);
        }
      };

      buildOrderSelect.addEventListener("change", (e) => {
        loadBuildOrder(e.target.value);
      });

      // Load build orders list on init
      loadBuildOrders();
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
    
    // Don't run simulation here - wait for map to load
  }

  function initDefaultUnits() {
    state.units = {};
    state.actions = {};
    state.steps = {};
    state.selectedUnits.clear();
    state.originalUnitIds.clear();
    state.nextActionId = 1;
    state.nextStepId = 1;

    const vils = state.startingState.villagers;
    for (let i = 1; i <= vils; i++) {
      const id = `vil-${i}`;
      state.units[id] = { type: "villager" };
      state.actions[id] = [];
      state.steps[id] = [];
      state.originalUnitIds.add(id);
    }
    if (state.startingState.scout) {
      state.units["scout-1"] = { type: "scout" };
      state.actions["scout-1"] = [];
      state.steps["scout-1"] = [];
      state.originalUnitIds.add("scout-1");
    }
    if (state.startingState.tc) {
      state.units["TC-1"] = { type: "TownCenter" };
      state.actions["TC-1"] = [];
      state.steps["TC-1"] = [];
      state.originalUnitIds.add("TC-1");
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

  async function openActionsModal() {
    const backdrop = document.getElementById("actions-modal-backdrop");
    const titleEl = document.getElementById("actions-modal-title");
    const subtitleEl = document.getElementById("actions-modal-subtitle");
    const stepsContainer = document.getElementById("actions-modal-steps-container");
    const actionsList = document.getElementById("actions-modal-actions-list");
    const addStepBtn = document.getElementById("actions-modal-add-step");
    const saveBtn = document.getElementById("actions-modal-save");
    
    if (!backdrop || !titleEl || !subtitleEl || !stepsContainer || !actionsList) return;

    const ids = Array.from(state.selectedUnits);
    if (!ids.length) return;

    // For now, only support single unit selection for steps
    const unitId = ids[0];
    const unit = state.units[unitId];
    if (!unit) return;

    titleEl.textContent = `Actions: ${unitId}`;
    subtitleEl.textContent = `${unit.type}`;

    // Initialize steps if not exists
    if (!state.steps[unitId]) {
      state.steps[unitId] = [];
    }

    // Render steps
    renderStepsModal(unitId, stepsContainer);

    // Show loading state
    actionsList.innerHTML = "<div style='color:#aaa; font-size:12px;'>Loading available actions...</div>";

    // Build request payload
    const builtUnits = Object.values(state.units).map(u => ({ type: u.type }));
    const researchedTechs = extractResearchedTechs();

    // Fetch available actions from API (what this unit can do)
    try {
      const response = await fetch("/tools/build-orders/api/available-actions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          unit_type: unit.type,
          units: builtUnits,
          techs: researchedTechs
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      // Render action palette with API response (available actions for this unit)
      renderActionPalette(data.actions || [], actionsList, unitId);
    } catch (error) {
      console.error("Failed to fetch available actions:", error);
      actionsList.innerHTML = `<div style='color:#f44; font-size:12px;'>Error loading actions: ${error.message}</div>`;
    }

    // Add step button
    if (addStepBtn) {
      addStepBtn.onclick = () => addStep(unitId, stepsContainer);
    }

    // Save button
    if (saveBtn) {
      saveBtn.onclick = () => {
        saveStepsForUnit(unitId);
        hideActionsModal();
        runSimulation();
      };
    }

    backdrop.style.display = "flex";
  }

  function extractResearchedTechs() {
    // Extract researched techs from simulation result
    // A research is considered complete if it has an end time in the timeline
    const techs = [];
    if (state.simResult && state.simResult.units) {
      Object.values(state.simResult.units).forEach(unit => {
        if (unit.timeline) {
          unit.timeline.forEach(action => {
            if (action.kind === "research" && action.end !== null && action.end !== undefined) {
              // Research action with an end time means it completed
              const techName = action.data?.tech;
              if (techName && !techs.includes(techName)) {
                techs.push(techName);
              }
            }
          });
        }
      });
    }
    return techs;
  }

  function extractAvailableActionsFromResult(unitType) {
    // Extract available actions from the simulation result
    // This allows users to see what actions were actually executed and use them as triggers
    const actions = [];
    const seenActions = new Set(); // Track unique actions to avoid duplicates

    if (!state.simResult || !state.simResult.units) {
      return actions;
    }

    // Normalize unit type for comparison
    const unitTypeNormalized = unitType.toLowerCase();

    // Extract actions from all units in the simulation result
    Object.values(state.simResult.units).forEach(unit => {
      if (!unit.timeline) return;

      unit.timeline.forEach(action => {
        // Skip blank, idle, and walk actions
        if (action.kind === "blank" || action.kind === "idle" || action.kind === "walk") {
          return;
        }

        // Create a unique key for this action type
        let actionKey = action.kind;
        if (action.data) {
          if (action.kind === "gather" && action.data.resource) {
            actionKey = `${action.kind}_${action.data.resource}`;
          } else if (action.kind === "build" && action.data.building_type) {
            actionKey = `${action.kind}_${action.data.building_type}`;
          } else if (action.kind === "produce" && action.data.unit_type) {
            actionKey = `${action.kind}_${action.data.unit_type}`;
          } else if (action.kind === "research" && action.data.tech) {
            actionKey = `${action.kind}_${action.data.tech}`;
          }
        }

        // Only add if we haven't seen this action type before
        if (!seenActions.has(actionKey)) {
          seenActions.add(actionKey);

          // Create action object in the format expected by renderActionPalette
          const actionObj = {
            kind: action.kind,
            params: {},
            label: getActionLabelFromResult(action)
          };

          // Add specific params based on action type
          if (action.kind === "gather" && action.data?.resource) {
            actionObj.params.resource = action.data.resource;
          } else if (action.kind === "build" && action.data?.building_type) {
            actionObj.params.building_type = action.data.building_type;
          } else if (action.kind === "produce" && action.data?.unit_type) {
            actionObj.params.unit_type = action.data.unit_type;
          } else if (action.kind === "research" && action.data?.tech) {
            actionObj.params.tech = action.data.tech;
          }

          actions.push(actionObj);
        }
      });
    });

    return actions;
  }

  function getActionLabelFromResult(action) {
    // Generate a human-readable label from a simulation result action
    if (action.kind === "gather" && action.data?.resource) {
      return `Gather ${action.data.resource.charAt(0).toUpperCase() + action.data.resource.slice(1)}`;
    } else if (action.kind === "build" && action.data?.building_type) {
      return `Build ${action.data.building_type}`;
    } else if (action.kind === "produce" && action.data?.unit_type) {
      return `Produce ${action.data.unit_type}`;
    } else if (action.kind === "research" && action.data?.tech) {
      return `Research ${action.data.tech}`;
    } else if (action.kind === "lure_deer") {
      return "Lure Deer";
    } else if (action.kind === "lure_boar") {
      return "Lure Boar";
    } else if (action.kind === "scout") {
      return "Scout";
    }
    return action.kind || "Unknown";
  }

  function renderStepsModal(unitId, container) {
    container.innerHTML = "";
    const steps = state.steps[unitId] || [];

    steps.forEach((step, stepIndex) => {
      const stepCol = createStepColumn(unitId, step, stepIndex);
      container.appendChild(stepCol);
    });

    // Add "Add Step" column if no steps
    if (steps.length === 0) {
      const addCol = document.createElement("div");
      addCol.style.cssText = "min-width:200px; padding:10px; border:2px dashed #555; border-radius:4px; text-align:center; cursor:pointer;";
      addCol.textContent = "Add Step +";
      addCol.onclick = () => addStep(unitId, container);
      container.appendChild(addCol);
    }
  }

  function createStepColumn(unitId, step, stepIndex) {
    const col = document.createElement("div");
    col.style.cssText = "min-width:200px; padding:10px; border:1px solid #444; border-radius:4px; background:rgba(255,255,255,0.03);";
    col.dataset.stepIndex = stepIndex;

    // Step header with trigger dropdown
    const header = document.createElement("div");
    header.style.marginBottom = "10px";

    const triggerLabel = document.createElement("label");
    triggerLabel.textContent = "Trigger:";
    triggerLabel.style.display = "block";
    triggerLabel.style.fontSize = "11px";
    triggerLabel.style.marginBottom = "4px";
    triggerLabel.style.color = "#aaa";

    // Create searchable dropdown wrapper
    const triggerWrapper = document.createElement("div");
    triggerWrapper.style.position = "relative";

    const triggerInput = document.createElement("input");
    triggerInput.type = "text";
    triggerInput.style.cssText = "width:100%; padding:4px; background:#222; color:#fff; border:1px solid #555; border-radius:3px; font-size:11px; box-sizing:border-box;";
    triggerInput.placeholder = "Search trigger...";
    triggerInput.value = getTriggerLabel(step.trigger || "on_creation", unitId);

    const triggerDropdown = document.createElement("div");
    triggerDropdown.style.cssText = "display:none; position:absolute; top:100%; left:0; right:0; background:#222; border:1px solid #555; border-radius:3px; max-height:200px; overflow-y:auto; z-index:1000; margin-top:2px;";
    triggerDropdown.className = "trigger-dropdown";

    // Populate trigger options
    const triggerOptions = getAllActionTriggers(unitId);
    triggerOptions.forEach(opt => {
      const option = document.createElement("div");
      option.style.cssText = "padding:6px 8px; cursor:pointer; font-size:11px;";
      option.textContent = opt.label;
      option.dataset.value = opt.value;
      option.onmouseover = () => option.style.background = "#333";
      option.onmouseout = () => option.style.background = "";
      option.onclick = () => {
        step.trigger = opt.value;
        triggerInput.value = opt.label;
        triggerDropdown.style.display = "none";
      };
      triggerDropdown.appendChild(option);
    });

    triggerInput.onfocus = () => {
      triggerDropdown.style.display = "block";
      filterTriggerOptions(triggerInput.value, triggerDropdown);
    };

    triggerInput.onblur = () => {
      // Delay to allow click on option
      setTimeout(() => {
        triggerDropdown.style.display = "none";
      }, 200);
    };

    triggerInput.oninput = () => {
      filterTriggerOptions(triggerInput.value, triggerDropdown);
    };

    triggerWrapper.appendChild(triggerInput);
    triggerWrapper.appendChild(triggerDropdown);

    header.appendChild(triggerLabel);
    header.appendChild(triggerWrapper);
    col.appendChild(header);

    // Actions list (draggable)
    const actionsContainer = document.createElement("div");
    actionsContainer.className = "step-actions-list";
    actionsContainer.style.cssText = "min-height:100px; margin-top:10px;";

    step.actions.forEach((action, actionIndex) => {
      const actionEl = createActionItem(unitId, stepIndex, action, actionIndex);
      actionsContainer.appendChild(actionEl);
    });

    col.appendChild(actionsContainer);

    // Delete step button
    const deleteBtn = document.createElement("button");
    deleteBtn.textContent = "Delete Step";
    deleteBtn.style.cssText = "margin-top:10px; padding:4px 8px; font-size:11px; background:#cc0000; color:#fff; border:none; border-radius:3px; cursor:pointer; width:100%;";
    deleteBtn.onclick = (e) => {
      e.stopPropagation();
      state.steps[unitId].splice(stepIndex, 1);
      const stepsContainer = document.getElementById("actions-modal-steps-container");
      if (stepsContainer) {
        renderStepsModal(unitId, stepsContainer);
      }
    };
    col.appendChild(deleteBtn);

    // Make actions container droppable
    makeDroppable(actionsContainer, unitId, stepIndex);

    return col;
  }

  function createActionItem(unitId, stepIndex, action, actionIndex) {
    const item = document.createElement("div");
    item.style.cssText = "padding:6px; margin-bottom:4px; background:#333; border-radius:3px; cursor:move; font-size:11px;";
    item.draggable = true;
    item.dataset.actionIndex = actionIndex;

    const label = getActionLabel(action);
    item.textContent = `${action.priority || actionIndex}: ${label}`;

    // Make draggable
    item.addEventListener("dragstart", (e) => {
      e.dataTransfer.setData("text/plain", JSON.stringify({
        unitId, stepIndex, actionIndex
      }));
      item.style.opacity = "0.5";
    });

    item.addEventListener("dragend", () => {
      item.style.opacity = "1";
    });

    // Delete button
    const deleteBtn = document.createElement("button");
    deleteBtn.textContent = "×";
    deleteBtn.style.cssText = "float:right; background:#cc0000; color:#fff; border:none; border-radius:2px; cursor:pointer; padding:2px 6px; font-size:12px;";
    deleteBtn.onclick = (e) => {
      e.stopPropagation();
      state.steps[unitId][stepIndex].actions.splice(actionIndex, 1);
      const container = document.getElementById("actions-modal-steps-container");
      if (container) renderStepsModal(unitId, container);
    };
    item.appendChild(deleteBtn);

    return item;
  }

  function makeDroppable(container, unitId, stepIndex) {
    container.addEventListener("dragover", (e) => {
      e.preventDefault();
      container.style.background = "rgba(255,255,255,0.1)";
    });

    container.addEventListener("dragleave", () => {
      container.style.background = "";
    });

    container.addEventListener("drop", (e) => {
      e.preventDefault();
      container.style.background = "";
      
      const data = JSON.parse(e.dataTransfer.getData("text/plain"));
      if (data.unitId === unitId && data.stepIndex === stepIndex) {
        // Reorder within same step
        const step = state.steps[unitId][stepIndex];
        const action = step.actions[data.actionIndex];
        step.actions.splice(data.actionIndex, 1);
        
        // Find drop position
        const afterEl = Array.from(container.children).find(child => {
          const rect = child.getBoundingClientRect();
          return e.clientY < rect.top + rect.height / 2;
        });
        
        if (afterEl) {
          const newIndex = Array.from(container.children).indexOf(afterEl);
          step.actions.splice(newIndex, 0, action);
        } else {
          step.actions.push(action);
        }
        
        // Update priorities
        step.actions.forEach((a, i) => {
          a.priority = i;
        });
        
        const stepsContainer = document.getElementById("actions-modal-steps-container");
        if (stepsContainer) renderStepsModal(unitId, stepsContainer);
      }
    });
  }

  function addStep(unitId, container) {
    if (!state.steps[unitId]) state.steps[unitId] = [];
    
    const newStep = {
      id: `step-${state.nextStepId++}`,
      trigger: "on_creation",
      actions: []
    };
    
    state.steps[unitId].push(newStep);
    renderStepsModal(unitId, container);
  }

  function getActionIcon(actionDef, unitType) {
    // Get icon path for an action based on its type and unit type
    const kind = actionDef.kind;
    const params = actionDef.params || {};
    
    // Gather action icons
    if (kind === "gather") {
      const resource = params.resource;
      if (resource === "berries") return "/img/forager.webp";
      if (resource === "sheep") return "/img/shepherd.webp";
      if (resource === "hunt") return "/img/hunter.webp";
      if (resource === "wood") return "/img/lumberjack.webp";
      if (resource === "stone") return "/img/stone miner.webp";
      if (resource === "gold") return "/img/gold miner.webp";
      if (resource === "farm") return "/img/farm.webp";
      return "/img/villager.webp"; // default
    }
    
    // Lure actions
    if (kind === "lure_boar") {
      return "/img/boar.webp";
    }
    
    if (kind === "lure_deer") {
      return "/img/hunter.webp";
    }
    
    // Build action icons - map building types to their icon filenames
    if (kind === "build" && params.building_type) {
      const buildingIconMap = {
        "House": "house.webp",
        "LumberCamp": "lumber camp.webp",
        "Mill": "mill.webp",
        "Dock": "dock.webp",
        "Barracks": "barracks.webp",
        "ArcheryRange": "archery range.webp",
        "Stable": "stable.webp",
        "Blacksmith": "blacksmith.webp",
        "MiningCamp": "mining camp.webp",
        "Market": "market.webp",
        "Farm": "farm.webp"
      };
      const iconFile = buildingIconMap[params.building_type] || `${params.building_type.toLowerCase()}.webp`;
      return `/img/${iconFile}`;
    }
    
    // Produce action icons
    if (kind === "produce" && params.unit_type) {
      const unitName = params.unit_type.toLowerCase();
      return `/img/${unitName}.webp`;
    }
    
    // Research action icons
    if (kind === "research" && params.tech) {
      const techIconMap = {
        "Loom": "loom.webp",
        "Wheelbarrow": "wheelbarrow.webp",
        "DoubleBitAxe": "double-bit axe.webp",
        "HorseCollar": "horse collar.webp",
        "Feudal": "feudal age.webp",
        "Castle": "castle age.webp"
      };
      const iconFile = techIconMap[params.tech] || `${params.tech.toLowerCase().replace(/([A-Z])/g, ' $1').trim()}.webp`;
      return `/img/${iconFile}`;
    }
    
    // Scout action icon
    if (kind === "scout") {
      return "/img/scout cavalry.webp";
    }
    
    return "/img/villager.webp"; // default fallback
  }

  function renderActionPalette(actions, container, unitId) {
    container.innerHTML = "";
    
    if (!actions || actions.length === 0) {
      container.innerHTML = "<div style='color:#aaa; font-size:12px;'>No actions available</div>";
      return;
    }
    
    const unit = state.units[unitId];
    const unitType = unit?.type || "";
    
    // For villagers, organize into Gather and Build categories
    if (unitType === "villager") {
      // Separate actions into gather and build
      const gatherActions = [];
      const buildActions = [];
      
      actions.forEach(actionDef => {
        if (actionDef.kind === "gather" || actionDef.kind === "lure_boar" || actionDef.kind === "lure_deer") {
          gatherActions.push(actionDef);
        } else if (actionDef.kind === "build") {
          buildActions.push(actionDef);
        }
      });
      
      // Render Gather section
      if (gatherActions.length > 0) {
        const gatherSection = document.createElement("div");
        gatherSection.style.marginBottom = "15px";
        
        const gatherLabel = document.createElement("div");
        gatherLabel.textContent = "Gather";
        gatherLabel.style.cssText = "font-size:12px; font-weight:bold; margin-bottom:8px; color:#fff;";
        gatherSection.appendChild(gatherLabel);
        
        const gatherContainer = document.createElement("div");
        gatherContainer.style.cssText = "display:flex; flex-wrap:wrap; gap:8px;";
        
        gatherActions.forEach(actionDef => {
          const btn = createActionButton(actionDef, unitId, unitType);
          gatherContainer.appendChild(btn);
        });
        
        gatherSection.appendChild(gatherContainer);
        container.appendChild(gatherSection);
      }
      
      // Render Build - New section
      if (buildActions.length > 0) {
        const buildSection = document.createElement("div");
        buildSection.style.marginBottom = "15px";
        
        const buildLabel = document.createElement("div");
        buildLabel.textContent = "Build - New";
        buildLabel.style.cssText = "font-size:12px; font-weight:bold; margin-bottom:8px; color:#fff;";
        buildSection.appendChild(buildLabel);
        
        const buildContainer = document.createElement("div");
        buildContainer.style.cssText = "display:flex; flex-wrap:wrap; gap:8px;";
        
        buildActions.forEach(actionDef => {
          const btn = createActionButton(actionDef, unitId, unitType);
          buildContainer.appendChild(btn);
        });
        
        buildSection.appendChild(buildContainer);
        container.appendChild(buildSection);
      }
      
      // Render Build - Join section (build actions from other villagers)
      const joinBuildActions = getJoinBuildActions(unitId);
      if (joinBuildActions.length > 0) {
        const joinSection = document.createElement("div");
        
        const joinLabel = document.createElement("div");
        joinLabel.textContent = "Build - Join";
        joinLabel.style.cssText = "font-size:12px; font-weight:bold; margin-bottom:8px; color:#fff;";
        joinSection.appendChild(joinLabel);
        
        const joinContainer = document.createElement("div");
        joinContainer.style.cssText = "display:flex; flex-wrap:wrap; gap:8px;";
        
        joinBuildActions.forEach(joinAction => {
          const btn = createJoinBuildButton(joinAction, unitId);
          joinContainer.appendChild(btn);
        });
        
        joinSection.appendChild(joinContainer);
        container.appendChild(joinSection);
      }
    } else {
      // For TC and Scout, render all actions in one row
      const actionsContainer = document.createElement("div");
      actionsContainer.style.cssText = "display:flex; flex-wrap:wrap; gap:8px;";
      
      actions.forEach(actionDef => {
        const btn = createActionButton(actionDef, unitId, unitType);
        actionsContainer.appendChild(btn);
      });
      
      container.appendChild(actionsContainer);
    }
  }

  function getJoinBuildActions(currentUnitId) {
    // Extract build actions from other villagers that can be joined
    const joinActions = [];
    
    // Check all units' steps
    Object.keys(state.steps).forEach(otherUnitId => {
      // Skip the current unit
      if (otherUnitId === currentUnitId) return;
      
      // Only check villagers
      const otherUnit = state.units[otherUnitId];
      if (!otherUnit || otherUnit.type !== "villager") return;
      
      // Check all steps for this unit
      const steps = state.steps[otherUnitId] || [];
      steps.forEach(step => {
        // Check all actions in this step
        (step.actions || []).forEach(action => {
          if (action.action_type === "build" && action.params?.building_type && action.target) {
            // Found a build action with a target - add it to join actions
            joinActions.push({
              building_type: action.params.building_type,
              target: action.target,
              from_unit: otherUnitId,
              label: `Join ${action.params.building_type} (${action.target})`
            });
          }
        });
      });
    });
    
    // Also check simulation result for active build actions
    if (state.simResult && state.simResult.units) {
      Object.keys(state.simResult.units).forEach(otherUnitId => {
        if (otherUnitId === currentUnitId) return;
        
        const otherUnit = state.simResult.units[otherUnitId];
        if (!otherUnit || otherUnit.type !== "villager") return;
        
        if (otherUnit.timeline) {
          otherUnit.timeline.forEach(action => {
            if (action.kind === "build" && action.data?.building_type && action.target) {
              // Check if this build action is currently active or upcoming
              const now = state.simResult?.time?.[state.simResult.time.length - 1] || 0;
              const isActive = action.start <= now && (action.end === null || action.end > now);
              
              if (isActive) {
                // Check if we already have this in joinActions
                const exists = joinActions.some(ja => 
                  ja.target === action.target && ja.building_type === action.data.building_type
                );
                
                if (!exists) {
                  joinActions.push({
                    building_type: action.data.building_type,
                    target: action.target,
                    from_unit: otherUnitId,
                    label: `Join ${action.data.building_type} (${action.target})`
                  });
                }
              }
            }
          });
        }
      });
    }
    
    return joinActions;
  }

  function createJoinBuildButton(joinAction, unitId) {
    const btn = document.createElement("button");
    btn.style.cssText = "position:relative; display:flex; align-items:center; justify-content:center; width:96px; height:96px; padding:12px; background:#444; color:#fff; border:1px solid #666; border-radius:6px; cursor:pointer; transition:all 0.2s;";
    
    // Create custom tooltip
    const tooltip = document.createElement("div");
    tooltip.textContent = joinAction.label;
    tooltip.style.cssText = "position:absolute; bottom:100%; left:50%; transform:translateX(-50%); margin-bottom:8px; padding:6px 10px; background:#222; color:#fff; border:1px solid #555; border-radius:4px; font-size:11px; white-space:nowrap; pointer-events:none; opacity:0; transition:opacity 0.2s; z-index:1000;";
    
    // Add arrow to tooltip
    const arrow = document.createElement("div");
    arrow.style.cssText = "position:absolute; top:100%; left:50%; transform:translateX(-50%); width:0; height:0; border-left:5px solid transparent; border-right:5px solid transparent; border-top:5px solid #222;";
    tooltip.appendChild(arrow);
    
    btn.appendChild(tooltip);
    
    btn.onmouseenter = () => {
      btn.style.background = "#555";
      btn.style.borderColor = "#777";
      tooltip.style.opacity = "1";
    };
    btn.onmouseleave = () => {
      btn.style.background = "#444";
      btn.style.borderColor = "#666";
      tooltip.style.opacity = "0";
    };
    
    // Add icon - use building icon
    const icon = document.createElement("img");
    const buildingIconMap = {
      "House": "house.webp",
      "LumberCamp": "lumber camp.webp",
      "Mill": "mill.webp",
      "Dock": "dock.webp",
      "Barracks": "barracks.webp",
      "ArcheryRange": "archery range.webp",
      "Stable": "stable.webp",
      "Blacksmith": "blacksmith.webp",
      "MiningCamp": "mining camp.webp",
      "Market": "market.webp",
      "Farm": "farm.webp"
    };
    const iconFile = buildingIconMap[joinAction.building_type] || `${joinAction.building_type.toLowerCase()}.webp`;
    icon.src = `/img/${iconFile}`;
    icon.style.cssText = "width:64px; height:64px; object-fit:contain;";
    icon.onerror = () => {
      icon.style.display = "none";
      btn.textContent = joinAction.building_type.charAt(0).toUpperCase();
      btn.style.fontSize = "32px";
      btn.style.fontWeight = "bold";
    };
    btn.appendChild(icon);
    
    btn.onclick = () => {
      // Create a join build action with the same target
      if (!state.steps[unitId] || state.steps[unitId].length === 0) {
        addStep(unitId, document.getElementById("actions-modal-steps-container"));
      }
      
      const lastStep = state.steps[unitId][state.steps[unitId].length - 1];
      const priority = lastStep.actions.length;
      
      const action = {
        id: `${unitId}-action-${state.nextActionId++}`,
        action_type: "build",
        priority: priority,
        params: {
          building_type: joinAction.building_type,
          target: joinAction.target
        },
        target: joinAction.target
      };
      
      lastStep.actions.push(action);
      
      const container = document.getElementById("actions-modal-steps-container");
      if (container) renderStepsModal(unitId, container);
    };
    
    return btn;
  }

  function createActionButton(actionDef, unitId, unitType) {
    const btn = document.createElement("button");
    btn.style.cssText = "position:relative; display:flex; align-items:center; justify-content:center; width:96px; height:96px; padding:12px; background:#444; color:#fff; border:1px solid #666; border-radius:6px; cursor:pointer; transition:all 0.2s;";
    
    // Create custom tooltip
    const tooltip = document.createElement("div");
    tooltip.textContent = actionDef.label;
    tooltip.style.cssText = "position:absolute; bottom:100%; left:50%; transform:translateX(-50%); margin-bottom:8px; padding:6px 10px; background:#222; color:#fff; border:1px solid #555; border-radius:4px; font-size:11px; white-space:nowrap; pointer-events:none; opacity:0; transition:opacity 0.2s; z-index:1000;";
    
    // Add arrow to tooltip
    const arrow = document.createElement("div");
    arrow.style.cssText = "position:absolute; top:100%; left:50%; transform:translateX(-50%); width:0; height:0; border-left:5px solid transparent; border-right:5px solid transparent; border-top:5px solid #222;";
    tooltip.appendChild(arrow);
    
    btn.appendChild(tooltip);
    
    btn.onmouseenter = () => {
      btn.style.background = "#555";
      btn.style.borderColor = "#777";
      tooltip.style.opacity = "1";
    };
    btn.onmouseleave = () => {
      btn.style.background = "#444";
      btn.style.borderColor = "#666";
      tooltip.style.opacity = "0";
    };
    
    // Add icon
    const icon = document.createElement("img");
    icon.src = getActionIcon(actionDef, unitType);
    icon.style.cssText = "width:64px; height:64px; object-fit:contain;";
    icon.onerror = () => {
      // Show fallback text if icon fails to load
      icon.style.display = "none";
      btn.textContent = actionDef.label.charAt(0).toUpperCase();
      btn.style.fontSize = "32px";
      btn.style.fontWeight = "bold";
    };
    btn.appendChild(icon);
    
    btn.onclick = () => {
      // Convert API response format to internal format
      const internalAction = {
        kind: actionDef.kind,
        params: actionDef.params || {},
        label: actionDef.label
      };
      addActionToStep(unitId, internalAction);
    };
    
    return btn;
  }

  function addActionToStep(unitId, actionDef) {
    if (!state.steps[unitId] || state.steps[unitId].length === 0) {
      // Create first step if none exists
      addStep(unitId, document.getElementById("actions-modal-steps-container"));
    }
    
    const lastStep = state.steps[unitId][state.steps[unitId].length - 1];
    const priority = lastStep.actions.length;
    
    const action = {
      id: `${unitId}-action-${state.nextActionId++}`,
      action_type: actionDef.kind,
      priority: priority,
      params: { ...actionDef.params }
    };
    
    if (actionDef.kind === "gather") {
      action.target = defaultResourceTarget(actionDef.params.resource);
    }
    
    if (actionDef.kind === "build" && actionDef.params.building_type) {
      // For build actions, we might want to specify target
      // For now, generate a target ID
      const buildingType = actionDef.params.building_type;
      const count = Object.keys(state.units).filter(id => 
        state.units[id].type === buildingType
      ).length;
      action.target = `${buildingType}-${count + 1}`;
      action.params.target = action.target;
    }
    
    if (actionDef.kind === "lure_boar") {
      // For lure_boar actions, count existing lure_boar actions across all units
      // to determine the next boar target (boar-1, boar-2, etc.)
      let boarCount = 0;
      for (const unitId in state.steps) {
        for (const step of state.steps[unitId]) {
          for (const act of step.actions || []) {
            if (act.action_type === "lure_boar") {
              boarCount++;
            }
          }
        }
      }
      // Also check in the current step being added to
      if (lastStep.actions) {
        for (const act of lastStep.actions) {
          if (act.action_type === "lure_boar") {
            boarCount++;
          }
        }
      }
      // Increment to get the next boar number (boarCount + 1)
      action.target = `boar-${boarCount + 1}`;
    }
    
    lastStep.actions.push(action);
    
    const container = document.getElementById("actions-modal-steps-container");
    if (container) renderStepsModal(unitId, container);
  }

  function getAllActionTriggers(unitId) {
    const triggers = [
      { value: "on_creation", label: "On Creation" }
    ];
    
    // Get all actions from simulation result to create trigger list
    // This allows steps to be triggered by actions from any unit in previous simulation
    if (state.simResult && state.simResult.units) {
      Object.entries(state.simResult.units).forEach(([unitId, unit]) => {
        if (unit.timeline) {
          unit.timeline.forEach(action => {
            // Skip blank, idle, and walk actions
            if (action.kind === "blank" || action.kind === "idle" || action.kind === "walk") {
              return;
            }
            
            // Use action_id if available, otherwise generate one
            const actionId = action.action_id || `${unitId}-${action.kind}-${action.start}`;
            const label = `${unitId}: ${getActionLabelFromResult(action)}`;
            
            // Only add if not already in triggers (avoid duplicates)
            if (!triggers.find(t => t.value === actionId)) {
              triggers.push({
                value: actionId,
                label: label
              });
            }
          });
        }
      });
    }
    
    // Also get actions from current steps (for actions that haven't been simulated yet)
    Object.keys(state.steps).forEach(id => {
      state.steps[id].forEach(step => {
        step.actions.forEach(action => {
          if (action.id) {
            const label = `${id}: ${getActionLabel(action)}`;
            if (!triggers.find(t => t.value === action.id)) {
              triggers.push({
                value: action.id,
                label: label
              });
            }
          }
        });
      });
    });
    
    return triggers;
  }

  function getActionLabel(action) {
    if (action.action_type === "gather") {
      return `Gather ${action.params.resource || "resource"}`;
    } else if (action.action_type === "build") {
      return `Build ${action.params.building_type || "building"}`;
    } else if (action.action_type === "produce") {
      return `Produce ${action.params.unit_type || "unit"}`;
    } else if (action.action_type === "research") {
      return `Research ${action.params.tech || "tech"}`;
    }
    return action.action_type || "Unknown";
  }

  function getTriggerLabel(triggerValue, unitId) {
    if (triggerValue === "on_creation") {
      return "On Creation";
    }
    // Find the action with this ID
    const triggers = getAllActionTriggers(unitId);
    const found = triggers.find(t => t.value === triggerValue);
    return found ? found.label : triggerValue;
  }

  function filterTriggerOptions(searchText, dropdown) {
    const options = dropdown.querySelectorAll("div[data-value]");
    const searchLower = searchText.toLowerCase();
    options.forEach(opt => {
      const label = opt.textContent.toLowerCase();
      if (label.includes(searchLower)) {
        opt.style.display = "block";
      } else {
        opt.style.display = "none";
      }
    });
  }

  function saveStepsForUnit(unitId) {
    // Steps are already saved in state.steps[unitId]
    // This function can be used for validation or cleanup if needed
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
        // { kind: "gather", params: { resource: "farm" }, label: "Gather Farm" },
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
    console.log("=== buildPayload() called ===");
    console.log("state.simResult exists:", !!state.simResult);
    console.log("state.simResult.payload exists:", !!(state.simResult && state.simResult.payload));
    console.log("state.originalUnitIds:", Array.from(state.originalUnitIds));
    console.log("state.units keys:", Object.keys(state.units));
    console.log("state.steps keys:", Object.keys(state.steps));
    
    // Always build payload from scratch with only starting units
    // This ensures every simulation starts fresh, similar to pre-loaded build orders
    console.log("Building payload with only starting units");
    const basePayload = {
      starting_state: {
        food: state.startingState.food,
        wood: state.startingState.wood,
        gold: state.startingState.gold,
        stone: state.startingState.stone,
        villagers: state.startingState.villagers,
        scout: state.startingState.scout,
        tc: state.startingState.tc,
      },
      map_data: state.mapData || {},
      units: {},
      actions: {},
      max_time: state.maxTime,
    };
    
    // Only include starting units based on starting_state, not units created during simulation
    const vils = state.startingState.villagers;
    for (let i = 1; i <= vils; i++) {
      const id = `vil-${i}`;
      if (state.units[id]) {
        basePayload.units[id] = state.units[id];
        console.log(`  Added starting unit: ${id}`, state.units[id]);
      }
    }
    if (state.startingState.scout && state.units["scout-1"]) {
      basePayload.units["scout-1"] = state.units["scout-1"];
      console.log(`  Added starting unit: scout-1`, state.units["scout-1"]);
    }
    if (state.startingState.tc && state.units["TC-1"]) {
      basePayload.units["TC-1"] = state.units["TC-1"];
      console.log(`  Added starting unit: TC-1`, state.units["TC-1"]);
    }
    console.log("Payload units (starting only):", Object.keys(basePayload.units));
    
    // Convert steps to actions format for payload
    console.log("Converting steps to actions format");
    basePayload.actions = {};
    Object.keys(state.steps).forEach((unitId) => {
      if (state.steps[unitId] && state.steps[unitId].length > 0) {
        console.log(`  Processing steps for ${unitId}:`, state.steps[unitId]);
        // Convert steps to the format expected by backend
        basePayload.actions[unitId] = state.steps[unitId].map(step => {
          const convertedStep = {
            id: step.id,
            trigger: step.trigger,
            actions: step.actions.map(action => {
              const convertedAction = {
                id: action.id,
                action_type: action.action_type,
                priority: action.priority,
                params: action.params,
                target: action.target
              };
              if (action.action_type === "build") {
                console.log(`    Build action: target=${action.target}, params=`, action.params);
              }
              return convertedAction;
            })
          };
          return convertedStep;
        });
        console.log(`  Converted actions for ${unitId}:`, basePayload.actions[unitId]);
      }
    });
    console.log("Final basePayload.actions keys:", Object.keys(basePayload.actions));
    
    // Fallback to old actions format if no steps (backward compatibility)
    if (Object.keys(basePayload.actions).length === 0) {
      Object.keys(state.actions).forEach((unitId) => {
        if (state.actions[unitId] && state.actions[unitId].length > 0) {
          basePayload.actions[unitId] = state.actions[unitId];
        }
      });
    }
    
    // Always use current max_time from the input field
    basePayload.max_time = state.maxTime;
    
    // Always use current map_data
    basePayload.map_data = state.mapData || {};
    
    console.log("=== Final payload ===");
    console.log("Payload units:", Object.keys(basePayload.units));
    console.log("Payload actions keys:", Object.keys(basePayload.actions));
    console.log("Full payload:", JSON.stringify(basePayload, null, 2));
    console.log("=== End buildPayload() ===");
    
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
      
      // Reset state.units to only starting units, then merge units from simulation result
      // This ensures we only show units that exist in the current simulation
      state.units = {};
      const vils = state.startingState.villagers;
      for (let i = 1; i <= vils; i++) {
        const id = `vil-${i}`;
        state.units[id] = { type: "villager" };
        if (!state.actions[id]) state.actions[id] = [];
        if (!state.steps[id]) state.steps[id] = [];
      }
      if (state.startingState.scout) {
        state.units["scout-1"] = { type: "scout" };
        if (!state.actions["scout-1"]) state.actions["scout-1"] = [];
        if (!state.steps["scout-1"]) state.steps["scout-1"] = [];
      }
      if (state.startingState.tc) {
        state.units["TC-1"] = { type: "TownCenter" };
        if (!state.actions["TC-1"]) state.actions["TC-1"] = [];
        if (!state.steps["TC-1"]) state.steps["TC-1"] = [];
      }
      
      // Merge units from simulation result into state.units
      // This ensures newly created units (like produced villagers, buildings) appear in the timeline
      // IMPORTANT: Replace state.units with units from simulation result to avoid duplicates
      // The simulation result has the authoritative list of units (including TC-1 from backend)
      if (data.units) {
        // Clear existing units and use only units from simulation result
        // This prevents duplicates (e.g., TC-1 from initDefaultUnits + TC-1 from simulation)
        state.units = {};
        Object.keys(data.units).forEach((unitId) => {
          state.units[unitId] = { type: data.units[unitId].type };
          // Initialize actions and steps arrays if needed
          if (!state.actions[unitId]) {
            state.actions[unitId] = [];
          }
          if (!state.steps[unitId]) {
            state.steps[unitId] = [];
          }
        });
      }
      
      // Update state.steps from the returned payload
      // Check if payload has steps format or old actions format
      if (data.payload && data.payload.actions) {
        Object.keys(data.payload.actions).forEach((unitId) => {
          const actionsData = data.payload.actions[unitId];
          // Check if it's steps format (array with trigger property)
          if (Array.isArray(actionsData) && actionsData.length > 0 && actionsData[0].trigger !== undefined) {
            state.steps[unitId] = actionsData;
          } else {
            // Old format - convert to steps or keep as actions
            state.actions[unitId] = actionsData || [];
          }
        });
      }
      
      if (resultsBox) resultsBox.textContent = JSON.stringify(data, null, 2);
      renderTimelineGrid();
      renderResourceChart();
      setupCopyButton();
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

    // Include units that have steps but don't exist yet (for pending actions)
    const allUnitIds = new Set(Object.keys(state.units));
    Object.keys(state.steps).forEach(unitId => {
      if (state.steps[unitId] && state.steps[unitId].length > 0) {
        allUnitIds.add(unitId);
      }
    });

    const unitsOrdered = Array.from(allUnitIds).sort((a, b) => {
      // TC always first
      if (a === "TC-1") return -1;
      if (b === "TC-1") return 1;
      // Scout always second
      if (a === "scout-1") return -1;
      if (b === "scout-1") return 1;
      
      // For villagers (vil-X), sort numerically by the number
      const aMatch = a.match(/^vil-(\d+)$/);
      const bMatch = b.match(/^vil-(\d+)$/);
      if (aMatch && bMatch) {
        const aNum = parseInt(aMatch[1], 10);
        const bNum = parseInt(bMatch[1], 10);
        return aNum - bNum;
      }
      // If only one is a villager, villagers come after TC/scout but before others
      if (aMatch) return -1;
      if (bMatch) return 1;
      
      // For other units, use alphabetical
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
      // Infer type from ID if unit doesn't exist yet (for pending actions)
      let unitType = u?.type;
      if (!unitType) {
        if (id.startsWith("vil-")) {
          unitType = "villager";
        } else if (id.startsWith("scout-")) {
          unitType = "scout";
        } else if (id.startsWith("tc-")) {
          unitType = "tc";
        } else {
          unitType = "villager"; // Default fallback
        }
      }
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
      label.style.cssText = "padding:6px 10px; color:#fff; font-size:13px; display:flex; align-items:center; gap:6px;";
      
      // Add icon
      const icon = document.createElement("img");
      icon.src = getUnitIcon(id, unitType);
      icon.style.cssText = "width:13px; height:13px; object-fit:contain; flex-shrink:0;";
      icon.onerror = () => {
        // Hide icon if it fails to load
        icon.style.display = "none";
      };
      label.appendChild(icon);
      
      // Add text
      const text = document.createElement("span");
      text.textContent = prettyUnitName(id, unitType);
      label.appendChild(text);
      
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

  function getUnitIcon(id, type) {
    // Get icon path for a unit based on its ID and type
    if (id.startsWith("vil-")) {
      return "/img/villager.webp";
    }
    if (id === "TC-1" || type === "TownCenter" || type === "tc") {
      return "/img/town center.webp";
    }
    if (id === "scout-1" || type === "scout") {
      return "/img/scout cavalry.webp";
    }
    // For buildings, try to infer from ID (e.g., "LumberCamp-1" -> "lumber camp.webp")
    if (id.includes("-")) {
      const buildingType = id.split("-")[0];
      // Map building types to their icon filenames (handling spaces)
      const buildingIconMap = {
        "House": "house.webp",
        "LumberCamp": "lumber camp.webp",
        "Mill": "mill.webp",
        "Dock": "dock.webp",
        "Barracks": "barracks.webp",
        "ArcheryRange": "archery range.webp",
        "Stable": "stable.webp",
        "Blacksmith": "blacksmith.webp",
        "MiningCamp": "mining camp.webp",
        "Market": "market.webp",
        "Farm": "farm.webp"
      };
      const iconFile = buildingIconMap[buildingType] || `${buildingType.toLowerCase()}.webp`;
      return `/img/${iconFile}`;
    }
    return "/img/villager.webp"; // default fallback
  }

  function prettyUnitName(id, type) {
    if (id.startsWith("vil-")) {
      const num = id.split("-")[1];
      return `Vil ${num}`;
    }
    if (id === "TC-1") return "TC";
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
        // Check target node type as fallback for hunt/boar
        const target = a.target || "";
        if (r === "Sheep" || r === "sheep" || target.startsWith("sheep-")) {
          return "gather_sheep";
        }
        if (r === "Farm" || r === "farm" || target.startsWith("farm-")) {
          return "gather_farm";
        }
        if (r === "Hunt" || r === "hunt" || r === "Deer" || 
            target.startsWith("boar-") || target.startsWith("hunt-")) {
          return "gather_hunt";
        }
        if (r === "Berries" || r === "berries") return "gather_berries";
        if (r === "Wood" || r === "wood" || target.startsWith("wood-")) {
          return "gather_wood";
        }
        if (r === "Gold" || r === "gold" || target.startsWith("gold-")) {
          return "gather_gold";
        }
        if (r === "Stone" || r === "stone" || target.startsWith("stone-")) {
          return "gather_stone";
        }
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
    if (populationChart) {
      populationChart.destroy();
      populationChart = null;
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

    // Render population chart
    renderPopulationChart();

    // After chart renders, re-render timeline to match time scale
    setTimeout(() => {
      renderTimelineGrid();
    }, 100);
  }

  function renderPopulationChart() {
    const res = state.simResult;
    if (!res) return;

    const time = res.time || [];
    const population = res.resources?.population || [];
    const populationCap = res.resources?.populationCap || [];

    const canvas = document.getElementById("population-chart");
    if (!canvas) return;

    if (populationChart) {
      populationChart.destroy();
      populationChart = null;
    }

    populationChart = new Chart(canvas, {
      type: "line",
      data: {
        labels: time,
        datasets: [
          { 
            label: "Population (Used)", 
            data: population, 
            fill: false,
            borderColor: "rgb(255, 99, 132)",
            backgroundColor: "rgba(255, 99, 132, 0.2)",
          },
          { 
            label: "Population Cap", 
            data: populationCap, 
            fill: false,
            borderColor: "rgb(54, 162, 235)",
            backgroundColor: "rgba(54, 162, 235, 0.2)",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { title: { display: true, text: "Time (s)" } },
          y: { 
            title: { display: true, text: "Population" },
            beginAtZero: true,
          },
        },
      },
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();

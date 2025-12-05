from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Literal, Any
import json
from pathlib import Path


# =============================================================================
# Build Order Persistence Service
# =============================================================================

class BuildOrderService:
    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / 'data'
        self.build_orders_file = self.data_dir / 'build_orders.json'

    def get_all_build_orders(self):
        try:
            with open(self.build_orders_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def get_build_order(self, build_order_id):
        for bo in self.get_all_build_orders():
            if bo.get("id") == build_order_id:
                return bo
        return None

    def save_build_order(self, build_order):
        data = self.get_all_build_orders()
        data.append(build_order)
        with open(self.build_orders_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# =============================================================================
# Enumerations / Constants
# =============================================================================

TaskKind = Literal[
    "idle",
    "gather",
    "build",
    "research",
    "train",
    "age_up",
    "scout",
    "walk",
]

WorldTaskKind = Literal[
    "gather",
    "build",
    "research",
    "train",
    "age_up",
    "scout",
]

ResourceType = Literal["Sheep", "Hunt", "Berries", "Farm", "Wood", "Gold", "Stone"]


# =============================================================================
# Simulation Settings
# =============================================================================

@dataclass
class SimSettings:
    tick_seconds: int = 1
    villager_train_time: int = 25

    gather_rates: Dict[str, float] = field(default_factory=lambda: {
        "Sheep": 0.33,
        "Hunt": 0.41,
        "Berries": 0.28,
        "Farm": 0.31,
        "Wood": 0.39,
        "Gold": 0.38,
        "Stone": 0.35,
    })

    building_work: Dict[str, float] = field(default_factory=lambda: {
        "House": 25,
        "LumberCamp": 35,
        "MiningCamp": 35,
        "Mill": 35,
        "Barracks": 50,
        "ArcheryRange": 50,
        "Stable": 50,
        "Blacksmith": 40,
        "Market": 60,
        "Castle": 200,
    })

    research_times: Dict[str, int] = field(default_factory=lambda: {
        "Loom": 25,
        "Wheelbarrow": 75,
        "DoubleBitAxe": 25,
        "HorseCollar": 30,
        "Feudal": 130,
        "Castle": 160,
    })

    starting_food: int = 200
    starting_wood: int = 200
    starting_gold: int = 100
    starting_stone: int = 200

    action_costs: Dict[str, Dict[str, Dict[str, int]]] = field(
        default_factory=lambda: {
            "build": {
                "House": {"wood": 30},
                "Mill": {"wood": 100},
                "Lumber Camp": {"wood": 100},
                "Mining Camp": {"wood": 100},
                "Barracks": {"wood": 175},
            },
            "gather": {
                "Farm": {"wood": 60},
            },
            "research": {
                "Feudal": {"food": 500},
                "Loom": {"gold": 50},
            },
            "queue_villager": {
                "default": {"food": 50},
            },
        }
    )

    max_time: int = 15 * 60
    stop_when_quiet: bool = True


# =============================================================================
# WorldTask (shared objective)
# =============================================================================

@dataclass
class WorldTask:
    id: str
    kind: WorldTaskKind
    target: Dict[str, Any]

    required_work: Optional[float] = None
    # Base work for build tasks (before villager scaling)
    base_work: Optional[float] = None
    work_done: float = 0.0
    assigned_villagers: List[int] = field(default_factory=list)
    completed: bool = False


# =============================================================================
# Villager Timeline Task
# =============================================================================

@dataclass
class VillagerTask:
    actor_id: str
    kind: TaskKind
    start_time: int
    end_time: Optional[int] = None
    world_task_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)


# =============================================================================
# Resource Nodes
# =============================================================================

@dataclass
class ResourceNode:
    id: str
    type: ResourceType
    remaining: float
    decay_active: bool = False  # For sheep: decay is active
    target_decay_level: float = 0.0  # Next 100 increment to decay to


# =============================================================================
# Villager
# =============================================================================

@dataclass
class Villager:
    id: int
    tasks: List[VillagerTask] = field(default_factory=list)

    @property
    def name(self):
        return f"vil-{self.id}"

    def current_task(self) -> Optional[VillagerTask]:
        return self.tasks[-1] if self.tasks else None

    def is_idle(self, current_time: int) -> bool:
        """Check if villager is idle at the given time."""
        cur = self.current_task()
        if cur is None:
            return True
        # If task is idle, villager is idle
        if cur.kind == "idle":
            return True
        # If task hasn't started yet (start_time in future), villager is idle
        if cur.start_time > current_time:
            return True
        # Task is complete if it has an end_time and that time has passed
        if cur.end_time is not None and cur.end_time <= current_time:
            return True
        # If task has no end_time, it's still ongoing (villager is busy)
        if cur.end_time is None:
            return False
        # Otherwise, villager is busy
        return False

    def add_task(self, task: VillagerTask):
        if self.tasks and self.tasks[-1].end_time is None:
            self.tasks[-1].end_time = task.start_time
        self.tasks.append(task)

    def idle_at(self, t: int):
        cur = self.current_task()
        if cur is None or cur.kind != "idle":
            self.add_task(VillagerTask(self.name, "idle", t))


# =============================================================================
# Game State
# =============================================================================

@dataclass
class GameState:
    time: int
    food: float
    wood: float
    gold: float
    stone: float

    villagers: List[Villager] = field(default_factory=list)
    world_tasks: Dict[str, WorldTask] = field(default_factory=dict)
    resource_nodes: Dict[str, ResourceNode] = field(default_factory=dict)

    pending_actions: List[Dict[str, Any]] = field(default_factory=list)
    tc_busy_until: int = 0
    tc_queue: List[int] = field(default_factory=list)

    age: str = "Dark"

    time_series: List[int] = field(default_factory=list)
    food_series: List[float] = field(default_factory=list)
    wood_series: List[float] = field(default_factory=list)
    gold_series: List[float] = field(default_factory=list)
    stone_series: List[float] = field(default_factory=list)

    def record_resources(self):
        self.time_series.append(self.time)
        self.food_series.append(self.food)
        self.wood_series.append(self.wood)
        self.gold_series.append(self.gold)
        self.stone_series.append(self.stone)


# =============================================================================
# Initial State Creation
# =============================================================================

def create_initial_state(settings: SimSettings) -> GameState:
    state = GameState(
        time=0,
        food=settings.starting_food,
        wood=settings.starting_wood,
        gold=settings.starting_gold,
        stone=settings.starting_stone,
    )

    for i in range(1, 4):
        v = Villager(i)
        v.add_task(VillagerTask(v.name, "idle", 0))
        state.villagers.append(v)

    state.resource_nodes["sheep"] = ResourceNode("sheep", "Sheep", 800)
    state.resource_nodes["wood"] = ResourceNode("wood", "Wood", 999999)
    state.resource_nodes["berries"] = ResourceNode("berries", "Berries", 500)
    state.resource_nodes["gold"] = ResourceNode("gold", "Gold", 2000)
    state.resource_nodes["stone"] = ResourceNode("stone", "Stone", 1500)

    state.record_resources()
    return state


def create_initial_state_from_user(settings: SimSettings, overrides: dict) -> GameState:
    state = create_initial_state(settings)

    if overrides.get("food") is not None:
        state.food = overrides["food"]
    if overrides.get("wood") is not None:
        state.wood = overrides["wood"]
    if overrides.get("gold") is not None:
        state.gold = overrides["gold"]
    if overrides.get("stone") is not None:
        state.stone = overrides["stone"]

    if overrides.get("villagers") is not None:
        target = overrides["villagers"]
        current = len(state.villagers)
        if target < current:
            state.villagers = state.villagers[:target]
        else:
            for i in range(current + 1, target + 1):
                v = Villager(i)
                v.add_task(VillagerTask(v.name, "idle", 0))
                state.villagers.append(v)

    state.time_series = []
    state.food_series = []
    state.wood_series = []
    state.gold_series = []
    state.stone_series = []
    state.record_resources()

    return state


# =============================================================================
# Build Order Step Model
# =============================================================================

TriggerKind = Literal["at_time", "immediate"]

@dataclass
class StepTrigger:
    kind: TriggerKind
    value: int = 0


ActionType = Literal[
    "gather",
    "build",
    "research",
    "train",
    "queue_villager",
]

@dataclass
class PlannedStep:
    id: int
    action_type: ActionType
    actor_type: str
    params: Dict[str, Any]
    at: StepTrigger = field(default_factory=lambda: StepTrigger("immediate", 0))
    _applied: bool = field(default=False, init=False)


# =============================================================================
# Helper: Create or Retrieve Gather WorldTask
# =============================================================================

def get_or_create_gather_task(state: GameState, resource: str) -> WorldTask:
    task_id = f"gather:{resource.lower()}"
    if task_id in state.world_tasks:
        return state.world_tasks[task_id]

    wt = WorldTask(
        id=task_id,
        kind="gather",
        target={"resource": resource},
        required_work=None
    )
    state.world_tasks[task_id] = wt
    return wt


# =============================================================================
# Helper: Create Build WorldTask
# =============================================================================

def create_build_task(state: GameState, building_type: str, settings: SimSettings) -> WorldTask:
    n = sum(1 for t in state.world_tasks.values() if t.kind == "build") + 1
    task_id = f"build:{building_type.lower()}-{n}"
    # Map building names to building_work keys (use building_type as-is for now)
    # building_work uses keys like "LumberCamp" but we receive "Lumber Camp"
    building_key = building_type.replace(" ", "")
    base_work = settings.building_work.get(building_key, 40)

    # Initial required work with 0 villagers
    # Will be updated when first villager is assigned
    # Formula: work = 3 × base × vils / (vils + 2)
    # With 0 villagers, set to base (will update on first assignment)
    initial_required = base_work

    wt = WorldTask(
        id=task_id,
        kind="build",
        target={"building_type": building_type},
        required_work=initial_required,
        base_work=base_work,
    )
    state.world_tasks[task_id] = wt
    return wt


# =============================================================================
# Helper: Create Research WorldTask
# =============================================================================

def create_research_task(state: GameState, tech: str, settings: SimSettings) -> WorldTask:
    task_id = f"research:{tech.lower()}"
    req = settings.research_times.get(tech, 30)

    wt = WorldTask(
        id=task_id,
        kind="research",
        target={"tech": tech},
        required_work=req,
    )
    state.world_tasks[task_id] = wt
    return wt


# =============================================================================
# Helper: Create Train WorldTask
# =============================================================================

def create_train_task(state: GameState, unit: str, settings: SimSettings) -> WorldTask:
    n = sum(1 for t in state.world_tasks.values() if t.kind == "train") + 1
    task_id = f"train:{unit.lower()}-{n}"

    # Placeholder — user may add real times later
    req = 30

    wt = WorldTask(
        id=task_id,
        kind="train",
        target={"unit": unit},
        required_work=req,
    )
    state.world_tasks[task_id] = wt
    return wt


# =============================================================================
# Helper: Calculate Task Start Delay
# =============================================================================

def calculate_task_delay_with_state(
    v: Villager, wt: WorldTask, state: GameState, current_time: int
) -> int:
    """
    Calculate the delay before a villager starts a task, with access to state.
    """
    # Check if this is the villager's first task (excluding initial idle)
    previous_tasks = [t for t in v.tasks if t.kind != "idle"]
    is_first_task = len(previous_tasks) == 0
    
    if is_first_task:
        # First task delays
        if wt.kind == "gather":
            resource = wt.target.get("resource", "")
            if resource == "Sheep":
                return 1
            elif resource in ("Hunt", "Deer"):
                return 1
            else:
                return 5
        elif wt.kind == "build":
            return 1
        else:
            return 5
    else:
        # Subsequent task delays
        last_task = previous_tasks[-1]
        last_kind = last_task.kind
        
        # Get previous task resource if it was a gather task
        last_resource = None
        if last_kind == "gather" and last_task.world_task_id:
            last_wt = state.world_tasks.get(last_task.world_task_id)
            if last_wt:
                last_resource = last_wt.target.get("resource", "")
        
        # Get current task resource
        current_resource = None
        if wt.kind == "gather":
            current_resource = wt.target.get("resource", "")
        
        # Check if transitioning between shepherding and hunting
        if (last_resource in ("Sheep", "Hunt", "Deer") and
                current_resource in ("Sheep", "Hunt", "Deer")):
            return 1
        
        # All other transitions: 5s
        return 5


# =============================================================================
# Dispatcher: Assign Actions to Villagers
# =============================================================================

def dispatch_pending_actions(state: GameState, settings: SimSettings):
    if not state.pending_actions:
        return

    # Get villagers who are actually idle (task completed or no task)
    idle_villagers = [
        v for v in state.villagers
        if v.is_idle(state.time)
    ]
    idle_by_id = {v.id: v for v in idle_villagers}

    new_queue = []
    for action in state.pending_actions:
        assigned_id = action.get("assigned_vil")
        world_task_id = action["world_task_id"]
        world_task = state.world_tasks.get(world_task_id)

        if world_task is None or world_task.completed:
            continue

        if assigned_id is not None:
            # Check if the specific villager is idle
            v = idle_by_id.get(assigned_id)
            if v is None:
                # Villager is busy, queue the action
                new_queue.append(action)
                continue
            assign_villager_to_world_task(v, world_task, state)
            # Remove from idle list since they're now busy
            idle_villagers.remove(v)
            idle_by_id.pop(assigned_id)
            continue

        if not idle_villagers:
            # No idle villagers available, queue the action
            new_queue.append(action)
            continue

        # Assign to next available idle villager
        v = idle_villagers.pop(0)
        idle_by_id.pop(v.id)
        assign_villager_to_world_task(v, world_task, state)

    state.pending_actions = new_queue


def assign_villager_to_world_task(v: Villager, wt: WorldTask, state: GameState):
    # Only assign if villager is not already assigned to this task
    if v.id in wt.assigned_villagers:
        return

    villager_was_new = v.id not in wt.assigned_villagers
    if villager_was_new:
        wt.assigned_villagers.append(v.id)

    # Calculate delay before starting task
    delay = calculate_task_delay_with_state(v, wt, state, state.time)
    start_time = state.time + delay

    # End any current idle task before starting new task
    cur = v.current_task()
    if cur and cur.kind == "idle" and cur.end_time is None:
        cur.end_time = start_time

    v.add_task(VillagerTask(
        actor_id=v.name,
        kind=wt.kind,
        start_time=start_time,
        world_task_id=wt.id,
    ))

    # Update required work for build tasks when villagers assigned
    if wt.kind == "build" and wt.base_work is not None and villager_was_new:
        num_villagers = len(wt.assigned_villagers)
        # Formula: work = 3 × base × vils / (vils + 2)
        wt.required_work = (3 * wt.base_work * num_villagers) / (num_villagers + 2)


# =============================================================================
# Cost Checking and Deduction
# =============================================================================

def check_and_deduct_cost(step: PlannedStep, state: GameState, settings: SimSettings) -> bool:
    """
    Check if the step can be afforded and deduct the cost.
    Returns True if cost was deducted, False if insufficient resources.

    If world_task_id is provided in params, skip cost checking (task exists).
    """
    action = step.action_type
    params = step.params

    # If assigning to existing task, don't deduct costs
    if params.get("world_task_id") and params.get("world_task_id") in state.world_tasks:
        return True

    # Get cost for this action type
    costs = settings.action_costs.get(action, {})

    if action == "build":
        building_type = str(params.get("building_type", ""))
        cost = costs.get(building_type, {})
    elif action == "gather":
        resource = str(params.get("resource", ""))
        cost = costs.get(resource, {})
    elif action == "research":
        tech = str(params.get("tech", ""))
        cost = costs.get(tech, {})
    elif action == "queue_villager":
        cost = costs.get("default", {})
    else:
        cost = {}

    # Check if we have enough resources
    if cost.get("food", 0) > state.food:
        return False
    if cost.get("wood", 0) > state.wood:
        return False
    if cost.get("gold", 0) > state.gold:
        return False
    if cost.get("stone", 0) > state.stone:
        return False

    # Deduct costs
    state.food -= cost.get("food", 0)
    state.wood -= cost.get("wood", 0)
    state.gold -= cost.get("gold", 0)
    state.stone -= cost.get("stone", 0)

    return True


# =============================================================================
# Action Application (convert PlannedStep into world tasks or TC actions)
# =============================================================================

def apply_step(step: PlannedStep, state: GameState, settings: SimSettings):
    if step._applied:
        return

    # Check and deduct costs before applying
    if not check_and_deduct_cost(step, state, settings):
        # Insufficient resources - don't apply the step
        return

    step._applied = True

    actor = step.actor_type
    action = step.action_type
    params = step.params

    # -------------------------------------------------------------------------
    # TC ACTION — queue villager
    # -------------------------------------------------------------------------
    if actor == "TC" and action == "queue_villager":
        start = max(state.tc_busy_until, state.time)
        finish = start + settings.villager_train_time
        state.tc_busy_until = finish
        state.tc_queue.append(finish)
        return

    # -------------------------------------------------------------------------
    # TC ACTION — research (includes age-up)
    # -------------------------------------------------------------------------
    if actor == "TC" and action == "research":
        tech = str(params.get("tech"))
        wt = create_research_task(state, tech, settings)
        state.pending_actions.append({
            "world_task_id": wt.id,
            "assigned_vil": None
        })
        return

    # -------------------------------------------------------------------------
    # VILLAGER ACTION — build
    # -------------------------------------------------------------------------
    if actor == "Villager" and action == "build":
        btype = str(params.get("building_type"))
        assigned = params.get("id")
        world_task_id = params.get("world_task_id")

        # If world_task_id is provided, use existing task
        if world_task_id and world_task_id in state.world_tasks:
            wt = state.world_tasks[world_task_id]
        else:
            # Create new build task
            wt = create_build_task(state, btype, settings)

        state.pending_actions.append({
            "world_task_id": wt.id,
            "assigned_vil": assigned
        })
        return

    # -------------------------------------------------------------------------
    # VILLAGER ACTION — gather
    # -------------------------------------------------------------------------
    if actor == "Villager" and action == "gather":
        resource = str(params.get("resource"))
        assigned = params.get("id")
        world_task_id = params.get("world_task_id")

        # If world_task_id is provided, use existing task
        if world_task_id and world_task_id in state.world_tasks:
            wt = state.world_tasks[world_task_id]
        else:
            # Get or create gather task
            wt = get_or_create_gather_task(state, resource)

        state.pending_actions.append({
            "world_task_id": wt.id,
            "assigned_vil": assigned
        })
        return

    # -------------------------------------------------------------------------
    # BUILDING ACTION — train
    # -------------------------------------------------------------------------
    if actor == "Building" and action == "train":
        unit = str(params.get("unit"))
        wt = create_train_task(state, unit, settings)
        state.pending_actions.append({
            "world_task_id": wt.id,
            "assigned_vil": None
        })
        return


# =============================================================================
# Simulation Loop
# =============================================================================

@dataclass
class SimulationResult:
    state: GameState
    villager_timelines: Dict[int, List[VillagerTask]]
    world_tasks: Dict[str, WorldTask]
    tc_queue_count: int


def simulate(
    steps: List[PlannedStep],
    settings: Optional[SimSettings] = None,
    initial_state: Optional[GameState] = None
) -> SimulationResult:

    if settings is None:
        settings = SimSettings()

    state = initial_state if initial_state else create_initial_state(settings)

    steps = sorted(steps, key=lambda s: s.id)

    for step in steps:
        step._applied = False

    for t in range(0, settings.max_time, settings.tick_seconds):
        state.time = t

        # ---------------------------------------------------------------------
        # Apply immediate steps
        # ---------------------------------------------------------------------
        for step in steps:
            if step.at.kind == "immediate" and not step._applied:
                apply_step(step, state, settings)

        # ---------------------------------------------------------------------
        # Dispatch pending villager actions
        # ---------------------------------------------------------------------
        dispatch_pending_actions(state, settings)

        # ---------------------------------------------------------------------
        # Advance world tasks by 1 tick
        # ---------------------------------------------------------------------
        advance_world_tasks(state, settings)

        # ---------------------------------------------------------------------
        # Spawn villagers whose training completed
        # ---------------------------------------------------------------------
        spawn_ready_villagers(state, t)

        # ---------------------------------------------------------------------
        # Record resources
        # ---------------------------------------------------------------------
        state.record_resources()

        # ---------------------------------------------------------------------
        # Stop condition
        # ---------------------------------------------------------------------
        if settings.stop_when_quiet and is_sim_quiet(state, steps, t):
            break

    villager_data = {v.id: v.tasks for v in state.villagers}

    return SimulationResult(
        state=state,
        villager_timelines=villager_data,
        world_tasks=state.world_tasks,
        tc_queue_count=len(state.tc_queue),
    )


# =============================================================================
# Advance WorldTasks
# =============================================================================

def advance_world_tasks(state: GameState, settings: SimSettings):
    dt = settings.tick_seconds

    for wt in state.world_tasks.values():
        if wt.completed:
            continue

        if wt.kind == "gather":
            # Only process gather tasks that have assigned villagers
            if not wt.assigned_villagers:
                continue

            resource = wt.target["resource"]
            node = state.resource_nodes.get(resource.lower())
            if node is None or node.remaining <= 0:
                for vid in wt.assigned_villagers:
                    v = vill_by_id(state, vid)
                    if v:
                        v.idle_at(state.time)
                wt.completed = True
                continue

            # Only count villagers who have actually started (past delay)
            total_rate = 0.0
            active_villagers = []
            for vid in wt.assigned_villagers:
                v = vill_by_id(state, vid)
                if v:
                    # Check if villager has started this task
                    for task in v.tasks:
                        if (task.world_task_id == wt.id and
                                task.start_time <= state.time):
                            rate = settings.gather_rates.get(resource, 0.0)
                            total_rate += rate
                            active_villagers.append(vid)
                            break

            # Only gather if there are active villagers
            if active_villagers:
                gathered = total_rate * dt
                node.remaining = max(0.0, node.remaining - gathered)

            if resource in ("Sheep", "Hunt", "Berries", "Farm"):
                state.food += gathered
            elif resource == "Wood":
                state.wood += gathered
            elif resource == "Gold":
                state.gold += gathered
            elif resource == "Stone":
                state.stone += gathered

            if node.remaining <= 0:
                for vid in wt.assigned_villagers:
                    v = vill_by_id(state, vid)
                    if v:
                        # Set end_time on the gather task before making idle
                        cur = v.current_task()
                        if cur and cur.world_task_id == wt.id and cur.end_time is None:
                            cur.end_time = state.time
                        v.idle_at(state.time)
                wt.completed = True

        elif wt.kind == "build":
            if wt.required_work is None:
                continue

            # Only count villagers who have actually started (past delay)
            active_count = 0
            for vid in wt.assigned_villagers:
                v = vill_by_id(state, vid)
                if v:
                    # Check if villager has started this task
                    for task in v.tasks:
                        if (task.world_task_id == wt.id and
                                task.start_time <= state.time):
                            active_count += 1
                            break

            # Only do work if there are active villagers
            if active_count > 0:
                for _ in range(active_count):
                    wt.work_done += dt

            if wt.work_done >= wt.required_work:
                wt.completed = True
                for vid in wt.assigned_villagers:
                    v = vill_by_id(state, vid)
                    if v:
                        v.idle_at(state.time)

        elif wt.kind == "research":
            if wt.required_work is None:
                continue

            wt.work_done += dt

            if wt.work_done >= wt.required_work:
                wt.completed = True
                tech = wt.target["tech"]
                if tech in ("Feudal", "Castle"):
                    state.age = tech
                for vid in wt.assigned_villagers:
                    v = vill_by_id(state, vid)
                    if v:
                        v.idle_at(state.time)

        elif wt.kind == "train":
            wt.work_done += dt
            if wt.work_done >= wt.required_work:
                wt.completed = True
                for vid in wt.assigned_villagers:
                    v = vill_by_id(state, vid)
                    if v:
                        v.idle_at(state.time)

    # Handle sheep decay AFTER gathering (so decay continues even as
    # gathering reduces the remaining amount)
    sheep_node = state.resource_nodes.get("sheep")
    if sheep_node and sheep_node.type == "Sheep" and sheep_node.remaining > 0:
        # Check if any gather task for sheep has villagers
        sheep_task = None
        for wt in state.world_tasks.values():
            if (wt.kind == "gather" and not wt.completed and
                    wt.target.get("resource") == "Sheep"):
                sheep_task = wt
                break

        has_villagers = (
            sheep_task is not None and
            len(sheep_task.assigned_villagers) > 0
        )

        # Start decay when villagers begin working
        if has_villagers and not sheep_node.decay_active:
            sheep_node.decay_active = True
            # Set target to next 100 increment below current
            # Using (remaining-1)//100*100 to get next 100 increment down
            sheep_node.target_decay_level = max(
                0, ((sheep_node.remaining - 1) // 100) * 100
            )

        # Apply decay if active and above target
        if sheep_node.decay_active and sheep_node.remaining > sheep_node.target_decay_level:
            decay_rate = 0.25  # food per second
            decay_amount = decay_rate * dt
            sheep_node.remaining = max(
                sheep_node.target_decay_level,
                sheep_node.remaining - decay_amount
            )

        # Check if we've reached the target (after decay and gathering)
        if sheep_node.decay_active and sheep_node.remaining <= sheep_node.target_decay_level:
            if has_villagers:
                # Villagers still working - set new target to next 100
                # increment below current
                new_target = max(
                    0, ((sheep_node.remaining - 1) // 100) * 100
                )
                # Only update if we can decay further
                if new_target < sheep_node.remaining:
                    sheep_node.target_decay_level = new_target
                else:
                    # Already at or below target, stop decay
                    sheep_node.decay_active = False
            else:
                # No villagers - stop decay at this 100 increment
                sheep_node.decay_active = False


# =============================================================================
# Spawn Newly Trained Villagers
# =============================================================================

def spawn_ready_villagers(state: GameState, t: int):
    ready = [finish for finish in state.tc_queue if finish <= t]
    if not ready:
        return

    remaining = [finish for finish in state.tc_queue if finish > t]
    state.tc_queue = remaining

    for _ in ready:
        new_id = len(state.villagers) + 1
        v = Villager(new_id)
        v.add_task(VillagerTask(v.name, "idle", t))
        state.villagers.append(v)


# =============================================================================
# Simulation Quiet Check
# =============================================================================

def is_sim_quiet(state: GameState, steps: List[PlannedStep], t: int) -> bool:
    pending_tc = any(finish > t for finish in state.tc_queue)
    if pending_tc:
        return False

    pending_actions_exist = len(state.pending_actions) > 0
    if pending_actions_exist:
        return False

    unapplied_steps = any(not s._applied for s in steps)
    if unapplied_steps:
        return False

    active_tasks = any(not wt.completed for wt in state.world_tasks.values())
    if active_tasks:
        return False

    return True


# =============================================================================
# Villager Lookup Helper
# =============================================================================

def vill_by_id(state: GameState, vid: int) -> Optional[Villager]:
    for v in state.villagers:
        if v.id == vid:
            return v
    return None


# =============================================================================
# Additional Helpers (Resource Helpers etc.)
# =============================================================================

def get_resource_node(state: GameState, resource: str) -> Optional[ResourceNode]:
    key = resource.lower()
    return state.resource_nodes.get(key)


# =============================================================================
# Step Parsing — Convert frontend JSON action list into PlannedStep objects
# =============================================================================

def parse_steps(raw_steps: List[Dict[str, Any]]) -> List[PlannedStep]:
    steps: List[PlannedStep] = []
    for i, raw in enumerate(raw_steps, start=1):
        action_type = raw.get("action_type")
        actor_type = raw.get("actor_type", "Villager")
        params = raw.get("params", {}) or {}

        trigger_raw = raw.get("at", {})
        kind = trigger_raw.get("kind", "immediate")
        value = trigger_raw.get("value", 0)
        trigger = StepTrigger(kind=kind, value=value)

        steps.append(
            PlannedStep(
                id=i,
                action_type=action_type,
                actor_type=actor_type,
                params=params,
                at=trigger,
            )
        )
    return steps


# =============================================================================
# Simulation Wrapper — used by Flask route
# =============================================================================

def run_simulation_from_payload(payload: Dict[str, Any]) -> SimulationResult:
    raw_steps = payload.get("steps", [])
    raw_starting = payload.get("starting_state", {})
    max_time = payload.get("max_time", None)

    settings = SimSettings()
    if max_time is not None:
        settings.max_time = int(max_time)

    steps = parse_steps(raw_steps)
    initial_state = create_initial_state_from_user(settings, raw_starting)

    return simulate(steps, settings, initial_state)


# =============================================================================
# Serialization Helpers
# =============================================================================

def serialize_simulation_result(result: SimulationResult) -> Dict[str, Any]:
    state = result.state

    villagers_out = {}
    for v in state.villagers:
        villagers_out[v.id] = [
            {
                "kind": t.kind,
                "start_time": t.start_time,
                "end_time": t.end_time,
                "world_task_id": t.world_task_id,
                "data": t.data,
            }
            for t in v.tasks
        ]

    world_tasks_out = {}
    for tid, wt in state.world_tasks.items():
        world_tasks_out[tid] = {
            "kind": wt.kind,
            "target": wt.target,
            "required_work": wt.required_work,
            "work_done": wt.work_done,
            "assigned_villagers": wt.assigned_villagers,
            "completed": wt.completed,
        }

    return {
        "time": state.time_series,
        "resources": {
            "food": state.food_series,
            "wood": state.wood_series,
            "gold": state.gold_series,
            "stone": state.stone_series,
        },
        "age": state.age,
        "villagers": villagers_out,
        "world_tasks": world_tasks_out,
        "tc_queue_count": result.tc_queue_count,
    }


# =============================================================================
# Public API Exposure
# =============================================================================

__all__ = [
    "BuildOrderService",
    "SimSettings",
    "WorldTask",
    "VillagerTask",
    "ResourceNode",
    "Villager",
    "GameState",
    "PlannedStep",
    "StepTrigger",
    "parse_steps",
    "simulate",
    "run_simulation_from_payload",
    "serialize_simulation_result",
]

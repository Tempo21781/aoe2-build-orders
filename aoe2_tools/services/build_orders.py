"""
Build order service logic
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Literal
import json
from pathlib import Path


class BuildOrderService:
    """Service for managing build orders"""

    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / 'data'
        self.build_orders_file = self.data_dir / 'build_orders.json'

    def get_all_build_orders(self):
        """Get all build orders"""
        try:
            with open(self.build_orders_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return []
        except json.JSONDecodeError:
            return []

    def get_build_order(self, build_order_id):
        """Get a specific build order by ID"""
        build_orders = self.get_all_build_orders()
        for bo in build_orders:
            if bo.get('id') == build_order_id:
                return bo
        return None

    def save_build_order(self, build_order):
        """Save a build order"""
        build_orders = self.get_all_build_orders()
        build_orders.append(build_order)
        with open(self.build_orders_file, 'w', encoding='utf-8') as f:
            json.dump(build_orders, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Simulation settings / constants
# ---------------------------------------------------------------------------
@dataclass
class SimSettings:
    """
    Tunable simulation parameters for the MVP.
    All numbers are rough defaults; replace with Survivalist's data.
    """

    # Time step in seconds
    tick_seconds: int = 1

    # Basic eco constants
    villager_train_time: int = 25

    gather_rates: Dict[str, float] = field(
        default_factory=lambda: {
            "Sheep": 0.33,   # food/sec
            "Hunt": 0.41,
            "Berries": 0.28,
            "Farm": 0.31,
            "Wood": 0.39,
            "Gold": 0.38,
            "Stone": 0.35,
        }
    )

    # Tech / age up times (seconds)
    tc_research_times: Dict[str, int] = field(
        default_factory=lambda: {
            "Loom": 25,
            "Wheelbarrow": 75,
        }
    )

    age_up_times: Dict[str, int] = field(
        default_factory=lambda: {
            "Feudal": 130,
            "Castle": 160,
        }
    )

    # Starting resources (generic civ, standard Arabia)
    starting_food: int = 200
    starting_wood: int = 200
    starting_gold: int = 100
    starting_stone: int = 200

    # Simulation horizon (seconds)
    max_time: int = 15 * 60  # 15 minutes for now

    # If True, stop the simulation early once the TC is idle
    # and there are no more unapplied build steps.
    stop_when_tc_idle: bool = True


# ---------------------------------------------------------------------------
# Core simulation entities
# ---------------------------------------------------------------------------


TaskKind = Literal[
    "idle",
    "gather",
    "build",
    "walk",
    "research",
    "train",
    "age_up",
    "scout",
]

ResourceType = Literal["Sheep", "Hunt", "Berries", "Farm", "Wood", "Gold", "Stone"]


@dataclass
class Task:
    actor_id: str  # e.g. "vil-1", "tc", "scout"
    kind: TaskKind
    start_time: int
    end_time: Optional[int] = None  # None = still ongoing
    data: Dict[str, object] = field(default_factory=dict)

    @property
    def duration(self) -> Optional[int]:
        if self.end_time is None:
            return None
        return self.end_time - self.start_time


@dataclass
class ResourceNode:
    id: str
    type: ResourceType
    remaining: float
    location: str = "base"  # abstract for now ("base", "woodline_1", etc.)


@dataclass
class Villager:
    id: int
    tasks: List[Task] = field(default_factory=list)

    @property
    def name(self) -> str:
        return f"vil-{self.id}"

    def current_task(self) -> Optional[Task]:
        return self.tasks[-1] if self.tasks else None

    def add_task(self, task: Task) -> None:
        # End previous task at this new task's start
        if self.tasks and self.tasks[-1].end_time is None:
            self.tasks[-1].end_time = task.start_time
        self.tasks.append(task)

    def ensure_idle(self, time: int) -> None:
        """Ensure the villager has an idle task starting at `time`."""
        cur = self.current_task()
        if cur is None or cur.kind != "idle":
            self.add_task(Task(actor_id=self.name, kind="idle", start_time=time))


@dataclass
class GameState:
    time: int
    food: float
    wood: float
    gold: float
    stone: float

    villagers: List[Villager] = field(default_factory=list)
    age: str = "Dark"

    # TC production
    tc_busy_until: int = 0
    pending_vill_spawns: List[int] = field(default_factory=list)

    # Resource nodes by id
    resource_nodes: Dict[str, ResourceNode] = field(default_factory=dict)

    # History for plotting
    time_series: List[int] = field(default_factory=list)
    food_series: List[float] = field(default_factory=list)
    wood_series: List[float] = field(default_factory=list)
    gold_series: List[float] = field(default_factory=list)
    stone_series: List[float] = field(default_factory=list)

    def record_resources(self) -> None:
        self.time_series.append(self.time)
        self.food_series.append(self.food)
        self.wood_series.append(self.wood)
        self.gold_series.append(self.gold)
        self.stone_series.append(self.stone)


# ---------------------------------------------------------------------------
# Build-order step model (what the user edits)
# ---------------------------------------------------------------------------


TriggerKind = Literal["at_time", "at_villager_pop"]


@dataclass
class StepTrigger:
    kind: TriggerKind
    value: int  # seconds for at_time, vill pop for at_villager_pop


ActorType = Literal["TC", "Villagers", "Scout", "ProductionBuilding"]

ActionType = Literal[
    "TC_QUEUE_VILS",
    "TC_AGE_UP",
    "TC_RESEARCH",
    "VIL_ASSIGN_GATHER",
    "VIL_BUILD",
    "PROD_TRAIN_UNIT",
    "SCOUT_SCOUT",
    "SCOUT_LURE_DEER",
]


@dataclass
class PlannedStep:
    """
    High-level build-order step.

    Example:
    - "At 3 vils, send next 3 to Sheep"
    - "At 4:30, click Feudal"
    """

    id: int
    at: StepTrigger
    actor_type: ActorType
    action_type: ActionType
    params: Dict[str, object] = field(default_factory=dict)

    # Internal flag to avoid applying a step twice
    _applied: bool = field(default=False, init=False, repr=False)


@dataclass
class SimulationResult:
    state: GameState
    villager_timelines: Dict[int, List[Task]]


# ---------------------------------------------------------------------------
# Helpers to construct initial state
# ---------------------------------------------------------------------------


def create_initial_state(settings: SimSettings) -> GameState:
    """
    Create a generic starting state:
    - 3 villagers
    - starting resources from settings
    - simple resource nodes: 8 sheep at TC, 1 woodline, 1 gold, 1 stone
    """
    state = GameState(
        time=0,
        food=settings.starting_food,
        wood=settings.starting_wood,
        gold=settings.starting_gold,
        stone=settings.starting_stone,
    )

    # Spawn 3 starting villagers, all idle
    for i in range(1, 4):
        vil = Villager(id=i)
        vil.add_task(Task(actor_id=vil.name, kind="idle", start_time=0))
        state.villagers.append(vil)

    # Basic resource nodes (numbers are just placeholders)
    state.resource_nodes["sheep-1"] = ResourceNode(
        id="sheep-1", type="Sheep", remaining=8 * 100
    )  # 8 sheep x 100F
    state.resource_nodes["woodline-1"] = ResourceNode(
        id="woodline-1", type="Wood", remaining=9999
    )
    state.resource_nodes["berries-1"] = ResourceNode(
        id="berries-1", type="Berries", remaining=4 * 125
    )
    state.resource_nodes["gold-1"] = ResourceNode(
        id="gold-1", type="Gold", remaining=2000
    )
    state.resource_nodes["stone-1"] = ResourceNode(
        id="stone-1", type="Stone", remaining=1500
    )

    state.record_resources()
    return state


# ---------------------------------------------------------------------------
# Core simulation
# ---------------------------------------------------------------------------


def simulate(steps: List[PlannedStep], settings: Optional[SimSettings] = None) -> SimulationResult:
    """
    Run a simple, 1-second-tick simulation for the given build-order steps.

    MVP support:
    - TC_QUEUE_VILS
    - VIL_ASSIGN_GATHER (Sheep/Wood/etc.)
    - TC_AGE_UP (Feudal)
    """
    if settings is None:
        settings = SimSettings()

    # Ensure steps are processed in a stable order
    steps = sorted(steps, key=lambda s: (s.at.kind, s.at.value, s.id))

    state = create_initial_state(settings)

    for t in range(0, settings.max_time, settings.tick_seconds):
        state.time = t

        # 1) Apply build-order steps whose trigger is satisfied
        for step in steps:
            if step._applied:
                continue
            if _should_apply_step(step, state):
                _apply_step(step, state, settings)
                step._applied = True

        # 2) Spawn villagers whose training has finished
        _spawn_queued_villagers(state)

        # 3) Advance all ongoing tasks by one tick (gathering, etc.)
        _advance_tasks_one_tick(state, settings)

        # 4) Record resource history for graphs
        state.record_resources()

        # 5) Early stopping: TC idle + no more steps to apply
        if settings.stop_when_tc_idle and _is_simulation_quiet(state, steps):
            break

    vill_timelines = {v.id: v.tasks for v in state.villagers}
    return SimulationResult(state=state, villager_timelines=vill_timelines)


def _is_simulation_quiet(state: GameState, steps: List[PlannedStep]) -> bool:
    """
    Return True if there's nothing meaningful left to simulate.

    For the MVP we define that as:
    - TC is not busy (no current training)
    - No villagers queued to spawn
    - No unapplied build-order steps remain
    """
    tc_busy = state.tc_busy_until > state.time
    pending_spawns = any(t > state.time for t in state.pending_vill_spawns)
    unapplied_steps = any(not s._applied for s in steps)

    if tc_busy:
        return False
    if pending_spawns:
        return False
    if unapplied_steps:
        return False

    return True


def _should_apply_step(step: PlannedStep, state: GameState) -> bool:
    if step.at.kind == "at_time":
        return state.time >= step.at.value
    if step.at.kind == "at_villager_pop":
        return len(state.villagers) >= step.at.value
    return False


def _apply_step(step: PlannedStep, state: GameState, settings: SimSettings) -> None:
    """
    Apply a single high-level step to the current state by creating tasks
    and/or scheduling future events (e.g. villager spawns, age up).
    """
    if step.actor_type == "TC":
        if step.action_type == "TC_QUEUE_VILS":
            count = int(step.params.get("count", 1))
            for _ in range(count):
                start = max(state.tc_busy_until, state.time)
                finish = start + settings.villager_train_time
                state.tc_busy_until = finish
                state.pending_vill_spawns.append(finish)

        elif step.action_type == "TC_AGE_UP":
            target_age = str(step.params.get("target_age", "Feudal"))
            age_time = settings.age_up_times.get(target_age, 130)
            # For MVP, we just schedule an age-up "task" on the TC timeline.
            # A full model would create a TC Task; here we just set age later.
            # You can extend this to add a TC Task if you want a TC timeline.
            def _set_age_later(state_ref: GameState, done_time: int, age: str) -> None:
                # This is a placeholder; for now we just flip age immediately.
                # You could store a list of scheduled callbacks if you want.
                if state_ref.time >= done_time:
                    state_ref.age = age

            # For now, just set age instantly (MVP hack); replace with proper scheduling
            _set_age_later(state, state.time + age_time, target_age)

        # TC_RESEARCH (Loom, Wheelbarrow) can be added here later

    elif step.actor_type == "Villagers":
        if step.action_type == "VIL_ASSIGN_GATHER":
            resource_type = str(step.params.get("resource_type", "Sheep"))
            count = int(step.params.get("count", 1))
            _assign_villagers_to_gather(state, resource_type, count, settings)

    # Other actor types (Scout, ProductionBuilding, etc.) can be added later.


def _spawn_queued_villagers(state: GameState) -> None:
    """Spawn any villagers whose training completion time == current time."""
    # Process in a stable way
    ready_times = [t for t in state.pending_vill_spawns if t <= state.time]
    if not ready_times:
        return

    remaining = [t for t in state.pending_vill_spawns if t > state.time]
    state.pending_vill_spawns = remaining

    for _ in ready_times:
        new_id = len(state.villagers) + 1
        vil = Villager(id=new_id)
        vil.add_task(Task(actor_id=vil.name, kind="idle", start_time=state.time))
        state.villagers.append(vil)


def _assign_villagers_to_gather(
    state: GameState, resource_type: str, count: int, settings: SimSettings
) -> None:
    """
    Assign `count` idle villagers to gather a given resource type.
    For MVP, we always use a single generic node per resource type.
    """
    # Find the resource node to use
    node = _pick_resource_node(state, resource_type)
    if node is None:
        return

    # Pick idle villagers
    idle_vils = [
        v for v in state.villagers
        if v.current_task() is None or v.current_task().kind == "idle"
    ]
    for vil in idle_vils[:count]:
        task = Task(
            actor_id=vil.name,
            kind="gather",
            start_time=state.time,
            data={"resource_type": resource_type, "node_id": node.id},
        )
        vil.add_task(task)


def _pick_resource_node(state: GameState, resource_type: str) -> Optional[ResourceNode]:
    # Very simple MVP: any node of the requested type with remaining > 0
    for node in state.resource_nodes.values():
        if node.type == resource_type and node.remaining > 0:
            return node
    return None


def _advance_tasks_one_tick(state: GameState, settings: SimSettings) -> None:
    """
    Advance ongoing tasks by one tick.
    For MVP, we only model 'gather' tasks and update resources / node depletion.
    """
    dt = settings.tick_seconds

    for vil in state.villagers:
        current = vil.current_task()
        if current is None:
            continue

        if current.kind == "gather":
            resource_type = str(current.data.get("resource_type", "Sheep"))
            node_id = str(current.data.get("node_id"))
            node = state.resource_nodes.get(node_id)
            if node is None or node.remaining <= 0:
                # Resource is gone; vill becomes idle
                vil.ensure_idle(state.time)
                continue

            rate = settings.gather_rates.get(resource_type, 0.0)
            gathered = rate * dt

            # Deduct from node, add to stockpile
            node.remaining = max(0.0, node.remaining - gathered)
            if resource_type in ("Sheep", "Hunt", "Berries", "Farm"):
                state.food += gathered
            elif resource_type == "Wood":
                state.wood += gathered
            elif resource_type == "Gold":
                state.gold += gathered
            elif resource_type == "Stone":
                state.stone += gathered

            if node.remaining <= 0.0:
                # Depleted: end gather task, go idle
                current.end_time = state.time + dt
                vil.ensure_idle(state.time + dt)

        # Other task kinds (build, research, walk, etc.) can be handled here later.

# aoe2_tools/services/sim/units.py

from dataclasses import dataclass, field
from typing import List, Optional, Set
from aoe2_tools.services.sim.actions import Action


@dataclass
class Unit:
    id: str
    type: str
    allowed_actions: Set[str]
    actions: List[Action] = field(default_factory=list)
    current_action_index: int = 0
    location: Optional[str] = None

    def add_action(self, action: Action):
        if action.kind not in self.allowed_actions:
            raise ValueError(
                f"Unit {self.id} cannot perform action {action.kind}")

        # When adding a new action, end any previous infinite actions that
        # would overlap with it. This ensures actions are sequential and
        # prevents multiple infinite actions from running concurrently.
        if self.actions:
            # Find and end any infinite actions that overlap with the new action
            for existing_action in self.actions:
                if (existing_action.end is None and
                        action.start >= existing_action.start):
                    # This infinite action is still active and overlaps with
                    # the new action - end it at the new action's start time
                    existing_action.end = action.start

            # Find the latest end time among finite actions
            latest_end = None
            for existing_action in self.actions:
                if existing_action.end is not None:
                    # Finite action - use its end time
                    if latest_end is None or existing_action.end > latest_end:
                        latest_end = existing_action.end

            # Adjust new action start time if it overlaps with finite actions
            if latest_end is not None and action.start < latest_end:
                # Overlaps with finite action - adjust to start after it
                action.start = latest_end

            # Recalculate end time if action has a duration
            if action.end is not None and action.start != action.end:
                duration = action.end - action.start
                action.end = action.start + duration

        self.actions.append(action)
        self.actions.sort(key=lambda a: a.start)

    def current_action(self, t: int) -> Optional[Action]:
        if not self.actions:
            return None
        # Ensure index is within bounds
        if self.current_action_index >= len(self.actions):
            self.current_action_index = len(self.actions) - 1
        if self.current_action_index < 0:
            self.current_action_index = 0
        while (
            self.current_action_index < len(self.actions) - 1
            and self.actions[self.current_action_index + 1].start <= t
        ):
            self.current_action_index += 1
        action = self.actions[self.current_action_index]
        # Check if action has started
        if action.start > t:
            return None
        # Check if action has ended
        if action.end is not None and t >= action.end:
            return None
        return action


@dataclass
class Villager(Unit):
    def __init__(self, id: str):
        super().__init__(
            id=id,
            type="villager",
            allowed_actions={
                "idle",
                "walk",
                "walking",
                "gather",
                "build",
                "lure_boar",
                "blank",
            },
        )


@dataclass
class Scout(Unit):
    def __init__(self, id: str):
        super().__init__(
            id=id,
            type="scout",
            allowed_actions={
                "idle",
                "scout",
                "lure_deer",
                "discovered_sheep",
            },
        )


@dataclass
class Building(Unit):
    def __init__(self, id: str, building_type: str):
        super().__init__(
            id=id,
            type=building_type,  # e.g. "tc", "barracks", "archery_range"
            allowed_actions={"idle", "produce", "research", "build", "blank"},
        )

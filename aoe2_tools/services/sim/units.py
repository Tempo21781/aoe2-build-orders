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

        # Ensure no concurrent actions - adjust start time if needed
        if self.actions:
            # Find the latest end time among finite actions
            # For infinite actions, check if new action overlaps
            latest_end = None
            has_overlapping_infinite = False

            for existing_action in self.actions:
                if existing_action.end is None:
                    # Infinite action - if new action overlaps, mark it
                    if action.start >= existing_action.start:
                        # New action starts during/after infinite
                        has_overlapping_infinite = True
                        candidate = existing_action.start
                        if latest_end is None or candidate > latest_end:
                            latest_end = candidate
                else:
                    # Finite action - use its end time
                    if latest_end is None or existing_action.end > latest_end:
                        latest_end = existing_action.end

            # Adjust new action if it overlaps
            if latest_end is not None and action.start <= latest_end:
                # Calculate duration if action has an end time
                duration = None
                if action.end is not None:
                    duration = action.end - action.start

                # Start new action right after latest action ends
                # For infinite actions starting at same time, add 1 to avoid
                # concurrent actions
                if has_overlapping_infinite and action.start == latest_end:
                    action.start = latest_end + 1
                else:
                    action.start = latest_end

                if duration is not None:
                    action.end = action.start + duration

        self.actions.append(action)
        self.actions.sort(key=lambda a: a.start)

    def current_action(self, t: int) -> Optional[Action]:
        if not self.actions:
            return None
        while (
            self.current_action_index < len(self.actions) - 1
            and self.actions[self.current_action_index + 1].start <= t
        ):
            self.current_action_index += 1
        action = self.actions[self.current_action_index]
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
            },
        )


@dataclass
class Building(Unit):
    def __init__(self, id: str, building_type: str):
        super().__init__(
            id=id,
            type=building_type,  # e.g. "tc", "barracks", "archery_range"
            allowed_actions={"idle", "produce", "research"},
        )

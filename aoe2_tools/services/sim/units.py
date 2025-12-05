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

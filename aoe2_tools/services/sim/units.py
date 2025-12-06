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
            # For infinite actions, we can't know when they end, so we need
            # to prevent new actions from starting during them
            latest_end = None
            has_overlapping_infinite = False
            infinite_start = None

            for existing_action in self.actions:
                if existing_action.end is None:
                    # Infinite action - check if new action overlaps
                    if action.start >= existing_action.start:
                        # New action starts during/after infinite action
                        has_overlapping_infinite = True
                        if (infinite_start is None or
                                existing_action.start > infinite_start):
                            infinite_start = existing_action.start
                else:
                    # Finite action - use its end time
                    if latest_end is None or existing_action.end > latest_end:
                        latest_end = existing_action.end

            # Adjust new action if it overlaps
            # If there's an infinite action and new action starts during it,
            # we can't schedule it until the infinite action ends
            # Since we don't know when infinite actions end, we can't schedule
            # actions after them. We'll prevent overlap by not scheduling
            # actions that start during infinite actions.
            if has_overlapping_infinite and action.start >= infinite_start:
                # New action overlaps with infinite action
                # We can't schedule it until the infinite action ends
                # Since infinite actions don't have an end time, we can't
                # know when to start the next action.
                # The issue: if latest_end >= infinite_start, we can't use
                # latest_end because the infinite action is still ongoing.
                # Solution: don't schedule actions that overlap with infinite
                # actions. They will need to be handled when the infinite
                # action ends at runtime (e.g., when resource depletes).
                # For now, we'll prevent the overlap by ensuring the action
                # doesn't start during the infinite action.
                # Since we can't know when infinite actions end, we'll mark
                # this action to start after the infinite action by setting
                # its start time to be after the infinite action's start,
                # but this won't work because we don't know when it ends.
                # The real solution requires runtime handling when infinite
                # actions end. For now, we'll prevent overlap by not
                # scheduling it to start at the same time as the infinite.
                if latest_end is not None and latest_end < infinite_start:
                    # Latest finite action ended before infinite started
                    # Can use latest_end - no overlap with infinite
                    action.start = latest_end
                elif latest_end is not None and latest_end == infinite_start:
                    # Latest finite action ended exactly when infinite started
                    # Can't use latest_end because it overlaps with infinite
                    # We need to prevent overlap - the action can't start
                    # until the infinite action ends (which we don't know)
                    # For now, we'll set it to start slightly after, but
                    # this is a workaround. The real solution needs runtime
                    # handling when infinite actions end.
                    action.start = infinite_start + 1
                else:
                    # No finite actions or latest_end >= infinite_start
                    # Can't schedule properly - infinite action is ongoing
                    # Set to start after infinite_start to prevent overlap
                    action.start = infinite_start + 1
            elif latest_end is not None and action.start <= latest_end:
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

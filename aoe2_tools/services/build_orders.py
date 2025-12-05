# aoe2_tools/services/build_orders.py

from pathlib import Path
import json
from aoe2_tools.services.sim.io import (
    run_simulation_from_payload,
    serialize_simulation_result,
)


class BuildOrderService:
    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / "data"
        self.build_orders_file = self.data_dir / "build_orders.json"

    def get_all_build_orders(self):
        try:
            with open(self.build_orders_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def get_build_order(self, bo_id):
        for bo in self.get_all_build_orders():
            if bo.get("id") == bo_id:
                return bo
        return None

    def save_build_order(self, bo):
        data = self.get_all_build_orders()
        data.append(bo)
        with open(self.build_orders_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def simulate_build_order(payload):
    state = run_simulation_from_payload(payload)
    return serialize_simulation_result(state)

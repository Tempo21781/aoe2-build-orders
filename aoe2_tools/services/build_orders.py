"""
Build order service logic
"""
import json
import os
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


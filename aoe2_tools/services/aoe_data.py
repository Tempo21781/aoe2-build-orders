"""
AOE2 data loading and helper functions
"""
import json
from pathlib import Path
from typing import Dict, List, Optional

class AOE2DataLoader:
    """Loader for AOE2 game data"""
    
    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / 'data'
        self._civs = None
        self._units = None
        self._techs = None
        self._maps = None
    
    def load_json(self, filename: str) -> Optional[Dict]:
        """Load a JSON file from the data directory"""
        file_path = self.data_dir / filename
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except json.JSONDecodeError:
            return None
    
    @property
    def civs(self) -> Dict:
        """Get civilizations data"""
        if self._civs is None:
            self._civs = self.load_json('civs.json') or {}
        return self._civs
    
    @property
    def units(self) -> Dict:
        """Get units data"""
        if self._units is None:
            self._units = self.load_json('units.json') or {}
        return self._units
    
    @property
    def techs(self) -> Dict:
        """Get technologies data"""
        if self._techs is None:
            self._techs = self.load_json('techs.json') or {}
        return self._techs
    
    @property
    def maps(self) -> Dict:
        """Get maps data"""
        if self._maps is None:
            self._maps = self.load_json('maps.json') or {}
        return self._maps
    
    def get_civ_by_id(self, civ_id: int) -> Optional[Dict]:
        """Get a civilization by ID"""
        civs = self.civs
        if isinstance(civs, list):
            return next((civ for civ in civs if civ.get('id') == civ_id), None)
        elif isinstance(civs, dict):
            return civs.get(str(civ_id)) or civs.get(civ_id)
        return None
    
    def get_unit_by_id(self, unit_id: int) -> Optional[Dict]:
        """Get a unit by ID"""
        units = self.units
        if isinstance(units, list):
            return next((unit for unit in units if unit.get('id') == unit_id), None)
        elif isinstance(units, dict):
            return units.get(str(unit_id)) or units.get(unit_id)
        return None


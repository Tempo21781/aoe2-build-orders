"""
Service for loading AOE2 data files
"""
import json
import os
from pathlib import Path

# Cache for loaded data
_data_cache = {}


def get_data_path(filename):
    """Get the full path to a data file"""
    base_path = Path(__file__).parent.parent / 'data'
    return base_path / filename


def load_json(filename):
    """Load a JSON file and cache it"""
    if filename not in _data_cache:
        filepath = get_data_path(filename)
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                _data_cache[filename] = json.load(f)
        else:
            _data_cache[filename] = None
    return _data_cache[filename]


def get_main_data():
    """Get the main data.json file"""
    return load_json('data.json')


def get_eco_bonuses():
    """Get economic bonuses data"""
    return load_json('ecoBonuses.json')


def get_order():
    """Get resource order data"""
    return load_json('order.json')


def get_units_show():
    """Get units to show data"""
    return load_json('unitsShow.json')


def get_unit_variety():
    """Get unit variety data"""
    return load_json('unitVariety.json')


def get_unit_grid():
    """Get unit grid data"""
    return load_json('unitGrid.json')


def get_trivia():
    """Get trivia data"""
    return load_json('trivia.json')


def get_civs():
    """Get civilizations data"""
    return load_json('civs.json')


def get_map_data(map_name):
    """Get map data by name"""
    maps_dir = Path(__file__).parent.parent.parent / 'maps'
    map_file = maps_dir / f'{map_name}.json'
    if map_file.exists():
        with open(map_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def get_available_maps():
    """Get list of available maps"""
    maps_dir = Path(__file__).parent.parent.parent / 'maps'
    if maps_dir.exists():
        return [f.stem for f in maps_dir.glob('*.json')]
    return []


def clear_cache():
    """Clear the data cache (useful for testing)"""
    global _data_cache
    _data_cache = {}


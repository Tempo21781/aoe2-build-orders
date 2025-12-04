"""
Routes for AOE2 tools (villagers-required, civ-ranking, unit-card, etc.)
"""
import json
from pathlib import Path
from flask import Blueprint, render_template, jsonify
from aoe2_tools.services.data_loader import (
    get_main_data,
    get_eco_bonuses,
    get_order,
    get_units_show,
    get_unit_variety,
    get_unit_grid
)

tools_bp = Blueprint('tools', __name__, url_prefix='/tools')

@tools_bp.route('/villagers-required')
@tools_bp.route('/villagers-required/')
def villagers_required():
    """Villagers required calculator"""
    data = get_main_data()
    eco_bonuses = get_eco_bonuses()
    order = get_order()
    units_show = get_units_show()
    unit_variety = get_unit_variety()
    
    # Process gather rates from data
    gather_rates = {}
    if data and 'units' in data and len(data['units']) > 0:
        gather_rates = data['units'][0].get('gathering', {})
    
    # Add calculated gather rates (similar to shared.js)
    if data and 'upgrades' in data:
        upgrades = data['upgrades']
        finder = lambda arr, name: next((e for e in arr if e.get('name') == name), None)
        
        # Farm upgrades
        gather_rates["farm heavy plow"] = {"res": "food", "gatherRate": 21.2 / 60}
        gather_rates["wheelbarrow"] = {"res": "food", "gatherRate": 23.03 / 60}
        gather_rates["wheelbarrow heavy plow"] = {"res": "food", "gatherRate": 23.16 / 60}
        gather_rates["hand cart"] = {"res": "food", "gatherRate": 24 / 60}
        gather_rates["pasture wheelbarrow"] = {"res": "food", "gatherRate": 23.96 / 60}
        gather_rates["pasture hand cart"] = {"res": "food", "gatherRate": 25.26 / 60}
        
        # Fishing
        gather_rates["fishing ship shore"] = {"res": "food", "gatherRate": 0.28}
        gather_rates["fishing ship deep"] = {"res": "food", "gatherRate": 0.49}
        gather_rates["fishing ship shore gillnets"] = {"res": "food", "gatherRate": round(0.28 + 0.28 * 0.20, 2)}
        gather_rates["fishing ship deep gillnets"] = {"res": "food", "gatherRate": round(0.49 + 0.49 * 0.20, 2)}
        gather_rates["fish trap"] = {"res": "food", "gatherRate": 0.35}
        gather_rates["fish trap gillnets"] = {"res": "food", "gatherRate": round(0.35 + 0.35 * 0.20, 2)}
        gather_rates["gurjara mill"] = {"res": "food", "gatherRate": 0.0583}
        
        # Wood upgrades
        lumberjack_rate = gather_rates.get('lumberjack', {}).get('gatherRate', 0)
        double_bit = finder(upgrades, "double-bit axe")
        if double_bit and lumberjack_rate:
            multiplier = float(double_bit.get('effects', {}).get('gatherRate', ['', '*1.2'])[1][1:])
            gather_rates["double-bit axe"] = {"res": "wood", "gatherRate": round(lumberjack_rate * multiplier, 2)}
            
            bow_saw = finder(upgrades, "bow saw")
            if bow_saw:
                bow_multiplier = float(bow_saw.get('effects', {}).get('gatherRate', ['', '*1.2'])[1][1:])
                gather_rates["bow saw"] = {"res": "wood", "gatherRate": round(lumberjack_rate * multiplier * bow_multiplier, 2)}
                
                two_man = finder(upgrades, "two-man saw")
                if two_man:
                    two_man_multiplier = float(two_man.get('effects', {}).get('gatherRate', ['', '*1.1'])[1][1:])
                    gather_rates["two-man saw"] = {"res": "wood", "gatherRate": round(lumberjack_rate * multiplier * bow_multiplier * two_man_multiplier, 2)}
        
        # Gold upgrades
        gold_miner_rate = gather_rates.get('gold miner', {}).get('gatherRate', 0)
        gold_mining = finder(upgrades, "gold mining")
        if gold_mining and gold_miner_rate:
            gold_multiplier = float(gold_mining.get('effects', {}).get('gatherRate', ['', '*1.15'])[1][1:])
            gather_rates["gold mining"] = {"res": "gold", "gatherRate": round(gold_miner_rate * gold_multiplier, 2)}
            
            gold_shaft = finder(upgrades, "gold shaft mining")
            if gold_shaft:
                shaft_multiplier = float(gold_shaft.get('effects', {}).get('gatherRate', ['', '*1.15'])[1][1:])
                gather_rates["gold shaft mining"] = {"res": "gold", "gatherRate": round(gold_miner_rate * gold_multiplier * shaft_multiplier, 2)}
        
        # Stone upgrades
        stone_miner_rate = gather_rates.get('stone miner', {}).get('gatherRate', 0)
        stone_mining = finder(upgrades, "stone mining")
        if stone_mining and stone_miner_rate:
            stone_multiplier = float(stone_mining.get('effects', {}).get('gatherRate', ['', '*1.15'])[1][1:])
            gather_rates["stone mining"] = {"res": "stone", "gatherRate": round(stone_miner_rate * stone_multiplier, 2)}
            
            stone_shaft = finder(upgrades, "stone shaft mining")
            if stone_shaft:
                shaft_multiplier = float(stone_shaft.get('effects', {}).get('gatherRate', ['', '*1.15'])[1][1:])
                gather_rates["stone shaft mining"] = {"res": "stone", "gatherRate": round(stone_miner_rate * stone_multiplier * shaft_multiplier, 2)}
        
        # Other resources
        gather_rates["relic"] = {"res": "gold", "gatherRate": 0.5}
        gather_rates["relic food"] = {"res": "food", "gatherRate": 0.5}
        gather_rates["feitoria food"] = {"res": "food", "gatherRate": 1.6}
        gather_rates["feitoria wood"] = {"res": "wood", "gatherRate": 0.7}
        gather_rates["feitoria gold"] = {"res": "gold", "gatherRate": 1}
        gather_rates["feitoria stone"] = {"res": "stone", "gatherRate": 0.3}
        gather_rates["trade cart"] = {"res": "gold", "gatherRate": 0.4}
        
        # Conversions
        if stone_miner_rate:
            gather_rates["gold from stone"] = {"res": "gold", "gatherRate": stone_miner_rate / 3}
        if gather_rates.get("stone mining"):
            gather_rates["gold from stone mining"] = {"res": "gold", "gatherRate": gather_rates["stone mining"]["gatherRate"] / 3}
        if gather_rates.get("stone shaft mining"):
            gather_rates["gold from stone shaft"] = {"res": "gold", "gatherRate": gather_rates["stone shaft mining"]["gatherRate"] / 3}
        
        forager_rate = gather_rates.get('forager', {}).get('gatherRate', 0)
        if forager_rate:
            gather_rates["wood from berries"] = {"res": "wood", "gatherRate": forager_rate / 3}
    
    return render_template('tools/villagers-required.html',
                         data=data,
                         ecoBonuses=eco_bonuses,
                         order=order,
                         unitsShow=units_show,
                         unitVariety=unit_variety,
                         gatherRates=gather_rates)

@tools_bp.route('/civ-ranking')
@tools_bp.route('/civ-ranking/')
def civ_ranking():
    """Civilization ranking/tech tree viewer"""
    data = get_main_data()
    return render_template('tools/civ-ranking.html', data=data)

@tools_bp.route('/unit-card')
@tools_bp.route('/unit-card/')
def unit_card():
    """Unit card viewer"""
    data = get_main_data()
    return render_template('tools/unit-card.html', data=data)

@tools_bp.route('/unit-comparison')
@tools_bp.route('/unit-comparison/')
def unit_comparison():
    """Unit comparison tool"""
    data = get_main_data()
    unit_grid = get_unit_grid()
    return render_template('tools/unit-comparison.html', data=data, unitGrid=unit_grid)

@tools_bp.route('/wood-calc')
@tools_bp.route('/wood-calc/')
def wood_calc():
    """Wood calculator"""
    return render_template('tools/wood-calc.html')

@tools_bp.route('/build-order-helper')
@tools_bp.route('/build-order-helper/')
def build_order_helper():
    """Build order helper"""
    data = get_main_data()
    return render_template('tools/build-order-helper.html', data=data)

# API endpoints for JSON data
@tools_bp.route('/api/data')
def api_data():
    """API endpoint for main data.json"""
    data = get_main_data()
    return jsonify(data)

@tools_bp.route('/api/eco-bonuses')
def api_eco_bonuses():
    """API endpoint for eco bonuses"""
    return jsonify(get_eco_bonuses())

@tools_bp.route('/api/order')
def api_order():
    """API endpoint for resource order"""
    return jsonify(get_order())

@tools_bp.route('/api/units-show')
def api_units_show():
    """API endpoint for units show"""
    return jsonify(get_units_show())

@tools_bp.route('/api/unit-variety')
def api_unit_variety():
    """API endpoint for unit variety"""
    return jsonify(get_unit_variety())

@tools_bp.route('/api/unit-grid')
def api_unit_grid():
    """API endpoint for unit grid"""
    return jsonify(get_unit_grid())

@tools_bp.route('/api/maps/<map_name>')
def api_map(map_name):
    """API endpoint for map data"""
    # Try loading from maps directory
    maps_dir = Path(__file__).parent.parent.parent / 'maps'
    map_file = maps_dir / f'{map_name}.json'
    if map_file.exists():
        with open(map_file, 'r', encoding='utf-8') as f:
            return jsonify(json.load(f))
    return jsonify({'error': 'Map not found'}), 404


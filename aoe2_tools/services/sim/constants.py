# aoe2_tools/services/sim/constants.py

GATHER_RATES = {
    "Sheep": 0.33,
    "Hunt": 0.41,
    "Berries": 0.28,
    "Wood": 0.39,
    "Gold": 0.38,
    "Stone": 0.35,
    "Farm": 0.31,
}

FOOD_DECAY_RATES = {
    "Sheep": 0.25,
    "Hunt": 0.25,
    "Boar": 0.40,
}

FOOD_AMOUNTS = {
    "Sheep": 100,
    "Deer": 140,
    "Boar": 340,
}

LURE_DURATION = {
    "Deer": 40,
    "Boar": 30,
}

BUILDINGS = {
    "House": {
        "work": 25,
        "cost": {"wood": 30},
    },
    "LumberCamp": {
        "work": 35,
        "cost": {"wood": 100},
    },
    "Mill": {
        "work": 35,
        "cost": {"wood": 100},
    },
    "Barracks": {
        "work": 50,
        "cost": {"wood": 175},
    },
    "ArcheryRange": {
        "work": 50,
        "cost": {"wood": 175},
    },
    "Stable": {
        "work": 50,
        "cost": {"wood": 175},
    },
    "Blacksmith": {
        "work": 40,
        "cost": {"wood": 150},
    },
    "MiningCamp": {
        "work": 35,
        "cost": {"wood": 100},
    },
    "Market": {
        "work": 60,
        "cost": {"wood": 175},
    },
    "Farm": {
        "work": 1,
        "cost": {"wood": 60},
    },
}

UNITS = {
    "Villager": {
        "time": 25,
        "cost": {"food": 50},
    },
    "Militia": {
        "time": 21,
        "cost": {"food": 60, "gold": 20},
    },
    "Spearman": {
        "time": 22,
        "cost": {"food": 35, "wood": 25},
    },
    "Archer": {
        "time": 35,
        "cost": {"wood": 25, "gold": 45},
    },
    "ScoutCavalry": {
        "time": 30,
        "cost": {"food": 80},
    },
}

TECHS = {
    "Loom": {
        "time": 25,
        "cost": {"gold": 50},
    },
    "Wheelbarrow": {
        "time": 75,
        "cost": {"food": 175, "wood": 50},
    },
    "DoubleBitAxe": {
        "time": 25,
        "cost": {"wood": 100},
    },
    "HorseCollar": {
        "time": 30,
        "cost": {"wood": 75},
    },
    "Feudal": {
        "time": 130,
        "cost": {"food": 500},
    },
    "Castle": {
        "time": 160,
        "cost": {"food": 800},
    },
}

DEFAULT_STARTING_RESOURCES = {
    "food": 200,
    "wood": 200,
    "gold": 100,
    "stone": 200,
}

MAX_SHEEP_FROM_MAP = 4
MAX_SHEEP_FROM_SCOUT = 4
MAX_DEER_FROM_LURE = 4
MAX_BOAR_FROM_LURE = 2

TICK_SECONDS = 1

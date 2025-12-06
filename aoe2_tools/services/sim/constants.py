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

RESOURCE_AMOUNTS = {
    "Sheep": {"food": 100, "wood": 0, "gold": 0, "stone": 0},
    "Deer": {"food": 140, "wood": 140, "gold": 0, "stone": 0},
    "Boar": {"food": 340, "wood": 0, "gold": 0, "stone": 0},
    "Farm": {"food": 175, "wood": 0, "gold": 0, "stone": 0},
    "Gold": {"food": 0, "wood": 0, "gold": 800, "stone": 0},
    "Stone": {"food": 0, "wood": 0, "gold": 0, "stone": 800},
    "Wood": {"food": 0, "wood": 100, "gold": 0, "stone": 0},
    "Berries": {"food": 125, "wood": 0, "gold": 0, "stone": 0},
}

LURE = {
    "Deer": {
        "work": 40,
        "worker": "Scout",
    },
    "Boar": {
        "work": 30,
        "worker": "Villager",
    },
}

BUILDINGS = {
    "House": {
        "work": 25,
        "cost": {"wood": 30},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "LumberCamp": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "Mill": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "Dock": {
        "work": 35,
        "cost": {"wood": 150},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "Barracks": {
        "work": 30,
        "cost": {"wood": 125},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "ArcheryRange": {
        "work": 50,
        "cost": {"wood": 175},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Villager",
    },
    "Stable": {
        "work": 50,
        "cost": {"wood": 175},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Villager",
    },
    "Blacksmith": {
        "work": 40,
        "cost": {"wood": 150},
        "prerequisite": {"buildings": None, "techs": ["Feudal"]},
        "worker": "Villager",
    },
    "MiningCamp": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
    },
    "Market": {
        "work": 60,
        "cost": {"wood": 175},
        "prerequisite": {"buildings": None, "techs": ["Feudal"]},
        "worker": "Villager",
    },
    "Farm": {
        "work": 1,
        "cost": {"wood": 60},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Mill"]},
            "techs": None
        },
        "worker": "Villager",
    },
}

UNITS = {
    "Villager": {
        "time": 25,
        "cost": {"food": 50},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "TownCenter",
    },
    "Militia": {
        "time": 21,
        "cost": {"food": 60, "gold": 20},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": None
        },
        "worker": "Barracks",
    },
    "Spearman": {
        "time": 22,
        "cost": {"food": 35, "wood": 25},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Barracks",
    },
    "Archer": {
        "time": 35,
        "cost": {"wood": 25, "gold": 45},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["ArcheryRange"]},
            "techs": ["Feudal"]
        },
        "worker": "ArcheryRange",
    },
    "Scout": {
        "time": 30,
        "cost": {"food": 80},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Stable"]},
            "techs": ["Feudal"]
        },
        "worker": "Stable",
    },
}

TECHS = {
    "Loom": {
        "time": 25,
        "cost": {"gold": 50},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "TownCenter",
    },
    "Wheelbarrow": {
        "time": 75,
        "cost": {"food": 175, "wood": 50},
        "prerequisite": {"buildings": None, "techs": ["Feudal"]},
        "worker": "TownCenter",
    },
    "DoubleBitAxe": {
        "time": 25,
        "cost": {"wood": 100},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["LumberCamp"]},
            "techs": ["Feudal"]
        },
        "worker": "LumberCamp",
    },
    "HorseCollar": {
        "time": 30,
        "cost": {"wood": 75},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Mill"]},
            "techs": ["Feudal"]
        },
        "worker": "Mill",
    },
    "Feudal": {
        "time": 130,
        "cost": {"food": 500},
        "prerequisite": {
            "buildings": {
                "count": 2,
                "from": [
                    "LumberCamp", "Mill", "Barracks", "MiningCamp", "Dock"
                ]
            },
            "techs": None
        },
        "worker": "TownCenter",
    },
    "Castle": {
        "time": 160,
        "cost": {"food": 800},
        "prerequisite": {
            "buildings": {
                "count": 2,
                "from": [
                    "ArcheryRange", "Stable", "Market", "Blacksmith"
                ]
            },
            "techs": ["Feudal"]
        },
        "worker": "TownCenter",
    },
}

TICK_SECONDS = 1

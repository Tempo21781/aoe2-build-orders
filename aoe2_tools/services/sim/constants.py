# aoe2_tools/services/sim/constants.py

GATHER_RATES = {
    "Sheep": 0.33,
    "Hunt": 0.41,
    "Berries": 0.28,
    "Wood": 0.39,
    "Gold": 0.38,
    "Stone": 0.35,
    "Farm": 0.356,
}

TECH_MULTIPLIERS = {
    "DoubleBitAxe": {"wood": 1.2},
    "HeavyPlough": {"farm": 1.01},
    "Wheelbarrow": {"farm": 1.13, "wood": 1.04, "gold": 1.04,
                    "stone": 1.04, "berries": 1.04},
    "StoneMining": {"stone": 1.15},
    "GoldMining": {"gold": 1.15},
}

WALKING_TIME = {
    "wood": {"start": 15, "transition": 1},
    "gold": {"start": 15, "transition": 1},
    "stone": {"start": 15, "transition": 1},
    "berries": {"start": 15, "transition": 1},
    "hunt": {"start": 3, "transition": 1},
    "sheep": {"start": 3, "transition": 1},
    "farm": {"start": 5, "transition": 5},
    "build": {"start": 1, "transition": 1}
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
    "Farm-HorseCollar": {"food": 250, "wood": 0, "gold": 0, "stone": 0},
    "Farm-HeavyPlough": {"food": 375, "wood": 0, "gold": 0, "stone": 0},
    "Gold": {"food": 0, "wood": 0, "gold": 800, "stone": 0},
    "Stone": {"food": 0, "wood": 0, "gold": 0, "stone": 800},
    "Wood": {"food": 0, "wood": 100, "gold": 0, "stone": 0},
    "Berries": {"food": 125, "wood": 0, "gold": 0, "stone": 0},
}

LURE = {
    "Deer": {
        "work": 40,
        "worker": "Scout",
        "icon": "/static/img/hunter.webp",
    },
    "Boar": {
        "work": 30,
        "worker": "Villager",
        "icon": "/static/img/boar.webp",
    },
}

BUILDINGS = {
    "House": {
        "work": 25,
        "population": 5,
        "cost": {"wood": 30},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": "/static/img/house.webp",
    },
    "LumberCamp": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": '/static/img/lumber camp.webp',
    },
    "Mill": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": '/static/img/mill.webp',
    },
    "Dock": {
        "work": 35,
        "cost": {"wood": 150},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": '/static/img/dock.webp',
    },
    "Barracks": {
        "work": 30,
        "cost": {"wood": 125},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": '/static/img/barracks.webp',
    },
    "ArcheryRange": {
        "work": 50,
        "cost": {"wood": 175},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Villager",
        "icon": '/static/img/archery range.webp',
    },
    "Stable": {
        "work": 50,
        "cost": {"wood": 175},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Villager",
        "icon": '/static/img/stable.webp',
    },
    "Blacksmith": {
        "work": 40,
        "cost": {"wood": 150},
        "prerequisite": {"buildings": None, "techs": ["Feudal"]},
        "worker": "Villager",
        "icon": '/static/img/blacksmith.webp',
    },
    "MiningCamp": {
        "work": 35,
        "cost": {"wood": 100},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "Villager",
        "icon": '/static/img/mining camp.webp',
    },
    "Market": {
        "work": 60,
        "cost": {"wood": 175},
        "prerequisite": {"buildings": None, "techs": ["Feudal"]},
        "worker": "Villager",
        "icon": '/static/img/market.webp',
    },
    "Farm": {
        "work": 15,
        "cost": {"wood": 60},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Mill"]},
            "techs": None
        },
        "worker": "Villager",
        "icon": '/static/img/farm.webp',
    },
    "TownCenter": {
        "work": 1,
        "population": 5,
        "cost": {"wood": 275, "stone": 100},
        "prerequisite": {
            "buildings": None,
            "techs": ["Castle"]
        },
        "worker": "Villager",
        "icon": '/static/img/town center.webp',
    },
}

UNITS = {
    "Villager": {
        "time": 25,
        "cost": {"food": 50, "population": 1},
        "prerequisite": {
            "buildings": None,
            "techs": None
        },
        "worker": "TownCenter",
        "icon": '/static/img/villager.webp',
    },
    "Militia": {
        "time": 21,
        "cost": {"food": 60, "gold": 20, "population": 1},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": None
        },
        "worker": "Barracks",
        "icon": '/static/img/militia.webp',
    },
    "Spearman": {
        "time": 22,
        "cost": {"food": 35, "wood": 25, "population": 1},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Barracks"]},
            "techs": ["Feudal"]
        },
        "worker": "Barracks",
        "icon": '/static/img/spearman.webp',
    },
    "Archer": {
        "time": 35,
        "cost": {"wood": 25, "gold": 45, "population": 1},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["ArcheryRange"]},
            "techs": ["Feudal"]
        },
        "worker": "ArcheryRange",
        "icon": '/static/img/archer.webp',
    },
    "Scout": {
        "time": 30,
        "cost": {"food": 80, "population": 1},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Stable"]},
            "techs": ["Feudal"]
        },
        "worker": "Stable",
        "icon": '/static/img/scout cavalry.webp',
    },
}

TECHS = {
    "Loom": {
        "time": 25,
        "cost": {"gold": 50},
        "prerequisite": {"buildings": None, "techs": None},
        "worker": "TownCenter",
        "icon": '/static/img/loom.webp',
    },
    "Wheelbarrow": {
        "time": 75,
        "cost": {"food": 175, "wood": 50},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["TownCenter"]},
            "techs": ["Feudal"]
        },
        "worker": "TownCenter",
        "icon": '/static/img/wheelbarrow.webp',
    },
    "DoubleBitAxe": {
        "time": 25,
        "cost": {"wood": 100},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["LumberCamp"]},
            "techs": ["Feudal"]
        },
        "worker": "LumberCamp",
        "icon": '/static/img/double-bit axe.webp',
    },
    "HorseCollar": {
        "time": 30,
        "cost": {"wood": 75},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Mill"]},
            "techs": ["Feudal"]
        },
        "worker": "Mill",
        "icon": '/static/img/horse collar.webp',
    },
    "HeavyPlough": {
        "time": 30,
        "cost": {"food": 125, "wood": 125},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["Mill"]},
            "techs": ["Castle", "HorseCollar"]
        },
        "worker": "Mill",
        "icon": '/static/img/heavy plough.webp',
    },
    "StoneMining": {
        "time": 30,
        "cost": {"food": 100, "wood": 75},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["MiningCamp"]},
            "techs": ["Feudal"]
        },
        "worker": "MiningCamp",
        "icon": '/static/img/stone mining.webp',
    },
    "GoldMining": {
        "time": 30,
        "cost": {"food": 100, "wood": 75},
        "prerequisite": {
            "buildings": {"count": 1, "from": ["MiningCamp"]},
            "techs": ["Feudal"]
        },
        "worker": "MiningCamp",
        "icon": '/static/img/gold mining.webp',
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
        "icon": '/static/img/feudal age.webp',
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
        "icon": '/static/img/castle age.webp',
    },
}

TICK_SECONDS = 1

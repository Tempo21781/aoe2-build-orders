# AOE2 Build Order Simulator – API Specification

The build-order simulator exposes a single endpoint that runs the economic simulation based on user-submitted actions.

---

## Endpoint

**POST /build-orders/simulate**

Runs the simulation with a list of actions, optional starting state overrides, and optional max time.

---

## Request Body

```json
{
  "steps": [...],
  "starting_state": {...},
  "max_time": 600
}
```
All fields are optional.

---

## 1. starting_state (optional)

Override initial game state:

```json
{
  "food": 200,
  "wood": 200,
  "gold": 100,
  "stone": 200,
  "villagers": 3,
  "scout": true,
  "TC": true
}
```

Supported keys:

| Key        | Type    | Meaning |
|------------|----------|---------|
| food       | number   | Starting food |
| wood       | number   | Starting wood |
| gold       | number   | Starting gold |
| stone      | number   | Starting stone |
| villagers  | number   | Starting villager count |
| scout      | boolean  | (Reserved for future) |
| TC         | boolean  | (Reserved for future) |

Any omitted value uses defaults.

---

## 2. steps (optional)

Each step describes a single user action.

### Step format:

```json
{
  "actor_type": "Villager",
  "action_type": "gather",
  "params": { "resource": "Wood" },
  "at": {
    "kind": "immediate",
    "value": 0
  }
}
```

Fields:

| Field       | Type | Description |
|-------------|------|-------------|
| actor_type  | "Villager", "TC", "Building" | Entity performing the action |
| action_type | "gather", "build", "research", "train", "queue_villager" | Action |
| params      | object | Action parameters |
| at          | object | When to apply (currently only "immediate" is supported) |

---

## 2a. Action Types

### Gather

Assign villagers to a resource:

```json
{
  "actor_type": "Villager",
  "action_type": "gather",
  "params": { "resource": "Wood", "id": 3 }
}
```

If "id" omitted → assigns the next idle villager.

---

### Build

Villager builds a structure:

```json
{
  "actor_type": "Villager",
  "action_type": "build",
  "params": { "building_type": "House", "id": 2 }
}
```

If "id" omitted → next idle villager builds.

---

### Research / Age-Up
```json
{
  "actor_type": "TC",
  "action_type": "research",
  "params": { "tech": "Loom" }
}
```
Age-up:
```json
{
  "actor_type": "TC",
  "action_type": "research",
  "params": { "tech": "Feudal" }
}
```
---

### Train Units

Performed at production buildings:

```json
{
  "actor_type": "Building",
  "action_type": "train",
  "params": { "unit": "Militia" }
}
```
---

### Queue Villager (TC)
```json
{
  "actor_type": "TC",
  "action_type": "queue_villager"
}
```
---

## Response Format
```json
{
  "time": [...],
  "resources": {
    "food": [...],
    "wood": [...],
    "gold": [...],
    "stone": [...]
  },
  "age": "Dark",
  "villagers": {...},
  "world_tasks": {...},
  "tc_queue_count": 1
}
```
---

## Response Fields

### time  
Array of timestamps.

### resources  
Time series of resource values.

### age  
One of: "Dark", "Feudal", "Castle".

### villagers  
Dictionary of villager timelines:

```json
"1": [
  { "kind": "gather", "start_time": 0, "end_time": 25, "world_task_id": "gather:wood" }
]
```
Each entry has:

- kind  
- start_time  
- end_time  
- world_task_id  
- data (optional)

---

### world_tasks
```json
"gather:wood": {
  "kind": "gather",
  "target": { "resource": "Wood" },
  "required_work": null,
  "work_done": 312.0,
  "assigned_villagers": [1, 2],
  "completed": false
}
```

### tc_queue_count  
Number of villagers still in TC production queue.

---

## Frontend Guidelines

Assign next idle villager:

```json
{
  "actor_type": "Villager",
  "action_type": "gather",
  "params": { "resource": "Sheep" }
}
```

Assign specific villager:

```json
{
  "actor_type": "Villager",
  "action_type": "gather",
  "params": { "resource": "Berries", "id": 4 }
}
```
Build:

```json
{
  "actor_type": "Villager",
  "action_type": "build",
  "params": { "building_type": "House" }
}
```
---

## Summary

The simulator supports:

- Shared gather tasks (per resource type)  
- Per-building build tasks  
- Research & age-ups  
- Unit training  
- TC queue  
- Starting state overrides  
- Idle-first villager assignment with optional ID override  
- Full villager timelines  
- Full world task summaries  

---

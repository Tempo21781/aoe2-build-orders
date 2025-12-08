# AOE2 Build Orders (Python Playground)

This is a private playground project for re-implementing the functionality of  
**https://github.com/PeterWhiteJavascript/aoe2-de-tools**  
using **Python + Flask**, with the goal of eventually extending it to support:

- Browsing AoE2 civs, units, techs, and maps  
- Displaying and managing build orders  
- **Generating new build orders programmatically** (future functionality)

## Build Order Simulator

The project includes a demo build order simulator that models AoE2 economic gameplay. The simulator:

- **Initializes game state** from map data (JSON files like `arabia.json`) that define resource nodes (wood, gold, stone, sheep, deer, boar, etc.)
- **Creates unit objects** for villagers, scouts, buildings, and other entities with their own action timelines
- **Simulates by iterating over seconds** (ticks), where each tick:
  - Assigns units to resource nodes for gathering
  - Applies resource gathering and decay rates
  - Processes special actions (building, production, research, luring)
  - Advances unit timelines and checks for action completion
  - Records resource levels over time
- **Uses a step-based action system** where units have prioritized action lists with triggers (e.g., "on_creation" or after specific actions complete)
- **Tracks resource depletion** and automatically transitions villagers to next available nodes
- **Supports priority switching** where units can interrupt lower-priority actions when higher-priority ones become available

The simulator outputs a complete timeline showing resource curves, unit actions, and build completion timings, which can be visualized in the frontend as Gantt charts and resource graphs.

This repository is **not intended for public distribution** unless explicitly permitted by the original author.

---

## Project Structure

```text
aoe2_tools/
  data/            # JSON data: civs, units, techs, build orders, etc.
  routes/          # Flask blueprints (main pages, build order pages)
  services/        # Core logic: data loaders, build order generator
  templates/       # Jinja templates
static/            # CSS, JS, images
app.py             # Flask entry point
pyproject.toml     # Poetry configuration
```
---

## Setup (Poetry)

```bash
# Install dependencies
poetry install --no-root

# Run the Flask app
poetry run python app.py
```

Then visit:

```http
http://localhost:5000
```
---

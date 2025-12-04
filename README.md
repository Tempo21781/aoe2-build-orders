# AOE2 Build Orders (Python Playground)

This is a private playground project for re-implementing the functionality of  
**https://github.com/PeterWhiteJavascript/aoe2-de-tools**  
using **Python + Flask**, with the goal of eventually extending it to support:

- Browsing AoE2 civs, units, techs, and maps  
- Displaying and managing build orders  
- **Generating new build orders programmatically** (future functionality)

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
poetry install

# Run the Flask app
poetry run python app.py
```

Then visit:

```http
http://localhost:5000
```
---

## Current Goals

- Migrate the JS/Node Eleventy-based project into a clean Python/Flask architecture  
- Recreate original tool functionality using Python services and Jinja templates  
- Add a **build order generator** capable of producing customised or civ-specific build orders  
- Keep this project modular so future features can be added easily  

---

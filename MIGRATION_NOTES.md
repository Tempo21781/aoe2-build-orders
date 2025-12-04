# Migration Notes: AOE2 DE Tools to Flask

This document outlines the migration from the Express.js/Node.js version to Flask/Python.

## Completed Migration Steps

### 1. Data Files
- ✅ Copied all JSON data files from `src/data/` to `aoe2_tools/data/`
- ✅ Copied `data.json` (main data file)
- ✅ Copied `unitGrid.json`
- ✅ Copied maps from `src/maps/` to `maps/`

### 2. Static Assets
- ✅ Copied CSS files to `static/css/`
- ✅ Copied JavaScript files to `static/js/` and root `static/`
- ✅ Copied favicon.ico
- ⚠️ **Images not yet copied** - The `src/img/` directory contains 1000+ image files. You'll need to copy these manually:
  ```bash
  cp -r "/path/to/aoe2-de-tools/src/img/"* "/path/to/aoe2-build-orders/static/img/"
  ```

### 3. Flask Routes
- ✅ Created `aoe2_tools/routes/tools.py` with routes for:
  - `/tools/villagers-required` - Villagers required calculator
  - `/tools/civ-ranking` - Civilization ranking/tech tree
  - `/tools/unit-card` - Unit card viewer
  - `/tools/unit-comparison` - Unit comparison tool
  - `/tools/build-order-helper` - Build order helper
  - `/tools/wood-calc` - Wood calculator

### 4. API Endpoints
- ✅ Created API endpoints for data serving:
  - `/tools/api/data` - Main data.json
  - `/tools/api/eco-bonuses` - Economic bonuses
  - `/tools/api/order` - Resource order
  - `/tools/api/units-show` - Units to show
  - `/tools/api/unit-variety` - Unit variety
  - `/tools/api/unit-grid` - Unit grid
  - `/tools/api/maps/<map_name>` - Map data

### 5. Templates
- ✅ Created templates in `templates/tools/`:
  - `villagers-required.html` - Converted from Nunjucks to Jinja2
  - `civ-ranking.html` - Copied and needs path updates
  - `unit-card.html` - Copied and needs path updates
  - `unit-comparison.html` - Copied and needs path updates
  - `wood-calc.html` - Copied and needs path updates
  - `build-order-helper.html` - Copied and needs path updates

### 6. JavaScript Updates
- ✅ Updated JavaScript files to use API endpoints instead of direct JSON file access:
  - `civ-ranking.js` - Updated to use `/tools/api/data`
  - `unit-card.js` - Updated to use `/tools/api/data`
  - `unit-comparison.js` - Updated to use `/tools/api/data`
  - `build-order-helper.js` - Updated to use `/tools/api/data` and `/tools/api/maps/arabia`

## Remaining Tasks

### 1. Template Path Updates
The following templates need their static file paths updated to use Flask's `url_for()`:
- `templates/tools/civ-ranking.html`
- `templates/tools/unit-card.html`
- `templates/tools/unit-comparison.html`
- `templates/tools/wood-calc.html`
- `templates/tools/build-order-helper.html`

Replace patterns like:
- `/css/style.css` → `{{ url_for('static', filename='css/style.css') }}`
- `/img/logo.webp` → `{{ url_for('static', filename='img/logo.webp') }}`
- `/js/shared.js` → `{{ url_for('static', filename='js/shared.js') }}`

### 2. JavaScript Module Imports
The ES6 module imports in `villagers-required.js` and other files use absolute paths like `/js/events/...`. These need to be updated to use relative paths or a build system, or converted to use Flask's static file URLs.

### 3. Copy Images
Copy the images directory:
```bash
cp -r "/Users/rhodriwilson/Library/Mobile Documents/com~apple~CloudDocs/Code/aoe2-de-tools/src/img/"* \
      "/Users/rhodriwilson/Library/Mobile Documents/com~apple~CloudDocs/Code/aoe2-build-orders/static/img/"
```

### 4. Testing
- Test each tool to ensure it loads correctly
- Verify API endpoints return correct data
- Check that all images and CSS load properly
- Test JavaScript functionality

## Key Differences from Original

1. **URL Structure**: Routes are now under `/tools/` prefix instead of root level
2. **Data Access**: JavaScript now uses API endpoints instead of direct JSON file access
3. **Template Engine**: Changed from Nunjucks (Eleventy) to Jinja2 (Flask)
4. **Static Files**: All static files must use Flask's `url_for()` helper

## Running the Application

```bash
# Install dependencies (if using Poetry)
poetry install

# Run the Flask app
python app.py
# or
flask run
```

The application will be available at `http://localhost:5000`

## Notes

- The original app used Eleventy for static site generation, but we're using Flask's dynamic templates
- Some JavaScript may need adjustments for the new API structure
- Image paths in templates need to be updated to use Flask's static file system


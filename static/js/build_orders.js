// Build Orders page functionality
document.addEventListener('DOMContentLoaded', function() {
    const mapSelect = document.getElementById('map-select');
    const civSelect = document.getElementById('civ-select');
    const startingInfo = document.getElementById('starting-info');
    const resourcesDisplay = document.getElementById('resources-display');
    const unitsDisplay = document.getElementById('units-display');
    const bonusDescriptionsContainer = document.getElementById('bonus-descriptions-container');
    const bonusDescriptions = document.getElementById('bonus-descriptions');

    let currentMapData = null;
    let currentCiv = null;

    // Handle map selection
    mapSelect.addEventListener('change', function() {
        const mapName = this.value;
        if (mapName) {
            fetch(`/build-orders/api/map/${mapName}`)
                .then(response => response.json())
                .then(data => {
                    currentMapData = data;
                    updateDisplay();
                })
                .catch(error => {
                    console.error('Error loading map data:', error);
                    currentMapData = null;
                    updateDisplay();
                });
        } else {
            currentMapData = null;
            updateDisplay();
        }
    });

    // Handle civilization selection
    civSelect.addEventListener('change', function() {
        const civName = this.value;
        if (civName && window.civsData) {
            currentCiv = window.civsData.find(civ => civ.name === civName);
        } else {
            currentCiv = null;
        }
        updateDisplay();
    });

    // Update the display based on current selections
    function updateDisplay() {
        if (!currentMapData) {
            startingInfo.style.display = 'none';
            return;
        }

        startingInfo.style.display = 'block';

        // Display starting resources
        if (currentMapData.startingRes) {
            resourcesDisplay.innerHTML = '';
            const resources = ['food', 'wood', 'gold', 'stone'];
            resources.forEach(resource => {
                if (currentMapData.startingRes[resource] !== undefined) {
                    const resourceDiv = document.createElement('div');
                    resourceDiv.style.cssText = 'padding: 10px; background-color: white; border-radius: 5px; min-width: 100px; text-align: center;';
                    resourceDiv.innerHTML = `
                        <div style="font-weight: bold; text-transform: capitalize; margin-bottom: 5px;">${resource}</div>
                        <div style="font-size: 24px; color: #333;">${currentMapData.startingRes[resource]}</div>
                    `;
                    resourcesDisplay.appendChild(resourceDiv);
                }
            });
        } else {
            resourcesDisplay.innerHTML = '<p>No starting resources data available.</p>';
        }

        // Display starting units
        if (currentMapData.startingUnits && currentMapData.startingUnits.length > 0) {
            unitsDisplay.innerHTML = '';
            currentMapData.startingUnits.forEach(unit => {
                const unitDiv = document.createElement('div');
                unitDiv.style.cssText = 'padding: 10px; background-color: white; border-radius: 5px; min-width: 150px; text-align: center;';
                unitDiv.innerHTML = `
                    <div style="font-weight: bold; text-transform: capitalize; margin-bottom: 5px;">${unit.name}</div>
                    <div style="font-size: 18px; color: #333;">Count: ${unit.count}</div>
                `;
                unitsDisplay.appendChild(unitDiv);
            });
        } else {
            unitsDisplay.innerHTML = '<p>No starting units data available.</p>';
        }

        // Display bonus descriptions
        if (currentCiv && currentCiv.bonusDesc && currentCiv.bonusDesc.length > 0) {
            bonusDescriptionsContainer.style.display = 'block';
            bonusDescriptions.innerHTML = '';
            currentCiv.bonusDesc.forEach((bonus, index) => {
                const bonusDiv = document.createElement('div');
                bonusDiv.style.cssText = 'margin-bottom: 15px; padding-bottom: 15px; border-bottom: 1px solid #e0e0e0;';
                if (index === currentCiv.bonusDesc.length - 1) {
                    bonusDiv.style.borderBottom = 'none';
                    bonusDiv.style.marginBottom = '0';
                    bonusDiv.style.paddingBottom = '0';
                }
                bonusDiv.innerHTML = `
                    <p style="margin: 0; line-height: 1.6; color: #333;">${bonus}</p>
                `;
                bonusDescriptions.appendChild(bonusDiv);
            });
        } else {
            bonusDescriptionsContainer.style.display = 'none';
        }
    }

    // Handle action icon clicks
    document.querySelectorAll('.action-icon').forEach(icon => {
        icon.addEventListener('click', function() {
            // Toggle brightness (similar to villagers-required tool)
            const isSelected = this.style.filter === 'brightness(100%)';
            this.style.filter = isSelected ? 'brightness(50%)' : 'brightness(100%)';
            
            const actionType = this.dataset.actionType;
            const action = this.dataset.action;
            
            console.log('Action clicked:', actionType, action);
            // TODO: Add logic to handle action selection for build order creation
        });
    });
});


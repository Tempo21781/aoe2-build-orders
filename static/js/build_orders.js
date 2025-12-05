// Build Orders page functionality
document.addEventListener('DOMContentLoaded', function() {
    const mapSelect = document.getElementById('map-select');
    const civSelect = document.getElementById('civ-select');
    const bonusDescriptionsContainer = document.getElementById('bonus-descriptions-container');
    const bonusDescriptions = document.getElementById('bonus-descriptions');

    let currentMapData = null;
    let currentCiv = null;
    const simulationResponseContainer = document.getElementById('simulation-response-container');
    const simulationResponseJson = document.getElementById('simulation-response-json');
    
    // Chart instance for resource tracking
    let resourceChart = null;
    
    // Track selected actions as steps
    let selectedSteps = [];
    
    // Store latest simulation response for assign modal
    let latestSimulationResponse = null;
    
    // Assign villager modal elements
    const assignModal = document.getElementById('assign-villager-modal');
    const assignVillagerIdSelect = document.getElementById('assign-villager-id');
    const assignWorldTaskSelect = document.getElementById('assign-world-task');
    const assignCancelBtn = document.getElementById('assign-villager-cancel');
    const assignSubmitBtn = document.getElementById('assign-villager-submit');
    
    // Resource name mapping
    const resourceMap = {
        'farm': 'Farm',
        'hunt': 'Deer',
        'sheep': 'Sheep',
        'berries': 'Berries',
        'wood': 'Wood',
        'stone': 'Stone',
        'gold': 'Gold',
        'lure': 'Boar'
    };
    
    // Building name mapping
    const buildingMap = {
        'house': 'House',
        'mill': 'Mill',
        'lumber-camp': 'Lumber Camp',
        'mining-camp': 'Mining Camp',
        'barracks': 'Barracks'
    };

    // Handle map selection
    mapSelect.addEventListener('change', function() {
        const mapName = this.value;
        if (mapName) {
            fetch(`/build-orders/api/map/${mapName}`)
                .then(response => response.json())
                .then(data => {
                    currentMapData = data;
                    updateDisplay();
                    
                    // Always call simulate endpoint when map is selected (even with no steps)
                    callSimulateEndpoint(data);
                })
                .catch(error => {
                    console.error('Error loading map data:', error);
                    currentMapData = null;
                    updateDisplay();
                    simulationResponseContainer.style.display = 'none';
                });
        } else {
            currentMapData = null;
            updateDisplay();
            simulationResponseContainer.style.display = 'none';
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
            const actionType = this.dataset.actionType;
            const action = this.dataset.action;
            
            // Build step object based on action type
            let step = null;
            
            if (actionType === 'villager-resource') {
                // Villager gather action
                const resourceName = resourceMap[action] || action.charAt(0).toUpperCase() + action.slice(1);
                step = {
                    actor_type: 'Villager',
                    action_type: 'gather',
                    params: { resource: resourceName },
                    at: { kind: 'immediate', value: 0 }
                };
            } else if (actionType === 'villager-build') {
                // Villager build action
                const buildingName = buildingMap[action] || action.charAt(0).toUpperCase() + action.slice(1);
                step = {
                    actor_type: 'Villager',
                    action_type: 'build',
                    params: { building_type: buildingName },
                    at: { kind: 'immediate', value: 0 }
                };
            } else if (actionType === 'tc') {
                if (action === 'villager') {
                    // Queue villager
                    step = {
                        actor_type: 'TC',
                        action_type: 'queue_villager',
                        params: {},
                        at: { kind: 'immediate', value: 0 }
                    };
                } else if (action === 'loom') {
                    // Research Loom
                    step = {
                        actor_type: 'TC',
                        action_type: 'research',
                        params: { tech: 'Loom' },
                        at: { kind: 'immediate', value: 0 }
                    };
                } else if (action === 'feudal') {
                    // Research Feudal Age
                    step = {
                        actor_type: 'TC',
                        action_type: 'research',
                        params: { tech: 'Feudal' },
                        at: { kind: 'immediate', value: 0 }
                    };
                }
            } else if (actionType === 'scout') {
                // Scout actions - not fully supported in API yet, but we'll add them
                console.log('Scout action:', action, '- not yet implemented in API');
                return;
            } else if (actionType === 'villager' && action === 'assign') {
                // Open assign villager modal
                openAssignVillagerModal();
                return;
            }
            
            if (step) {
                // Always add the step (no toggle/remove logic)
                selectedSteps.push(step);
                
                console.log('Step added. Total steps:', selectedSteps.length);
                console.log('All steps:', selectedSteps);
                
                // If map is selected, update simulation
                if (currentMapData) {
                    callSimulateEndpoint(currentMapData);
                }
            }
        });
    });

    // Call simulate endpoint with map data
    function callSimulateEndpoint(mapData) {
        // Build starting_state from map data
        const startingState = {};
        
        if (mapData.startingRes) {
            startingState.food = mapData.startingRes.food;
            startingState.wood = mapData.startingRes.wood;
            startingState.gold = mapData.startingRes.gold;
            startingState.stone = mapData.startingRes.stone;
        }
        
        // Count villagers, scout, and TC from startingUnits
        if (mapData.startingUnits) {
            let villagerCount = 0;
            let scoutCount = 0;
            let tcCount = 0;
            
            mapData.startingUnits.forEach(unit => {
                if (unit.name === 'villager') {
                    villagerCount += unit.count || 0;
                } else if (unit.name === 'scout') {
                    scoutCount += unit.count || 0;
                } else if (unit.name === 'town center') {
                    tcCount += unit.count || 0;
                }
            });
            
            startingState.villagers = villagerCount;
            startingState.scout = scoutCount > 0;
            startingState.TC = tcCount > 0;
        }
        
        // Build request body with selected steps
        const requestBody = {
            starting_state: startingState,
            steps: selectedSteps, // Use selected steps
            max_time: 900 // 15 minutes default
        };
        
        // Make POST request to simulate endpoint
        fetch('/build-orders/simulate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestBody)
        })
        .then(response => response.json())
        .then(data => {
            // Store latest response for assign modal
            latestSimulationResponse = data;
            
            // Display the response
            simulationResponseJson.textContent = JSON.stringify(data, null, 2);
            simulationResponseContainer.style.display = 'block';
            
            // Update resource chart
            updateResourceChart(data);
            
            // Update Gantt chart
            updateGanttChart(data);
            
            // Update assign modal dropdowns if modal is open
            if (assignModal.style.display !== 'none') {
                populateAssignModalDropdowns(data);
            }
        })
        .catch(error => {
            console.error('Error calling simulate endpoint:', error);
            simulationResponseJson.textContent = 'Error: ' + error.message;
            simulationResponseContainer.style.display = 'block';
        });
    }
    
    // Update resource chart with simulation data
    function updateResourceChart(data) {
        if (!data.resources || !data.time) {
            return;
        }
        
        const ctx = document.getElementById('resource-chart');
        if (!ctx) {
            return;
        }
        
        // Destroy existing chart if it exists
        if (resourceChart) {
            resourceChart.destroy();
        }
        
        // Prepare data
        const timeData = data.time;
        const foodData = data.resources.food || [];
        const woodData = data.resources.wood || [];
        const goldData = data.resources.gold || [];
        const stoneData = data.resources.stone || [];
        
        // Create new chart
        resourceChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: timeData,
                datasets: [
                    {
                        label: 'Food',
                        data: foodData,
                        borderColor: 'rgb(255, 99, 132)',
                        backgroundColor: 'rgba(255, 99, 132, 0.2)',
                        tension: 0.1
                    },
                    {
                        label: 'Wood',
                        data: woodData,
                        borderColor: 'rgb(54, 162, 235)',
                        backgroundColor: 'rgba(54, 162, 235, 0.2)',
                        tension: 0.1
                    },
                    {
                        label: 'Gold',
                        data: goldData,
                        borderColor: 'rgb(255, 206, 86)',
                        backgroundColor: 'rgba(255, 206, 86, 0.2)',
                        tension: 0.1
                    },
                    {
                        label: 'Stone',
                        data: stoneData,
                        borderColor: 'rgb(75, 192, 192)',
                        backgroundColor: 'rgba(75, 192, 192, 0.2)',
                        tension: 0.1
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: 'Time (seconds)'
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Resources'
                        },
                        beginAtZero: false
                    }
                },
                plugins: {
                    legend: {
                        display: true,
                        position: 'top'
                    }
                }
            }
        });
    }
    
    // Update Gantt chart with simulation data
    function updateGanttChart(data) {
        if (!data.world_tasks || !data.villagers) {
            return;
        }
        
        const ganttContainer = document.getElementById('gantt-chart');
        if (!ganttContainer) {
            return;
        }
        
        // Clear existing content
        ganttContainer.innerHTML = '';
        
        // Find max time for scaling
        const maxTime = data.time && data.time.length > 0 
            ? data.time[data.time.length - 1] 
            : 900;
        
        // Build Gantt chart data from world tasks and villager timelines
        const ganttTasks = [];
        
        // Color mapping for task types
        const taskTypeColors = {
            'build': '#36a2eb',
            'gather': '#4bc0c0',
            'research': '#ffce56',
            'train': '#9966ff'
        };
        
        // Process each world task
        Object.entries(data.world_tasks).forEach(([taskId, task]) => {
            // Find start and end times from villager assignments
            let startTime = null;
            let endTime = null;
            
            // Look through all villagers to find when they worked on this task
            Object.entries(data.villagers).forEach(([villagerId, tasks]) => {
                tasks.forEach(vTask => {
                    if (vTask.world_task_id === taskId) {
                        if (startTime === null || vTask.start_time < startTime) {
                            startTime = vTask.start_time;
                        }
                        if (vTask.end_time !== null) {
                            if (endTime === null || vTask.end_time > endTime) {
                                endTime = vTask.end_time;
                            }
                        }
                    }
                });
            });
            
            // If task is not completed, use current simulation time as end
            if (endTime === null && data.time && data.time.length > 0) {
                endTime = data.time[data.time.length - 1];
            }
            
            // Only add tasks that have a start time
            if (startTime !== null && endTime !== null) {
                const duration = endTime - startTime;
                
                // Create label
                let label = `${task.kind}: `;
                if (task.target) {
                    if (task.target.resource) {
                        label += task.target.resource;
                    } else if (task.target.building_type) {
                        label += task.target.building_type;
                    } else if (task.target.tech) {
                        label += task.target.tech;
                    } else if (task.target.unit) {
                        label += task.target.unit;
                    } else {
                        label += taskId;
                    }
                } else {
                    label += taskId;
                }
                
                // Add villager count to label
                if (task.assigned_villagers && task.assigned_villagers.length > 0) {
                    label += ` (${task.assigned_villagers.length} vils)`;
                }
                
                ganttTasks.push({
                    label: label,
                    startTime: startTime,
                    endTime: endTime,
                    duration: duration,
                    color: taskTypeColors[task.kind] || '#c9cbcb',
                    taskId: taskId,
                    completed: task.completed
                });
            }
        });
        
        // Sort tasks by start time
        ganttTasks.sort((a, b) => a.startTime - b.startTime);
        
        if (ganttTasks.length === 0) {
            ganttContainer.innerHTML = '<p style="text-align: center; color: #666;">No tasks to display</p>';
            return;
        }
        
        // Calculate dimensions
        const rowHeight = 40;
        const labelWidth = 200;
        const chartWidth = 800;
        const totalHeight = ganttTasks.length * rowHeight;
        const timeScale = chartWidth / maxTime;
        
        // Set container dimensions
        ganttContainer.style.width = (labelWidth + chartWidth + 50) + 'px';
        ganttContainer.style.height = (totalHeight + 60) + 'px';
        ganttContainer.style.position = 'relative';
        
        // Create time axis
        const timeAxis = document.createElement('div');
        timeAxis.style.position = 'absolute';
        timeAxis.style.top = '0';
        timeAxis.style.left = labelWidth + 'px';
        timeAxis.style.width = chartWidth + 'px';
        timeAxis.style.height = '30px';
        timeAxis.style.borderBottom = '2px solid #333';
        timeAxis.style.display = 'flex';
        timeAxis.style.alignItems = 'flex-end';
        timeAxis.style.paddingBottom = '5px';
        
        // Add time markers
        for (let i = 0; i <= 10; i++) {
            const time = (maxTime / 10) * i;
            const marker = document.createElement('div');
            marker.style.position = 'absolute';
            marker.style.left = (time * timeScale) + 'px';
            marker.style.width = '1px';
            marker.style.height = '10px';
            marker.style.backgroundColor = '#666';
            timeAxis.appendChild(marker);
            
            const label = document.createElement('div');
            label.style.position = 'absolute';
            label.style.left = (time * timeScale) + 'px';
            label.style.transform = 'translateX(-50%)';
            label.style.fontSize = '10px';
            label.style.color = '#666';
            label.textContent = Math.round(time);
            timeAxis.appendChild(label);
        }
        ganttContainer.appendChild(timeAxis);
        
        // Create task rows
        ganttTasks.forEach((task, index) => {
            const row = document.createElement('div');
            row.style.position = 'absolute';
            row.style.top = (30 + index * rowHeight) + 'px';
            row.style.left = '0';
            row.style.width = '100%';
            row.style.height = (rowHeight - 2) + 'px';
            row.style.display = 'flex';
            row.style.alignItems = 'center';
            row.style.borderBottom = '1px solid #ddd';
            
            // Task label
            const labelDiv = document.createElement('div');
            labelDiv.style.width = labelWidth + 'px';
            labelDiv.style.paddingRight = '10px';
            labelDiv.style.textAlign = 'right';
            labelDiv.style.fontSize = '12px';
            labelDiv.style.fontWeight = '500';
            labelDiv.textContent = task.label;
            row.appendChild(labelDiv);
            
            // Chart area
            const chartArea = document.createElement('div');
            chartArea.style.position = 'relative';
            chartArea.style.width = chartWidth + 'px';
            chartArea.style.height = '100%';
            chartArea.style.backgroundColor = '#f9f9f9';
            
            // Task bar
            const bar = document.createElement('div');
            bar.style.position = 'absolute';
            bar.style.left = (task.startTime * timeScale) + 'px';
            bar.style.width = (task.duration * timeScale) + 'px';
            bar.style.height = '24px';
            bar.style.top = '50%';
            bar.style.transform = 'translateY(-50%)';
            bar.style.backgroundColor = task.color;
            bar.style.border = '1px solid ' + task.color.replace('0.8', '1');
            bar.style.borderRadius = '3px';
            bar.style.display = 'flex';
            bar.style.alignItems = 'center';
            bar.style.justifyContent = 'center';
            bar.style.fontSize = '10px';
            bar.style.color = '#fff';
            bar.style.fontWeight = 'bold';
            bar.style.cursor = 'pointer';
            bar.title = `${task.label}\nStart: ${task.startTime}s, End: ${task.endTime}s, Duration: ${task.duration}s`;
            
            // Add duration text if bar is wide enough
            if (task.duration * timeScale > 40) {
                bar.textContent = Math.round(task.duration) + 's';
            }
            
            chartArea.appendChild(bar);
            row.appendChild(chartArea);
            
            ganttContainer.appendChild(row);
        });
    }
    
    // Open assign villager modal
    function openAssignVillagerModal() {
        if (!latestSimulationResponse) {
            alert('Please run a simulation first to see available villagers and tasks.');
            return;
        }
        
        populateAssignModalDropdowns(latestSimulationResponse);
        assignModal.style.display = 'flex';
    }
    
    // Populate assign modal dropdowns from simulation response
    function populateAssignModalDropdowns(data) {
        // Clear existing options
        assignVillagerIdSelect.innerHTML = '<option value="">Select a villager...</option>';
        assignWorldTaskSelect.innerHTML = '<option value="">Select a task...</option>';
        
        // Populate villager dropdown
        if (data.villagers) {
            Object.keys(data.villagers).sort((a, b) => parseInt(a) - parseInt(b)).forEach(villagerId => {
                const option = document.createElement('option');
                option.value = villagerId;
                option.textContent = `Villager ${villagerId}`;
                assignVillagerIdSelect.appendChild(option);
            });
        }
        
        // Populate world tasks dropdown
        if (data.world_tasks) {
            Object.entries(data.world_tasks).forEach(([taskId, task]) => {
                // Show all tasks (both completed and incomplete)
                const option = document.createElement('option');
                option.value = taskId;
                // Create a readable label
                let label = `${task.kind}: `;
                if (task.target) {
                    if (task.target.resource) {
                        label += task.target.resource;
                    } else if (task.target.building_type) {
                        label += task.target.building_type;
                    } else if (task.target.tech) {
                        label += task.target.tech;
                    } else if (task.target.unit) {
                        label += task.target.unit;
                    } else {
                        label += taskId;
                    }
                } else {
                    label += taskId;
                }
                // Add indicator for completed tasks
                if (task.completed) {
                    label += ' (completed)';
                }
                option.textContent = label;
                option.dataset.taskData = JSON.stringify(task);
                assignWorldTaskSelect.appendChild(option);
            });
        }
    }
    
    // Handle assign modal cancel
    if (assignCancelBtn) {
        assignCancelBtn.addEventListener('click', function() {
            assignModal.style.display = 'none';
        });
    }
    
    // Handle assign modal submit
    if (assignSubmitBtn) {
        assignSubmitBtn.addEventListener('click', function() {
            const villagerId = assignVillagerIdSelect.value;
            const taskId = assignWorldTaskSelect.value;
            
            if (!villagerId || !taskId) {
                alert('Please select both a villager and a task.');
                return;
            }
            
            // Get task data
            const selectedOption = assignWorldTaskSelect.options[assignWorldTaskSelect.selectedIndex];
            const taskData = JSON.parse(selectedOption.dataset.taskData);
            
            // Create step based on task kind
            let step = null;
            
            if (taskData.kind === 'gather') {
                step = {
                    actor_type: 'Villager',
                    action_type: 'gather',
                    params: {
                        resource: taskData.target.resource,
                        id: parseInt(villagerId),
                        world_task_id: taskId  // Pass the existing task ID
                    },
                    at: { kind: 'immediate', value: 0 }
                };
            } else if (taskData.kind === 'build') {
                step = {
                    actor_type: 'Villager',
                    action_type: 'build',
                    params: {
                        building_type: taskData.target.building_type,
                        id: parseInt(villagerId),
                        world_task_id: taskId  // Pass the existing task ID
                    },
                    at: { kind: 'immediate', value: 0 }
                };
            } else {
                alert('This task type cannot be assigned to a villager.');
                return;
            }
            
            // Add step and close modal
            selectedSteps.push(step);
            assignModal.style.display = 'none';
            
            console.log('Assign step added:', step);
            
            // Update simulation if map is selected
            if (currentMapData) {
                callSimulateEndpoint(currentMapData);
            }
        });
    }
    
    // Close modal when clicking outside
    if (assignModal) {
        assignModal.addEventListener('click', function(e) {
            if (e.target === assignModal) {
                assignModal.style.display = 'none';
            }
        });
    }
});


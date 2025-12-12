import { clickUnitBonusesHandler } from './js/events/click-unit-bonuses-handlers.js'
import { unitClickEventHandlers } from './js/events/click-unit-event-handlers.js'
import { resClickEventHandlers } from './js/events/click-resource-event-handlers.js'
import { unitCivChangeSelectionHandlers } from './js/events/change-unit-civilization-selection-handlers.js'
import { changeOfCivilizationSelection } from './js/events/change-civilization-selection-handlers.js'
import { clickInputCivilizationBonusEventHandlers } from './js/events/click-input-civilization-bonus-handlers.js'

import {
  unitPlusClickEventHandlers,
  unitMinusClickEventHandlers,
} from './js/events/click-plus-minus-handlers.js'

// Wait for DOM to be ready before initializing
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    main().catch(console.error)
  })
} else {
  // DOM is already ready
  main().catch(console.error)
}

async function main() {
  console.log('Initializing villagers-required event handlers...')
  
  // Verify all handlers are loaded
  if (typeof clickInputCivilizationBonusEventHandlers === 'undefined') {
    console.error('clickInputCivilizationBonusEventHandlers not loaded')
    return
  }
  if (typeof resClickEventHandlers === 'undefined') {
    console.error('resClickEventHandlers not loaded')
    return
  }
  if (typeof unitClickEventHandlers === 'undefined') {
    console.error('unitClickEventHandlers not loaded')
    return
  }
  
  console.log('All event handlers loaded successfully')
  
  document.addEventListener(
    'click',
    function (event) {
      clickInputCivilizationBonusEventHandlers(event)
      resClickEventHandlers(event)
      unitClickEventHandlers(event)
      unitPlusClickEventHandlers(event)
      unitMinusClickEventHandlers(event)
      clickUnitBonusesHandler(event)
    },
    false
  )

  document.addEventListener(
    'change',
    function (event) {
      changeOfCivilizationSelection(event)
      unitCivChangeSelectionHandlers(event)
    },
    false
  )
  
  // Add unit search functionality
  const unitSearchInput = document.getElementById('unit-search')
  if (unitSearchInput) {
    unitSearchInput.addEventListener('input', function(event) {
      const searchText = event.target.value.toLowerCase().trim()
      const unitElements = document.querySelectorAll('#choose-units .unit-show-img')
      
      unitElements.forEach(unitElement => {
        const tooltip = unitElement.getAttribute('title') || ''
        const matches = tooltip.toLowerCase().includes(searchText)
        
        if (matches || searchText === '') {
          unitElement.style.display = ''
        } else {
          unitElement.style.display = 'none'
        }
      })
    })
    
    console.log('Unit search functionality initialized')
  }
  
  console.log('Event listeners attached')
}

$(function () {
  $.getJSON('/tools/api/data', function (data) {
    $.getJSON('/tools/api/maps/arabia', function (mapData) {
      let gatherRates = setUpGatherRates(data)
      console.log(gatherRates)
    })
  })
})

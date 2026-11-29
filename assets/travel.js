/* Phase 03 travel services. Waze's supported embed retains the provider's map and attribution. */
(function () {
  'use strict';

  var places = [
    {id: 'all', name: 'Norfolk & Suffolk', lat: 52.45, lon: 1.1, zoom: 9},
    {id: 'norwich', name: 'Norwich', lat: 52.6309, lon: 1.2974, zoom: 12},
    {id: 'great-yarmouth', name: 'Great Yarmouth', lat: 52.6083, lon: 1.7305, zoom: 12},
    {id: 'kings-lynn', name: "King's Lynn", lat: 52.7517, lon: 0.3952, zoom: 12},
    {id: 'lowestoft', name: 'Lowestoft', lat: 52.4752, lon: 1.7517, zoom: 12},
    {id: 'ipswich', name: 'Ipswich', lat: 52.0567, lon: 1.1482, zoom: 12},
    {id: 'bury', name: 'Bury St Edmunds', lat: 52.2463, lon: 0.7111, zoom: 12}
  ];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function externalLink(label, href) {
    var url;
    try { url = new URL(href); } catch (error) { return null; }
    if (url.protocol !== 'https:' || url.username || url.password) return null;
    var link = el('a', null, label);
    link.href = url.href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    return link;
  }

  function addLink(parent, label, href) {
    var link = externalLink(label, href);
    if (link) parent.appendChild(link);
    return link;
  }

  function placeSelect(id, allLabel) {
    var select = el('select', 'travel-select');
    select.id = id;
    places.forEach(function (place) {
      var option = el('option', null, place.id === 'all' ? allLabel : place.name);
      option.value = place.id;
      select.appendChild(option);
    });
    return select;
  }

  function coverageText(coverage) {
    if (!Array.isArray(coverage)) return typeof coverage === 'string' ? coverage : '';
    return coverage.map(function (id) {
      var place = places.find(function (entry) { return entry.id === id; });
      return place ? place.name : id;
    }).join(' · ');
  }

  function section(parent, id, title) {
    var block = el('section', 'travel-section');
    block.setAttribute('aria-labelledby', id);
    var heading = el('h3', null, title);
    heading.id = id;
    block.appendChild(heading);
    parent.appendChild(block);
    return block;
  }

  function renderMap(view) {
    var block = section(view, 'travel-roads-heading', 'Live road traffic');
    block.appendChild(el('p', 'service-note',
      'Traffic conditions and reported incidents are provided by Waze. Choose a town, zoom in, or move around the map. Reports may not cover every road or incident.'));
    var toolbar = el('div', 'service-toolbar');
    var label = el('label', null, 'Map area');
    label.htmlFor = 'travel-map-area';
    var select = placeSelect('travel-map-area', 'Norfolk & Suffolk overview');
    toolbar.append(label, select);
    block.appendChild(toolbar);
    var frame = el('iframe', 'live-frame travel-map');
    frame.loading = 'lazy';
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    frame.width = '100%';
    frame.height = '520';
    var links = el('div', 'live-links');
    var openMap = addLink(links, 'Open this map in a new tab', 'https://embed.waze.com/iframe?zoom=9&lat=52.45&lon=1.1');
    function setPlace() {
      var place = places.find(function (entry) { return entry.id === select.value; }) || places[0];
      var params = new URLSearchParams({zoom: String(place.zoom), lat: String(place.lat), lon: String(place.lon)});
      var url = 'https://embed.waze.com/iframe?' + params.toString();
      frame.src = url;
      frame.title = 'Live traffic for ' + place.name + ', provided by Waze';
      openMap.href = url;
      openMap.setAttribute('aria-label', 'Open the Waze traffic map for ' + place.name + ' in a new tab');
    }
    select.addEventListener('change', setPlace);
    setPlace();
    block.append(frame, links);
    block.appendChild(el('p', 'service-note',
      'Map by Waze. If the map is blocked by your browser or privacy settings, use the link above.'));
    var roadLinks = el('div', 'live-links');
    addLink(roadLinks, 'National Highways incidents', 'https://nationalhighways.co.uk/roads-and-travel/live-travel-updates/current-incidents-disruptions-and-delays/');
    addLink(roadLinks, 'Planned road closures', 'https://nationalhighways.co.uk/roads-and-travel/live-travel-updates/road-closure-report/');
    addLink(roadLinks, 'Norfolk roads and transport', 'https://www.norfolk.gov.uk/roads-and-transport');
    addLink(roadLinks, 'Suffolk roads and transport', 'https://www.suffolk.gov.uk/roads-and-transport');
    block.appendChild(roadLinks);
  }

  function renderRail(view) {
    var block = section(view, 'travel-rail-heading', 'Rail disruption');
    var heading = block.firstElementChild;
    var head = el('div', 'travel-section-head');
    block.replaceChild(head, heading);
    head.appendChild(heading);
    var refresh = el('button', 'service-button', 'Refresh rail updates');
    refresh.type = 'button';
    head.appendChild(refresh);
    block.appendChild(el('p', 'service-note',
      'Latest notices from Greater Anglia’s official JourneyCheck feed. Great Northern and East Midlands Railway updates are linked below. Check your station departure board for individual trains.'));
    var feed = el('div', 'travel-rail-feed');
    feed.setAttribute('aria-live', 'polite');
    block.appendChild(feed);
    var links = el('div', 'live-links');
    addLink(links, 'National Rail status and disruptions', 'https://www.nationalrail.co.uk/status-and-disruptions/');
    block.appendChild(links);
    function refreshFeed(force) {
      refresh.disabled = true;
      var operation;
      try {
        if (!window.EABServices || typeof window.EABServices.renderFeed !== 'function') {
          throw new Error('Service feed unavailable');
        }
        operation = window.EABServices.renderFeed(feed, 'rail', force);
      } catch (error) {
        operation = Promise.reject(error);
      }
      Promise.resolve(operation).catch(function () {
        if (!view.isConnected) return;
        feed.replaceChildren(el('p', 'service-status',
          'Rail updates are temporarily unavailable. Check National Rail or the operator links below.'));
      }).finally(function () { refresh.disabled = false; });
    }
    refresh.addEventListener('click', function () { refreshFeed(true); });
    refreshFeed(false);
    var timer = setInterval(function () {
      if (!view.isConnected) { clearInterval(timer); return; }
      if (!document.hidden) refreshFeed(true);
    }, 5 * 60 * 1000);
  }

  function renderStations(parent, data) {
    var block = section(parent, 'travel-stations-heading', 'Station departure boards');
    block.appendChild(el('p', 'service-note', 'Live departures, platforms and cancellations on National Rail.'));
    var grid = el('div', 'travel-grid station-grid');
    data.stations.forEach(function (station) {
      var card = el('article', 'travel-card station-card');
      card.appendChild(el('h4', null, station.name));
      if (station.crs) card.appendChild(el('span', 'station-code', station.crs));
      if (Array.isArray(station.operators)) {
        var names = station.operators.map(function (id) {
          var operator = data.rail_operators.find(function (entry) { return entry.id === id; });
          return operator ? operator.name : '';
        }).filter(Boolean);
        if (names.length) card.appendChild(el('p', 'travel-coverage', names.join(' · ')));
      }
      addLink(card, 'View departures', station.departures_url);
      grid.appendChild(card);
    });
    block.appendChild(grid);
  }

  function renderRailOperators(parent, operators) {
    var block = section(parent, 'travel-operators-heading', 'Rail operators');
    var grid = el('div', 'travel-grid');
    operators.forEach(function (operator) {
      var card = el('article', 'travel-card');
      card.appendChild(el('h4', null, operator.name));
      var coverage = coverageText(operator.coverage);
      if (coverage) card.appendChild(el('p', 'travel-coverage', coverage));
      if (operator.coverage_note) card.appendChild(el('p', null, operator.coverage_note));
      addLink(card, 'Service updates and alterations', operator.updates_url);
      if (operator.timetables_url) addLink(card, 'Timetables', operator.timetables_url);
      grid.appendChild(card);
    });
    block.appendChild(grid);
  }

  function renderBuses(parent, operators) {
    var block = section(parent, 'travel-buses-heading', 'Local buses');
    block.appendChild(el('p', 'service-note',
      'Find timetables, service updates and journey information directly from the operator. These are operator links; bus arrival times are not collected on this page.'));
    var toolbar = el('div', 'service-toolbar travel-bus-filter');
    var label = el('label', null, 'Show operators serving');
    label.htmlFor = 'travel-bus-area';
    var select = placeSelect('travel-bus-area', 'All six towns');
    toolbar.append(label, select);
    block.appendChild(toolbar);
    var count = el('p', 'service-status');
    count.setAttribute('role', 'status');
    var grid = el('div', 'travel-grid');
    block.append(count, grid);
    function showOperators() {
      grid.replaceChildren();
      var selected = operators.filter(function (operator) {
        return select.value === 'all' || (Array.isArray(operator.coverage) && operator.coverage.indexOf(select.value) !== -1);
      });
      count.textContent = selected.length + (selected.length === 1 ? ' operator listed.' : ' operators listed.');
      selected.forEach(function (operator) {
        var card = el('article', 'travel-card bus-operator-card');
        card.appendChild(el('h4', null, operator.name));
        var coverage = coverageText(operator.coverage);
        if (coverage) card.appendChild(el('p', 'travel-coverage', coverage));
        if (operator.coverage_note) card.appendChild(el('p', null, operator.coverage_note));
        (operator.links || []).forEach(function (link) { addLink(card, link.label, link.url); });
        grid.appendChild(card);
      });
      if (!selected.length) grid.appendChild(el('p', 'service-note',
        'No operator is listed for this town. Check the county journey planners below for other services.'));
    }
    select.addEventListener('change', showOperators);
    showOperators();
  }

  function renderDirectory(parent, data) {
    renderStations(parent, data);
    renderRailOperators(parent, data.rail_operators);
    renderBuses(parent, data.bus_operators);
    var block = section(parent, 'travel-journeys-heading', 'Plan your journey');
    var links = el('div', 'live-links');
    data.journey_planners.forEach(function (link) { addLink(links, link.label, link.url); });
    block.appendChild(links);
  }

  function loadDirectory(view) {
    var directory = el('div', 'travel-directory');
    var status = el('p', 'service-status travel-directory-status', 'Loading station and bus information…');
    status.setAttribute('role', 'status');
    view.append(status, directory);
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, 12000);
    return fetch('data/transport-links.json', {cache: 'no-cache', signal: controller.signal})
      .then(function (response) {
        if (!response.ok) throw new Error('Transport directory unavailable');
        return response.json();
      })
      .then(function (data) {
        if (!['stations', 'rail_operators', 'bus_operators', 'journey_planners'].every(function (key) {
          return Array.isArray(data[key]) && data[key].length;
        })) throw new Error('Incomplete transport directory');
        if (!view.isConnected) return;
        renderDirectory(directory, data);
        status.textContent = '';
        var checked = new Date(data.checked_at);
        if (data.checked_at && Number.isFinite(checked.getTime())) {
          status.textContent = 'Operator links checked ' + checked.toLocaleDateString('en-GB', {
            day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Europe/London'
          }) + '. Live travel details are maintained by the operators.';
        }
      })
      .catch(function () {
        if (!view.isConnected) return;
        status.textContent = 'The local transport directory is temporarily unavailable. Use the official services below.';
        directory.replaceChildren();
        var links = el('div', 'live-links');
        addLink(links, 'National Rail', 'https://www.nationalrail.co.uk/status-and-disruptions/');
        addLink(links, 'First Bus Norfolk & Suffolk', 'https://www.firstbus.co.uk/norfolk-suffolk');
        addLink(links, 'Norfolk travel information', 'https://www.norfolk.gov.uk/roads-and-transport');
        addLink(links, 'Suffolk travel information', 'https://www.suffolk.gov.uk/roads-and-transport');
        directory.appendChild(links);
      })
      .finally(function () { clearTimeout(timer); });
  }

  function render(panel) {
    panel.replaceChildren();
    var view = el('section', 'travel-view services-view');
    panel.appendChild(view);
    view.appendChild(el('div', 'service-kicker', 'Local services / Travel'));
    view.appendChild(el('h2', null, 'Traffic & Travel'));
    view.appendChild(el('p', 'category-intro',
      'Road conditions, rail disruption and local transport across Norfolk and Suffolk.'));
    renderMap(view);
    renderRail(view);
    return loadDirectory(view);
  }

  window.EABTravel = {render: render};
})();

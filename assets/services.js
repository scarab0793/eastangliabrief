(function (root) {
  'use strict';

  var places = [
    ['Norwich', 52.6309, 1.2974, 'norwich'], ['Great Yarmouth', 52.6083, 1.7305, 'great-yarmouth'],
    ["King's Lynn", 52.7517, 0.3952, 'kings-lynn'], ['Lowestoft', 52.4752, 1.7517, 'lowestoft'],
    ['Ipswich', 52.0567, 1.1482, 'ipswich'], ['Bury St Edmunds', 52.2463, 0.7111, 'bury'],
    ["Cromer",52.931,1.302,"cromer"],
    ["Sheringham",52.943,1.21,"sheringham"],
    ["Thetford",52.414,0.75,"thetford"],
    ["Dereham",52.681,0.94,"dereham"],
    ["Fakenham",52.829,0.85,"fakenham"],
    ["Swaffham",52.647,0.688,"swaffham"],
    ["Diss",52.376,1.107,"diss"],
    ["Hunstanton",52.94,0.49,"hunstanton"],
    ["Wymondham",52.571,1.116,"wymondham"],
    ["North Walsham",52.822,1.387,"north-walsham"],
    ["Downham Market",52.603,0.377,"downham-market"],
    ["Felixstowe",51.963,1.351,"felixstowe"],
    ["Beccles",52.459,1.563,"beccles"],
    ["Bungay",52.455,1.44,"bungay"],
    ["Southwold",52.327,1.68,"southwold"],
    ["Newmarket",52.244,0.406,"newmarket"],
    ["Haverhill",52.083,0.438,"haverhill"],
    ["Sudbury",52.04,0.731,"sudbury"],
    ["Stowmarket",52.188,0.997,"stowmarket"],
    ["Woodbridge",52.094,1.32,"woodbridge"],
    ["Aldeburgh",52.153,1.602,"aldeburgh"],
    ["Leiston",52.207,1.577,"leiston"]
  ];
  var forecastCache = null, forecastPending = null, servicesCache = null, servicesPending = null;
  var FORECAST_TTL = 10 * 60 * 1000, MAX_FORECAST_AGE = 2 * 60 * 60 * 1000;
  var FEED_TTL = 45 * 60 * 1000;
  var feedInfo = {
    warnings: {name: 'Met Office', url: 'https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings', empty: 'No warnings listed for East of England in the latest Met Office feed.'},
    rail: {name: 'Greater Anglia / JourneyCheck', url: 'https://www.journeycheck.com/greateranglia/', empty: 'No notices listed in the latest Greater Anglia feed. Check your train before travelling.'}
  };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }
  function safeUrl(value) {
    try { var url = new URL(value); return url.protocol === 'https:' && !url.username && !url.password ? url.href : null; }
    catch (_) { return null; }
  }
  function link(label, url) {
    var a = el('a', null, label), safe = safeUrl(url);
    if (safe) { a.href = safe; a.target = '_blank'; a.rel = 'noopener noreferrer'; }
    return a;
  }
  function number(value, suffix) { return typeof value === 'number' && Number.isFinite(value) ? Math.round(value) + suffix : '—'; }
  function formatTime(value, options) {
    var date = new Date(typeof value === 'number' ? value * 1000 : value);
    if (!value || !Number.isFinite(date.getTime())) return 'Unavailable';
    return new Intl.DateTimeFormat('en-GB', Object.assign({timeZone: 'Europe/London', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZoneName: 'short'}, options || {})).format(date);
  }
  function formatForecastDay(timestamp, offset) {
    if (!Number.isFinite(timestamp) || !Number.isFinite(offset)) return 'Unavailable';
    // Open-Meteo encodes daily calendar boundaries with the request's fixed offset.
    // Recover that calendar date; hourly timestamps still use real London DST rules.
    return new Intl.DateTimeFormat('en-GB', {timeZone: 'UTC', weekday: 'short'}).format(new Date((timestamp + offset) * 1000));
  }
  function weatherCode(code, night) {
    if (code === 0) return [night ? '☾' : '☀', 'Clear'];
    if (code === 1 || code === 2) return ['⛅', 'Partly cloudy'];
    if (code === 3) return ['☁', 'Overcast'];
    if (code === 45 || code === 48) return ['🌫', 'Fog'];
    if ([51, 53, 55].includes(code)) return ['🌦', 'Drizzle'];
    if ([56, 57, 66, 67].includes(code)) return ['🌧', 'Freezing rain or drizzle'];
    if ([61, 63, 65, 80, 81, 82].includes(code)) return ['🌧', 'Rain'];
    if ([71, 73, 75, 77, 85, 86].includes(code)) return ['❄', 'Snow'];
    if ([95, 96, 99].includes(code)) return ['⛈', 'Thunderstorms'];
    return ['—', 'Unavailable'];
  }
  function forecastUrl() {
    return 'https://api.open-meteo.com/v1/forecast?' + new URLSearchParams({
      latitude: places.map(function (p) { return p[1]; }).join(','),
      longitude: places.map(function (p) { return p[2]; }).join(','),
      current: 'temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,wind_gusts_10m,is_day',
      hourly: 'temperature_2m,apparent_temperature,weather_code,precipitation_probability,wind_speed_10m,wind_gusts_10m,is_day',
      daily: 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max',
      timezone: 'Europe/London', timeformat: 'unixtime', forecast_hours: '48', forecast_days: '5', wind_speed_unit: 'mph'
    }).toString();
  }
  function validateForecast(rows, now) {
    now = now === undefined ? Date.now() : now;
    if (!Array.isArray(rows) || rows.length !== places.length) throw Error('Incomplete weather locations');
    rows.forEach(function (r, i) {
      if (!r || !Number.isFinite(r.latitude) || !Number.isFinite(r.longitude) || Math.abs(r.latitude-places[i][1])>0.2 || Math.abs(r.longitude-places[i][2])>0.2) throw Error('Forecast location mismatch');
      if (!r || r.timezone !== 'Europe/London' || !r.current || !Number.isFinite(r.current.time)) throw Error('Invalid current forecast');
      if (![0, 3600].includes(r.utc_offset_seconds) || r.current.time * 1000 < now - MAX_FORECAST_AGE || r.current.time * 1000 > now + 1800000) throw Error('Weather provider timestamp is out of date');
      [['hourly', 48, ['temperature_2m', 'apparent_temperature', 'weather_code', 'precipitation_probability', 'wind_speed_10m', 'wind_gusts_10m', 'is_day']],
        ['daily', 5, ['weather_code', 'temperature_2m_max', 'temperature_2m_min', 'precipitation_probability_max']]].forEach(function (spec) {
        var values = r[spec[0]], count = spec[1];
        if (!values || !Array.isArray(values.time) || values.time.length !== count || values.time.some(function (t, i) { return !Number.isFinite(t) || (i > 0 && t <= values.time[i - 1]); })) throw Error('Invalid forecast times');
        if (spec[0] === 'hourly') {
          var currentHour = Math.floor(now / 3600000) * 3600;
          if (values.time[0] < currentHour - 7200 || values.time[0] > currentHour + 3600 || values.time.some(function (t, i) { return i > 0 && t - values.time[i - 1] !== 3600; })) throw Error('Hourly forecast range is out of date');
        }
        spec[2].forEach(function (key) {
          if (!Array.isArray(values[key]) || values[key].length !== count || values[key].some(function (v) { return v !== null && !Number.isFinite(v); })) throw Error('Invalid forecast values');
        });
      });
    });
    return rows;
  }
  async function fetchJson(url, timeout) {
    var controller = new AbortController(), timer = setTimeout(function () { controller.abort(); }, timeout || 15000);
    try {
      var response = await fetch(url, {signal: controller.signal, cache: 'no-cache'});
      if (!response.ok) throw Error('Service unavailable');
      return await response.json();
    } finally { clearTimeout(timer); }
  }
  function readForecastCache() {
    if (forecastCache) return;
    try {
      var cached = JSON.parse(sessionStorage.getItem('eab-weather-v5') || 'null');
      if (cached && Number.isFinite(cached.at) && cached.at <= Date.now() && Date.now() - cached.at < MAX_FORECAST_AGE) {
        validateForecast(cached.rows); forecastCache = cached;
      }
    } catch (_) { /* Storage may be disabled. The live service still works. */ }
  }
  function fetchForecast(force) {
    readForecastCache();
    if (forecastPending) return forecastPending;
    if (!force && forecastCache && Date.now() - forecastCache.at < FORECAST_TTL) return Promise.resolve(Object.assign({}, forecastCache, {cached: false}));
    forecastPending = fetchJson(forecastUrl()).then(function (rows) {
      forecastCache = {at: Date.now(), rows: validateForecast(rows)};
      try { sessionStorage.setItem('eab-weather-v5', JSON.stringify(forecastCache)); } catch (_) {}
      return Object.assign({}, forecastCache, {cached: false});
    }).catch(function (error) {
      if (forecastCache && Date.now() - forecastCache.at < MAX_FORECAST_AGE) return Object.assign({}, forecastCache, {cached: true});
      throw error;
    }).finally(function () { forecastPending = null; });
    return forecastPending;
  }
  function loadServices(force) {
    if (servicesPending) return servicesPending;
    if (!force && servicesCache && Date.now() - servicesCache.at < 60000) return Promise.resolve(servicesCache.data);
    servicesPending = fetchJson('data/services.json').then(function (data) {
      if (!data || data.schema_version !== 1 || !data.sources) throw Error('Invalid service snapshot');
      servicesCache = {at: Date.now(), data: data}; return data;
    }).finally(function () { servicesPending = null; });
    return servicesPending;
  }
  function feedState(source, now) {
    if (!source || !Array.isArray(source.items) || !['ok', 'unavailable'].includes(source.status)) return 'unavailable';
    var checked = Date.parse(source.last_success_at || '');
    if (!Number.isFinite(checked) || checked > now + 300000) return 'unavailable';
    if (source.status !== 'ok') return 'unavailable';
    return now - checked > FEED_TTL ? 'stale' : 'ok';
  }
  function renderFeed(container, kind, force) {
    var info = feedInfo[kind];
    container.textContent = '';
    var status = el('p', 'service-status', 'Checking the latest published update…'); status.setAttribute('role', 'status');
    container.appendChild(status);
    var body = el('div', 'service-feed-items'); container.appendChild(body);
    var credit = el('p', 'service-credit', 'Source: '); credit.appendChild(link(info.name, info.url)); container.appendChild(credit);
    return loadServices(force).then(function (data) {
      if (!container.isConnected) return;
      var source = data.sources[kind], state = feedState(source, Date.now());
      container.dataset.feedState = state;
      if (state !== 'ok') {
        status.classList.add('service-status-attention');
        status.textContent = state === 'stale' ? 'Updates are delayed. This is not a current service status.' : 'The latest update could not be verified. Check the official source before travelling.';
        if (source && source.last_success_at) status.textContent += ' Last successful check: ' + formatTime(source.last_success_at) + '.';
        body.appendChild(link(kind === 'warnings' ? 'Check current Met Office warnings' : 'Check live Greater Anglia service updates', info.url));
        return;
      }
      status.textContent = 'Checked ' + formatTime(source.last_success_at) + '. Updates are scheduled every 15 minutes; delays are possible.';
      if (!source.items.length) { body.appendChild(el('p', 'feed-empty', info.empty)); return; }
      var displayed = source.items;
      if (kind === 'rail') {
        var priority = {cancelled: 0, delayed: 1, 'replacement-transport': 2, 'service-update': 3, facilities: 4};
        displayed = source.items.slice().sort(function (a, b) {
          var order = (priority[a.status] === undefined ? 3 : priority[a.status]) - (priority[b.status] === undefined ? 3 : priority[b.status]);
          return order || (Date.parse(b.published_at) || 0) - (Date.parse(a.published_at) || 0);
        }).slice(0, 30);
      }
      displayed.forEach(function (item) {
        if (!item || typeof item.title !== 'string' || !safeUrl(item.url)) return;
        var card = el('article', 'service-notice' + (kind === 'warnings' ? ' warning-notice' : ''));
        if (kind === 'rail') {
          var labels = {cancelled: 'Cancellation', delayed: 'Delay', 'replacement-transport': 'Replacement transport', facilities: 'Facilities update', 'service-update': 'Service update'};
          card.appendChild(el('span', 'service-badge', labels[item.status] || 'Service update'));
        }
        var heading = el('h4'); heading.appendChild(link(item.title, item.url)); card.appendChild(heading);
        if (kind === 'warnings' && typeof item.description === 'string') card.appendChild(el('p', 'warning-copy', item.description));
        if (kind === 'rail' && item.published_at) card.appendChild(el('p', 'service-credit', 'Operator notice: ' + formatTime(item.published_at)));
        body.appendChild(card);
      });
      if (source.items.length > displayed.length) body.appendChild(link('View all operator notices', info.url));
    }).catch(function () {
      if (!container.isConnected) return;
      container.dataset.feedState = 'unavailable';
      status.classList.add('service-status-attention');
      status.textContent = 'Updates are temporarily unavailable. Check the official source for the current position.';
      body.appendChild(link(kind === 'warnings' ? 'Open Met Office warnings' : 'Open Greater Anglia service updates', info.url));
    });
  }
  function renderHourly(container, row, place) {
    container.textContent = '';
    var summary = el('p', 'service-detail', '48 hourly forecast periods from the current forecast hour for ' + place + '. All times are UK local time.');
    container.appendChild(summary);
    var scroll = el('div', 'hourly-scroll'); scroll.tabIndex = 0; scroll.setAttribute('role', 'region'); scroll.setAttribute('aria-label', place + ' hourly forecast, scroll horizontally for all columns');
    var table = el('table', 'hourly-table');
    var caption = el('caption', null, place + ' — hourly forecast'); table.appendChild(caption);
    var head = el('thead'), tr = el('tr');
    ['Time (UK)', 'Conditions', 'Temperature', 'Feels like', 'Rain chance', 'Wind', 'Gusts'].forEach(function (title) { var th = el('th', null, title); th.scope = 'col'; tr.appendChild(th); });
    head.appendChild(tr); table.appendChild(head);
    var body = el('tbody'), h = row.hourly;
    h.time.forEach(function (time, i) {
      var line = el('tr'), stamp = el('th', null, formatTime(time)); stamp.scope = 'row'; line.appendChild(stamp);
      var condition = weatherCode(h.weather_code[i], h.is_day[i] === 0);
      [condition[0] + ' ' + condition[1], number(h.temperature_2m[i], '°C'), number(h.apparent_temperature[i], '°C'), number(h.precipitation_probability[i], '%'), number(h.wind_speed_10m[i], ' mph'), number(h.wind_gusts_10m[i], ' mph')].forEach(function (value) { line.appendChild(el('td', null, value)); });
      body.appendChild(line);
    });
    table.appendChild(body); scroll.appendChild(table); container.appendChild(scroll);
  }
  function renderForecastCards(container, rows) {
    container.textContent = '';
    rows.forEach(function (row, i) {
      var current = row.current, daily = row.daily, condition = weatherCode(current.weather_code, current.is_day === 0);
      var card = el('article', 'weather-card'); card.appendChild(el('h3', null, places[i][0]));
      card.appendChild(el('div', 'weather-now', condition[0] + ' ' + number(current.temperature_2m, '°C')));
      card.appendChild(el('div', null, condition[1]));
      card.appendChild(el('p', 'service-detail', 'Feels like ' + number(current.apparent_temperature, '°C') + ' · Humidity ' + number(current.relative_humidity_2m, '%')));
      card.appendChild(el('p', 'service-detail', 'Wind ' + number(current.wind_speed_10m, ' mph') + ' · Gusts ' + number(current.wind_gusts_10m, ' mph')));
      card.appendChild(el('p', 'service-credit', 'Forecast valid ' + formatTime(current.time)));
      var days = el('div', 'weather-days');
      daily.time.forEach(function (time, j) {
        var day = el('div', 'weather-day'), code = weatherCode(daily.weather_code[j]);
        day.appendChild(el('strong', null, formatForecastDay(time, row.utc_offset_seconds)));
        var icon = el('span', 'symbol', code[0]); icon.setAttribute('aria-label', code[1]); icon.title = code[1]; day.appendChild(icon);
        day.appendChild(el('span', null, number(daily.temperature_2m_max[j], '°') + ' / ' + number(daily.temperature_2m_min[j], '°')));
        day.appendChild(el('span', 'day-rain', 'Rain ' + number(daily.precipitation_probability_max[j], '%'))); days.appendChild(day);
      });
      card.appendChild(days); container.appendChild(card);
    });
  }
  function renderWeather(panel, force, town) {
    panel.textContent = '';
    var view = el('section', 'weather-view services-view'); panel.appendChild(view);
    view.appendChild(el('div', 'service-kicker', 'Local services / Weather'));
    view.appendChild(el('h2', null, 'Norfolk & Suffolk weather'));
    view.appendChild(el('p', 'service-intro', 'Plan the next two days with hourly forecasts for 28 towns, five-day outlooks and official weather warnings.'));
    var warningBox = el('section', 'warnings-section');
    warningBox.appendChild(el('h3', null, 'Met Office warnings — East of England'));
    warningBox.appendChild(el('p', 'service-detail', 'Official warnings for the wider region, including Norfolk and Suffolk. Open a warning to check its affected areas and validity.'));
    var warningFeed = el('div'); warningBox.appendChild(warningFeed); view.appendChild(warningBox);
    renderFeed(warningFeed, 'warnings', force);
    var controls = el('div', 'service-controls'), label = el('label', null, 'Hourly forecast for'); label.htmlFor = 'weather-place';
    var select = el('select', 'service-select'); select.id = 'weather-place';
    places.forEach(function (p, i) { var option = el('option', null, p[0]); option.value = String(i); select.appendChild(option); });
    try { var saved = sessionStorage.getItem('eab-weather-place'); if (/^\d+$/.test(saved || '') && Number(saved)<places.length) select.value = saved; } catch (_) {}
    var chosen=places.findIndex(p=>p[3]===town);if(chosen>=0)select.value=String(chosen);
    var refresh = el('button', 'weather-refresh', 'Refresh weather'); refresh.type = 'button';
    controls.appendChild(label); controls.appendChild(select); controls.appendChild(refresh); view.appendChild(controls);
    var status = el('p', 'service-status', 'Loading hourly forecast…'); status.setAttribute('role', 'status'); view.appendChild(status);
    var hourly = el('section', 'hourly-section'); hourly.appendChild(el('h3', null, 'Next 48 hours')); var hourlyData = el('div'); hourly.appendChild(hourlyData); view.appendChild(hourly);
    view.appendChild(el('h3', 'service-section-title', 'Current conditions & five-day outlook'));
    var cards = el('div', 'weather-grid'); view.appendChild(cards);
    var credit = el('p', 'service-credit', 'Weather data by '); credit.appendChild(link('Open-Meteo', 'https://open-meteo.com/')); credit.appendChild(document.createTextNode(' · ')); credit.appendChild(link('CC BY 4.0', 'https://creativecommons.org/licenses/by/4.0/')); credit.appendChild(document.createTextNode('. Values are rounded. Temperatures in °C; wind in mph. — means unavailable.')); view.appendChild(credit);
    var latest = null;
    function showHourly() { if (latest) renderHourly(hourlyData, latest.rows[Number(select.value)], places[Number(select.value)][0]); }
    select.addEventListener('change', function () { try { sessionStorage.setItem('eab-weather-place', select.value); } catch (_) {} showHourly(); });
    async function update(forced) {
      refresh.disabled = true; status.textContent = 'Loading hourly forecast…'; status.classList.remove('service-status-attention');
      try {
        var result = await fetchForecast(forced); if (!view.isConnected) return;
        latest = result; view.dataset.forecastState = result.cached ? 'cached' : 'ok';
        status.textContent = (result.cached ? 'Live refresh failed. Showing the saved forecast retrieved ' : 'Forecast retrieved ') + formatTime(new Date(result.at).toISOString()) + '.';
        if (result.cached) status.classList.add('service-status-attention');
        showHourly(); renderForecastCards(cards, result.rows);
      } catch (_) {
        if (!view.isConnected) return;
        view.dataset.forecastState = 'unavailable'; hourlyData.textContent = ''; cards.textContent = '';
        status.textContent = 'Forecast temporarily unavailable. Try Refresh weather or check the Met Office.'; status.classList.add('service-status-attention');
        hourlyData.appendChild(link('Open the Met Office forecast', 'https://weather.metoffice.gov.uk/'));
      } finally { refresh.disabled = false; }
    }
    refresh.addEventListener('click', function () { update(true); renderFeed(warningFeed, 'warnings', true); });
    update(force);
    // Refresh only while the visitor is viewing this section; no background polling on other pages.
    var timer = setInterval(function () {
      if (!view.isConnected) { clearInterval(timer); return; }
      if (!document.hidden) { renderFeed(warningFeed, 'warnings', true); update(false); }
    }, 5 * 60 * 1000);
  }

  var api = {renderWeather: renderWeather, renderFeed: renderFeed, loadServices: loadServices, fetchForecast: fetchForecast, forecastUrl: forecastUrl, validateForecast: validateForecast, feedState: feedState, formatTime: formatTime, formatForecastDay: formatForecastDay, weatherCode: weatherCode, safeUrl: safeUrl, places: places};
  root.EABServices = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window === 'undefined' ? globalThis : window);

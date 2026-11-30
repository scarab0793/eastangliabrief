'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const services = require('../assets/services.js');

// Test-only forecasts; production snapshots are never read or written by this suite.
function forecastFixture() {
  const hour = Math.floor(Date.now() / 3600000) * 3600;
  const day = Math.floor(hour / 86400) * 86400;
  return services.places.map((place, city) => ({
    latitude: place[1], longitude: place[2], timezone: 'Europe/London', utc_offset_seconds: 0,
    current: {
      time: hour, temperature_2m: 8 + city, apparent_temperature: 6 + city,
      relative_humidity_2m: 74, weather_code: 3, wind_speed_10m: 12,
      wind_gusts_10m: 21, is_day: 1
    },
    hourly: {
      time: Array.from({length: 48}, (_, i) => hour + i * 3600),
      temperature_2m: Array(48).fill(8 + city),
      apparent_temperature: Array(48).fill(6 + city),
      weather_code: Array(48).fill(3),
      precipitation_probability: Array(48).fill(30),
      wind_speed_10m: Array(48).fill(12),
      wind_gusts_10m: Array(48).fill(21),
      is_day: Array(48).fill(1)
    },
    daily: {
      time: Array.from({length: 5}, (_, i) => day + i * 86400),
      weather_code: Array(5).fill(3),
      temperature_2m_max: Array(5).fill(12),
      temperature_2m_min: Array(5).fill(4),
      precipitation_probability_max: Array(5).fill(40)
    }
  }));
}

test('hourly request covers all 28 towns, 48 hours, five days and explicit UK timezone', () => {
  const url = new URL(services.forecastUrl());
  assert.equal(url.origin, 'https://api.open-meteo.com');
  assert.equal(url.searchParams.get('timeformat'), 'unixtime');
  assert.equal(url.searchParams.get('timezone'), 'Europe/London');
  assert.equal(url.searchParams.get('forecast_hours'), '48');
  assert.equal(url.searchParams.get('forecast_days'), '5');
  assert.equal(url.searchParams.get('wind_speed_unit'), 'mph');
  assert.equal(url.searchParams.get('latitude').split(',').length, 28);
  assert.equal(url.searchParams.get('longitude').split(',').length, 28);
  assert.ok(url.searchParams.get('hourly').split(',').includes('precipitation_probability'));
});

test('valid 28-town forecast survives validation without data loss', () => {
  const rows = forecastFixture();
  assert.equal(services.validateForecast(rows), rows);
  assert.equal(rows.length, 28);
  assert.equal(rows[3].hourly.time.length, 48);
});

test('null weather values remain unavailable rather than turning into zero', () => {
  const rows = forecastFixture();
  rows[0].current.temperature_2m = null;
  rows[0].hourly.temperature_2m[0] = null;
  rows[0].hourly.weather_code[0] = null;
  rows[0].daily.precipitation_probability_max[0] = null;
  services.validateForecast(rows);
  assert.equal(rows[0].hourly.temperature_2m[0], null);
  assert.deepEqual(services.weatherCode(null, false), ['—', 'Unavailable']);
  assert.deepEqual(services.weatherCode(undefined, false), ['—', 'Unavailable']);
});

test('partial locations and truncated hourly/daily data are rejected', () => {
  assert.throws(() => services.validateForecast(forecastFixture().slice(0, 5)));
  const hourly = forecastFixture();
  hourly[3].hourly.wind_gusts_10m.pop();
  assert.throws(() => services.validateForecast(hourly));
  const daily = forecastFixture();
  daily[5].daily.time.pop();
  assert.throws(() => services.validateForecast(daily));
});

test('invalid values, unordered times and a wrong timezone cannot become a forecast', () => {
  const badValue = forecastFixture();
  badValue[0].hourly.temperature_2m[1] = 'not a temperature';
  assert.throws(() => services.validateForecast(badValue));
  const badTime = forecastFixture();
  badTime[0].hourly.time[1] = badTime[0].hourly.time[0];
  assert.throws(() => services.validateForecast(badTime));
  const wrongZone = forecastFixture();
  wrongZone[0].timezone = 'America/New_York';
  assert.throws(() => services.validateForecast(wrongZone));
});

test('a provider response with stale or implausibly future current conditions is rejected', () => {
  const now = Date.now();
  const old = forecastFixture();
  old[0].current.time = now / 1000 - 2 * 3600 - 1;
  assert.throws(() => services.validateForecast(old, now));
  const future = forecastFixture();
  future[0].current.time = now / 1000 + 30 * 60 + 1;
  assert.throws(() => services.validateForecast(future, now));
});

test('hourly coverage must start near the present and use exact one-hour steps', () => {
  const now = Date.now();
  const currentHour = Math.floor(now / 3600000) * 3600;
  for (const start of [currentHour - 7201, currentHour + 3601]) {
    const rows = forecastFixture();
    rows[0].hourly.time = Array.from({length: 48}, (_, i) => start + i * 3600);
    assert.throws(() => services.validateForecast(rows, now));
  }
  const gap = forecastFixture();
  gap[0].hourly.time[10] += 60;
  assert.throws(() => services.validateForecast(gap, now));
});

test('daily labels preserve provider calendar dates across both UK clock changes', () => {
  const year = new Date().getUTCFullYear();
  const lastSunday = month => {
    const date = new Date(Date.UTC(year, month + 1, 0));
    date.setUTCDate(date.getUTCDate() - date.getUTCDay());
    return date.getTime() / 1000;
  };
  // Open-Meteo daily boundaries use its fixed response offset; it must be added back
  // before formatting the calendar date, including dates on the other side of DST.
  const autumnSunday = lastSunday(9);
  assert.equal(services.formatForecastDay(autumnSunday - 3600, 3600), 'Sun');
  assert.equal(services.formatForecastDay(autumnSunday + 86400 - 3600, 3600), 'Mon');
  const springSunday = lastSunday(2);
  assert.equal(services.formatForecastDay(springSunday - 3600, 3600), 'Sun');
  assert.equal(services.formatForecastDay(springSunday + 86400 - 3600, 3600), 'Mon');
  assert.equal(services.formatForecastDay('not-a-date', 3600), 'Unavailable');
  assert.equal(services.formatForecastDay(springSunday, undefined), 'Unavailable');
});

test('autumn repeated 01:00 is distinguished as BST and GMT using absolute times', () => {
  // The last Sunday in October is computed for the current year; the host timezone is irrelevant.
  const lastOctoberDay = new Date(Date.UTC(new Date().getUTCFullYear(), 10, 0));
  lastOctoberDay.setUTCDate(lastOctoberDay.getUTCDate() - lastOctoberDay.getUTCDay());
  const firstOne = lastOctoberDay.getTime() / 1000;
  const before = services.formatTime(firstOne);
  const after = services.formatTime(firstOne + 3600);
  assert.match(before, /01:00/);
  assert.match(after, /01:00/);
  assert.match(before, /\bBST\b/);
  assert.match(after, /\bGMT\b/);
  assert.notEqual(before, after);
});

test('invalid timestamps are shown as unavailable', () => {
  assert.equal(services.formatTime('not-a-date'), 'Unavailable');
  assert.equal(services.formatTime(null), 'Unavailable');
});

test('feed freshness changes at 45 minutes; a failed check never means all clear', () => {
  const now = Date.now();
  const source = (age, status = 'ok') => ({
    status, last_success_at: new Date(now - age).toISOString(), items: []
  });
  assert.equal(services.feedState(source(0), now), 'ok');
  assert.equal(services.feedState(source(45 * 60000), now), 'ok');
  assert.equal(services.feedState(source(45 * 60000 + 1), now), 'stale');
  assert.equal(services.feedState(source(1000, 'unavailable'), now), 'unavailable');
  assert.equal(services.feedState(source(-6 * 60000), now), 'unavailable');
});

test('missing, malformed and unverified feeds are unavailable', () => {
  const now = Date.now();
  for (const source of [
    null, {},
    {status: 'ok', items: [], last_success_at: 'not-a-date'},
    {status: 'ok', items: 'invalid', last_success_at: new Date(now).toISOString()},
    {status: 'pending', items: [], last_success_at: new Date(now).toISOString()}
  ]) assert.equal(services.feedState(source, now), 'unavailable');
});

test('external feed links allow HTTPS and reject executable or credential-bearing URLs', () => {
  assert.equal(services.safeUrl('https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings'),
    'https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings');
  for (const url of ['javascript:alert(1)', 'data:text/html,test', 'http://example.com/',
    'https://user:password@example.com/', '//example.com/', 'not a URL']) {
    assert.equal(services.safeUrl(url), null);
  }
});

test('all 28 town IDs match active registry', () => {
 const registry=require('../data/sources.json');
 const ids=services.places.map(p=>p[3]);
 assert.equal(ids.length,28);
 assert.equal(new Set(ids).size,28);
 assert.deepEqual(ids.slice().sort(),registry.towns.filter(t=>t.active).map(t=>t.id).sort());
 assert.ok(services.places.every(p=>p[1]>=51.9&&p[1]<=53.0&&p[2]>=0.3&&p[2]<=1.9));
});
test('a distant mismatched forecast location is rejected', () => {
 const rows=forecastFixture();[rows[0],rows[4]]=[rows[4],rows[0]];
 assert.throws(()=>services.validateForecast(rows));
});

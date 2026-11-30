'use strict';

// Run in CI after starting the local static server. All provider requests are intercepted;
// these explicitly labelled fixtures are never saved into production data files.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const base = process.env.EAB_TEST_BASE_URL || 'http://127.0.0.1:8000/';
const origin = new URL(base).origin;
const output = path.resolve('audit-results/services');
fs.mkdirSync(output, {recursive: true});
const report = {started_at: new Date().toISOString(), base, provider_requests: 'mocked', checks: []};
const directory = JSON.parse(fs.readFileSync(path.resolve('data/transport-links.json'), 'utf8'));
const weatherPlaces = require('../assets/services.js').places;
const placeNames = weatherPlaces.map(p=>p[0]);
const towns = require('../data/news.json').cities;
let browser;

function forecastFixture() {
  const hour = Math.floor(Date.now() / 3600000) * 3600;
  const day = Math.floor(hour / 86400) * 86400;
  return placeNames.map((name, city) => ({
    latitude: weatherPlaces[city][1], longitude: weatherPlaces[city][2], timezone: 'Europe/London', utc_offset_seconds: 0,
    current: {time: hour, temperature_2m: city === 0 ? null : 8 + city,
      apparent_temperature: 6 + city, relative_humidity_2m: 74,
      weather_code: 3, wind_speed_10m: 12, wind_gusts_10m: 21, is_day: 1},
    hourly: {
      time: Array.from({length: 48}, (_, i) => hour + i * 3600),
      temperature_2m: Array.from({length: 48}, (_, i) => city === 0 && i === 0 ? null : 8 + city),
      apparent_temperature: Array(48).fill(6 + city), weather_code: Array(48).fill(3),
      precipitation_probability: Array(48).fill(30), wind_speed_10m: Array(48).fill(12),
      wind_gusts_10m: Array(48).fill(21), is_day: Array(48).fill(1)
    },
    daily: {
      time: Array.from({length: 5}, (_, i) => day + i * 86400), weather_code: Array(5).fill(3),
      temperature_2m_max: Array(5).fill(12), temperature_2m_min: Array(5).fill(4),
      precipitation_probability_max: Array(5).fill(40)
    }
  }));
}

function snapshotFixture(mode) {
  const now = Date.now();
  const age = mode === 'stale' ? 46 * 60000 : 1000;
  const stamp = new Date(now - age).toISOString();
  const status = mode === 'unavailable' ? 'unavailable' : 'ok';
  const empty = mode === 'empty' || mode === 'stale' || mode === 'unavailable';
  return {
    schema_version: mode === 'invalid' ? 999 : 1,
    generated_at: new Date(now).toISOString(),
    sources: {
      warnings: {status, last_success_at: stamp, checked_at: stamp, items: empty ? [] : [{
        id: 'test-warning', title: 'TEST FIXTURE — Yellow wind warning',
        url: 'https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings',
        description: 'Test-only regional weather notice. This is not a real warning.'
      }]},
      rail: {status, last_success_at: stamp, checked_at: stamp, items: empty ? [] : [{
        id: 'test-rail', title: 'TEST FIXTURE — Norwich service disruption',
        url: 'https://www.journeycheck.com/greateranglia/',
        status: 'delayed', published_at: stamp
      }]}
    }
  };
}

async function installRoutes(context, state, requests) {
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname === 'api.open-meteo.com') {
      requests.forecast += 1;
      if (state.forecast === 'failure') return route.abort('failed');
      const rows = forecastFixture();
      if (state.forecast === 'partial') rows[3].hourly.temperature_2m.pop();
      return route.fulfill({status: 200, contentType: 'application/json',
        headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(rows)});
    }
    if (url.origin === origin && url.pathname.endsWith('/data/services.json')) {
      requests.snapshot += 1;
      if (state.snapshot === 'failure') return route.fulfill({status: 503, body: 'Test-only provider failure'});
      return route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(snapshotFixture(state.snapshot))});
    }
    if (url.origin !== origin) {
      if (url.hostname === 'embed.waze.com') requests.waze += 1;
      // The real third-party map is checked separately by the live browser QA.
      return route.abort('blockedbyclient');
    }
    return route.continue();
  });
}

async function noOverflow(page, label) {
  const geometry = await page.evaluate(() => ({
    viewport: innerWidth, page: document.documentElement.scrollWidth,
    body: document.body.scrollWidth
  }));
  assert.ok(geometry.page <= geometry.viewport + 2,
    `${label}: page width ${geometry.page} exceeds viewport ${geometry.viewport}`);
  assert.ok(geometry.body <= geometry.viewport + 2,
    `${label}: body width ${geometry.body} exceeds viewport ${geometry.viewport}`);
}

async function waitForecast(page, state) {
  await page.waitForFunction(expected => document.querySelector('.weather-view')?.dataset.forecastState === expected, state);
}

async function waitFeed(page, selector, state) {
  await page.waitForFunction(({selector, state}) => {
    const root = document.querySelector(selector);
    const node = root?.matches('[data-feed-state]') ? root : root?.querySelector('[data-feed-state]');
    return node?.dataset.feedState === state;
  }, {selector, state});
}

async function runCase(name, options, callback) {
  const context = await browser.newContext({
    viewport: options.viewport || {width: 390, height: 844},
    colorScheme: options.theme || 'light'
  });
  await context.addInitScript(theme => {
    try { localStorage.setItem('eab-theme', theme); } catch (_) {}
  }, options.theme || 'light');
  const state = {forecast: 'ok', snapshot: 'fresh', ...options.state};
  const requests = {forecast: 0, snapshot: 0, waze: 0};
  await installRoutes(context, state, requests);
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const started = Date.now();
  try {
    await callback(page, state, requests);
    assert.deepEqual(errors, [], `${name}: uncaught browser errors`);
    report.checks.push({name, passed: true, milliseconds: Date.now() - started, requests});
    console.log(`PASS ${name}`);
  } catch (error) {
    report.checks.push({name, passed: false, error: error.stack, page_errors: errors, requests});
    console.error(`FAIL ${name}: ${error.message}`);
    await page.screenshot({path: path.join(output, `${name}-failure.png`), fullPage: true}).catch(() => {});
  } finally {
    await context.close();
  }
}

(async () => {
  browser = await chromium.launch({headless: true});
  try {
    for (const [device, width, height] of [['phone', 390, 844], ['tablet', 768, 1024], ['desktop', 1440, 900]]) {
      for (const theme of ['light', 'dark']) {
        await runCase(`${device}-${theme}`, {viewport: {width, height}, theme}, async (page, state, requests) => {
          await page.goto(base + '#all', {waitUntil: 'domcontentloaded'});
          await page.locator('.story h4 a').first().waitFor();

          for (const [county,code] of [['Norfolk','NFK'],['Suffolk','SFK']]) {
            await page.goto(base+'#'+county.toLowerCase());
            await page.getByRole('heading',{name:county+' news',exact:true}).waitFor();
            assert.equal(await page.locator('.section-head').count(),14);
            assert.equal(await page.getByLabel(county+' town',{exact:true}).locator('option').count(),15);
            const countyStories=towns.flatMap(t=>t.items).filter(i=>i.coverage?.scope==='county'&&i.coverage.counties.includes(county.toLowerCase()));
            assert.equal(await page.locator('.county-stories .story').count(),countyStories.length,'County reporting must remain available on the county overview');
            for(const town of towns.filter(t=>t.county===code)) {
              await page.getByLabel(county+' town',{exact:true}).selectOption(town.id);
              await page.getByRole('heading',{name:town.name,exact:true}).waitFor();
              assert.equal(new URL(page.url()).hash,'#'+town.id);
              assert.equal(await page.locator('.town-weather-link').getAttribute('href'),'#weather/'+town.id);
              assert.equal(await page.locator('.town-sources a').count(),town.sources.length);
              const localStories=town.items.filter(i=>i.coverage?.scope!=='county');
              assert.equal(await page.locator('.story').count(),localStories.length,'Town pages must not mislabel county-wide reporting as town-specific');
              const townLinks=await page.locator('.story h4 a').evaluateAll(a=>a.map(x=>x.getAttribute('href')));
              for(const item of countyStories)assert.ok(!townLinks.includes('/articles/'+item.id+'/'),'County story leaked into '+town.name);
              if(!localStories.length)assert.match(await page.locator('#panel').innerText(),/No verified stories published yet/);
              await noOverflow(page,town.name);
            }
          }
          await page.goto(base+'#weather/leiston');
          await waitForecast(page,'ok');
          assert.match(await page.locator('.hourly-table caption').textContent(),/Leiston/);
          assert.equal(await page.locator('.weather-card').count(),28);
          await noOverflow(page,'Leiston weather');
          await page.goto(base+'#all');
          await page.locator('.story h4 a').first().waitFor();
          const first = page.locator('.story h4 a').first();
          const articleUrl = await first.getAttribute('href');
          const articleTitle = await first.textContent();
          assert.match(articleUrl, /^\/articles\/[ag][a-z0-9]+\/$/i);

          await page.goto(base + '#weather', {waitUntil: 'domcontentloaded'});
          await waitForecast(page, 'ok');
          await waitFeed(page, '.warnings-section', 'ok');
          assert.equal(await page.locator('.hourly-table tbody tr').count(), 48);
          assert.equal(await page.locator('.weather-card').count(), 28);
          assert.equal(await page.locator('.weather-day').count(), 140);
          assert.match(await page.locator('.warning-notice').innerText(), /TEST FIXTURE/);
          await page.getByLabel('Hourly forecast for',{exact:true}).selectOption({label:'Norwich'});
          assert.equal((await page.locator('.hourly-table tbody tr').first().locator('td').nth(1).textContent()).trim(), '—');
          assert.equal(await page.locator('html').getAttribute('data-theme'), theme);
          const beforeSelect = requests.forecast;
          await page.getByLabel('Hourly forecast for', {exact: true}).selectOption({label: 'Lowestoft'});
          assert.match(await page.locator('.hourly-table caption').textContent(), /Lowestoft/);
          assert.equal((await page.locator('.hourly-table tbody tr').first().locator('td').nth(1).textContent()).trim(), '11°C');
          assert.equal(requests.forecast, beforeSelect, 'Changing town should reuse the 28-town forecast');
          await page.getByRole('button', {name: 'Refresh weather', exact: true}).click();
          await page.waitForFunction(() => !document.querySelector('.weather-refresh')?.disabled);
          assert.equal(requests.forecast, beforeSelect + 1, 'Refresh must request a new forecast');
          assert.equal(await page.locator('.hourly-table tbody tr').count(), 48);
          await noOverflow(page, `${device} ${theme} weather`);
          await page.screenshot({path: path.join(output, `${device}-${theme}-weather.png`), fullPage: true});

          await page.goto(base + '#travel', {waitUntil: 'domcontentloaded'});
          await page.locator('.station-card').first().waitFor();
          await waitFeed(page, '.travel-rail-feed', 'ok');
          assert.equal(await page.locator('.station-card').count(), directory.stations.length);
          assert.match(await page.locator('.travel-rail-feed .service-notice').innerText(), /TEST FIXTURE/);
          const map = page.locator('iframe.travel-map');
          assert.match(await map.getAttribute('src'), /^https:\/\/embed\.waze\.com\/iframe\?/);
          await page.getByLabel('Map area', {exact: true}).selectOption('lowestoft');
          const mapUrl = new URL(await map.getAttribute('src'));
          assert.equal(mapUrl.searchParams.get('lat'), '52.4752');
          assert.equal(mapUrl.searchParams.get('lon'), '1.7517');
          assert.equal(mapUrl.searchParams.get('zoom'), '12');
          assert.equal(await page.getByRole('link', {name: /Open the Waze traffic map for Lowestoft/}).getAttribute('href'), mapUrl.href);
          await page.getByLabel('Show operators serving', {exact: true}).selectOption('lowestoft');
          const expectedBus = directory.bus_operators.filter(operator => operator.coverage.includes('lowestoft'));
          assert.equal(await page.locator('.bus-operator-card').count(), expectedBus.length);
          assert.deepEqual((await page.locator('.bus-operator-card h4').allTextContents()).sort(), expectedBus.map(operator => operator.name).sort());
          await page.getByLabel('Show operators serving', {exact: true}).selectOption('all');
          assert.equal(await page.locator('.bus-operator-card').count(), directory.bus_operators.length);
          const beforeRailRefresh = requests.snapshot;
          await page.getByRole('button', {name: 'Refresh rail updates', exact: true}).click();
          await page.waitForFunction(() => !document.querySelector('.travel-section-head button')?.disabled);
          assert.ok(requests.snapshot > beforeRailRefresh, 'Rail refresh must fetch the published snapshot');
          await noOverflow(page, `${device} ${theme} travel`);
          await page.screenshot({path: path.join(output, `${device}-${theme}-travel.png`), fullPage: true});

          await page.goto(new URL(articleUrl,base).href, {waitUntil: 'domcontentloaded'});
          await page.locator('.article-view h1').waitFor();
          assert.equal((await page.locator('.article-view h1').textContent()).trim(), articleTitle.trim());
          assert.equal(new URL(page.url()).pathname, articleUrl);
          await noOverflow(page, `${device} ${theme} existing article`);
        });
      }
    }

    for (const [mode, expected] of [['stale', 'stale'], ['unavailable', 'unavailable'], ['invalid', 'unavailable'], ['failure', 'unavailable']]) {
      await runCase(`feed-${mode}`, {state: {snapshot: mode}}, async page => {
        await page.goto(base + '#weather', {waitUntil: 'domcontentloaded'});
        await waitForecast(page, 'ok');
        await waitFeed(page, '.warnings-section', expected);
        assert.equal(await page.locator('.warnings-section .feed-empty').count(), 0, 'Failed or old feed must never say no warnings');
        assert.equal(await page.locator('.warnings-section .warning-notice').count(), 0, 'Unverified warnings must not look current');
        assert.match(await page.locator('.warnings-section').innerText(), /delayed|could not be verified|unavailable/i);
        await page.goto(base + '#travel', {waitUntil: 'domcontentloaded'});
        await waitFeed(page, '.travel-rail-feed', expected);
        assert.equal(await page.locator('.travel-rail-feed .feed-empty').count(), 0, 'Failed or old rail data must not say no notices');
        assert.equal(await page.locator('.travel-rail-feed .service-notice').count(), 0);
        await noOverflow(page, `feed ${mode}`);
      });
    }

    await runCase('fresh-empty-feed', {state: {snapshot: 'empty'}}, async page => {
      await page.goto(base + '#weather', {waitUntil: 'domcontentloaded'});
      await waitFeed(page, '.warnings-section', 'ok');
      assert.match(await page.locator('.warnings-section .feed-empty').textContent(), /No warnings listed for East of England/);
      await page.goto(base + '#travel', {waitUntil: 'domcontentloaded'});
      await waitFeed(page, '.travel-rail-feed', 'ok');
      assert.match(await page.locator('.travel-rail-feed .feed-empty').textContent(), /No notices listed/);
    });

    for (const mode of ['failure', 'partial']) {
      await runCase(`forecast-${mode}`, {state: {forecast: mode}}, async page => {
        await page.goto(base + '#weather', {waitUntil: 'domcontentloaded'});
        await waitForecast(page, 'unavailable');
        await waitFeed(page, '.warnings-section', 'ok');
        assert.equal(await page.locator('.hourly-table tbody tr').count(), 0);
        assert.equal(await page.locator('.weather-card').count(), 0);
        assert.match(await page.locator('.weather-view').innerText(), /Forecast temporarily unavailable/);
        assert.equal(await page.getByRole('link', {name: 'Open the Met Office forecast', exact: true}).count(), 1);
        assert.equal(await page.getByRole('button', {name: 'Refresh weather', exact: true}).isEnabled(), true);
        await noOverflow(page, `forecast ${mode}`);
      });
    }

    await runCase('saved-forecast-on-refresh-failure', {}, async (page, state) => {
      await page.goto(base + '#weather', {waitUntil: 'domcontentloaded'});
      await waitForecast(page, 'ok');
      state.forecast = 'failure';
      await page.getByRole('button', {name: 'Refresh weather', exact: true}).click();
      await waitForecast(page, 'cached');
      assert.equal(await page.locator('.hourly-table tbody tr').count(), 48);
      assert.match(await page.locator('.weather-view').innerText(), /Live refresh failed\. Showing the saved forecast retrieved/);
    });
  } finally {
    if (browser) await browser.close();
    report.finished_at = new Date().toISOString();
    report.passed = report.checks.filter(check => check.passed).length;
    report.failed = report.checks.filter(check => !check.passed).length;
    fs.writeFileSync(path.join(output, 'report.json'), JSON.stringify(report, null, 2));
  }
  console.log(JSON.stringify({checks: report.checks.length, passed: report.passed, failed: report.failed, screenshots: output}));
  if (report.failed) process.exitCode = 1;
})().catch(error => { console.error(error); process.exitCode = 1; });

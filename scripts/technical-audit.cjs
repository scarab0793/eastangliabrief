const {chromium} = require('playwright');
const fs = require('fs');
const dir = 'audit-results';
fs.mkdirSync(dir, {recursive: true});

// Capture frame origin before Playwright flattens errors into pageerror events.
// No message whitelist: first-party exceptions fail; provider errors stay in the report.
async function captureErrors(page, expectedOrigin, metadata, externalLog) {
  let active = {route: 'initial-load', errors: [], externalErrors: []};
  await page.exposeFunction('__eabAuditIssue', issue => {
    const entry = {...metadata, route: active.route, ...issue};
    const external = !issue.isTop && issue.origin && issue.origin !== 'null' && issue.origin !== expectedOrigin;
    if (external) {
      active.externalErrors.push(entry);
      externalLog.push(entry);
    } else {
      // Opaque/unattributed frames are not silently classified as external providers.
      active.errors.push(entry);
    }
  });
  await page.addInitScript(() => {
    const pending = [];
    function send(type, message, sourceURL, stack, line, column) {
      const issue = {
        type, message: String(message), sourceURL: sourceURL || location.href,
        frameURL: location.href, origin: location.origin, isTop: window === window.top,
        stack: stack || null, line: line || null, column: column || null,
        observedAt: new Date().toISOString()
      };
      pending.push(window.__eabAuditIssue(issue).catch(() => {}));
    }
    window.__eabAuditFlush = () => Promise.all(pending);
    window.addEventListener('error', event => {
      // Resource-load errors have no JavaScript exception/message.
      if (!event.message && !event.error) return;
      send('error', event.message || event.error.message, event.filename,
        event.error && event.error.stack, event.lineno, event.colno);
    }, true);
    window.addEventListener('unhandledrejection', event => {
      const reason = event.reason;
      send('unhandledrejection', reason && reason.message ? reason.message : String(reason),
        location.href, reason && reason.stack);
    });
  });
  return {
    reset(route) { active = {route, errors: [], externalErrors: []}; },
    snapshot() { return {errors: [...active.errors], externalErrors: [...active.externalErrors]}; },
    async flush() {
      await Promise.all(page.frames().map(frame => frame.evaluate(() =>
        window.__eabAuditFlush ? window.__eabAuditFlush() : null
      ).catch(() => {}))); // A provider frame can detach during route navigation.
    }
  };
}

(async () => {
  const report = {browser: [], links: [], externalErrors: [], publication: null};
  let failures = 0;
  const browser = await chromium.launch({headless: true});
  const base = 'http://127.0.0.1:8000/';
  try {
    for (const [name, width, height] of [['mobile', 390, 844], ['tablet', 768, 1024], ['desktop', 1440, 900]]) {
      for (const theme of ['light', 'dark']) {
        const page = await browser.newPage({viewport: {width, height}, colorScheme: theme});
        const audit = await captureErrors(page, new URL(base).origin, {name, theme}, report.externalErrors);
        try {
          await page.goto(base);
          await page.waitForSelector('.story');
          const first = await page.locator('.story h4 a').first().getAttribute('href');
          if (!/^\/articles\/[ag][a-z0-9]+\/$/.test(first)) throw Error('Unstable article URL');
          await audit.flush();
          const startup = audit.snapshot();
          if (startup.errors.length) {
            report.browser.push({name, theme, route: 'initial-load', ...startup});
            failures++;
          }
          for (const route of ['all', 'norfolk', 'suffolk', ...require('../data/news.json').cities.map(c=>c.id),
            ...require('../data/categories.json').sections.map(s=>s.id), 'sources', 'popular', 'permanent-article', 'permanent-archive']) {
            audit.reset(route);
            const result = {name, theme, route};
            try {
              await page.goto(route==='permanent-article'?new URL(first,base).href:route==='permanent-archive'?new URL('/archive/',base).href:base+'#'+route,{waitUntil:'domcontentloaded'});if(route.startsWith('permanent-'))await page.locator('.permanent-title').waitFor();
              await page.waitForTimeout(250);
              if (route === 'weather') {
                // Timeout is a failed check, never a silently accepted empty state.
                await page.waitForFunction(() =>
                  ['ok', 'cached', 'unavailable'].includes(document.querySelector('.weather-view')?.dataset.forecastState),
                undefined, {timeout: 20000});
                const state = await page.locator('.weather-view').getAttribute('data-forecast-state');
                const hourlyRows = await page.locator('.hourly-table tbody tr').count();
                const weatherCards = await page.locator('.weather-card').count();
                result.weather = {state, hourlyRows, weatherCards};
                if (state === 'unavailable') {
                  const fallback = page.getByRole('link', {name: 'Open the Met Office forecast', exact: true});
                  const refresh = page.getByRole('button', {name: 'Refresh weather', exact: true});
                  result.weather.fallbackUsable = await fallback.isVisible() &&
                    await fallback.getAttribute('href') === 'https://weather.metoffice.gov.uk/' && await refresh.isEnabled();
                  if (!result.weather.fallbackUsable || hourlyRows || weatherCards) throw Error('Weather unavailable state is not usable');
                } else if (hourlyRows !== 48 || weatherCards !== 28) {
                  throw Error('Weather forecast is incomplete');
                }
              }
              result.overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 2);
              result.populated = !!(await page.locator('#panel').innerText()).trim();
              if (['all', 'weather', 'permanent-article'].includes(route)) {
                await page.screenshot({path: dir + '/' + name + '-' + theme + '-' + route.replaceAll('/', '-') + '.png', fullPage: true});
              }
            } catch (error) {
              result.checkError = error.message;
            }
            await audit.flush();
            Object.assign(result, audit.snapshot());
            report.browser.push(result);
            if (result.checkError || result.overflow || !result.populated || result.errors.length) failures++;
          }
          audit.reset('load-timing');
          await page.goto(base);
          const timing = await page.evaluate(() => {
            const navigation = performance.getEntriesByType('navigation')[0];
            return {domContentLoaded: navigation.domContentLoadedEventEnd, load: navigation.loadEventEnd};
          });
          await audit.flush();
          const issues = audit.snapshot();
          report.browser.push({name, theme, timing, ...issues});
          if (issues.errors.length) failures++;
        } finally {
          await page.close();
        }
      }
    }
    const data = JSON.parse(fs.readFileSync('data/news.json', 'utf8'));
    const urls = [...new Set(data.cities.flatMap(city => [...city.sources.map(source => source.url), ...city.items.map(item => item.url)]))];
    // Syntax check only: the separate source audit performs robots-aware availability checks.
    for(const url of urls) {
      let ok=false;try{const p=new URL(url);ok=p.protocol==='https:'&&!p.username&&!p.password;}catch(_){}
      report.links.push({url,ok,check:'https_syntax_only'});
      if(!ok)failures++;
    }
    const liveUrl = 'https://eastangliabrief.co.uk/';
    const page = await browser.newPage();
    const audit = await captureErrors(page, new URL(liveUrl).origin, {name: 'publication'}, report.externalErrors);
    try {
      const response = await page.goto(liveUrl, {timeout: 30000});
      await page.waitForSelector('.story', {timeout: 15000});
      await audit.flush();
      report.publication = {
        url: page.url(), status: response.status(), title: await page.title(),
        stableLinks: await page.locator('.story h4 a').first().getAttribute('href'),
        timing: await page.evaluate(() => performance.getEntriesByType('navigation')[0].toJSON()),
        ...audit.snapshot()
      };
      if (!response.ok() || report.publication.errors.length) failures++;
    } catch (error) {
      report.publication = {url: liveUrl, error: error.message, ...audit.snapshot()};
      failures++;
    }
    await page.close();
  } finally {
    await browser.close();
    fs.writeFileSync(dir + '/report.json', JSON.stringify(report, null, 2));
    if (report.externalErrors.length) console.warn('Third-party frame errors recorded: ' + report.externalErrors.length + '. See report.externalErrors for source URLs and messages.');
    console.log(JSON.stringify({
      browserChecks: report.browser.length, linkChecks: report.links.length,
      linkFailures: report.links.filter(link => !link.ok).length,
      externalFrameErrors: report.externalErrors.length, publication: report.publication, failures
    }));
  }
  if (failures) process.exitCode = 1;
})().catch(error => { console.error(error); process.exitCode = 1; });

// Pass the local /drivers/ URL. Requires playwright-core and Chrome only for publication.
const {chromium} = require('playwright-core');
const path = require('node:path');

async function render() {
  const url = new URL(process.argv[2] || 'http://127.0.0.1:8000/drivers/');
  if (url.protocol !== 'http:' || !['localhost','127.0.0.1','[::1]'].includes(url.hostname))
    throw Error('Use a local preview');
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1380,height:960},deviceScaleFactor:1.5});
    await page.goto(url.href);
    const release = await page.evaluate(async () => {
      await document.fonts.ready;
      const response = await fetch('../instrument-twins/fleet/results/release-check.json');
      if (!response.ok) throw Error('Missing release checks');
      return response.json();
    });
    await page.waitForFunction(n => document.querySelectorAll('#map rect').length === n, release.entries);
    const count = await page.locator('#count').textContent();
    if (Number(count) !== release.entries) throw Error('Directory could not load or was filtered');
    for (const [role, n] of Object.entries(release.coverage)) {
      const value = await page.locator('#card [data-kind="'+role+'"] b').textContent();
      if (Number(value) !== n) throw Error('Stale total for '+role);
    }
    const facts = await page.locator('#card .footnote span').allTextContents();
    if (facts[0] !== release.adapter_checks+' adapter checks' ||
        facts[1] !== release.synthetic_reference_trials.toLocaleString('en-US')+' scripted reference trials' ||
        release.hardware_runs !== 0 || facts[2] !== 'Hardware validation pending')
      throw Error('Review release evidence and image caption');
    // Leave the page's interactive filter hint outside the static graphic.
    await page.addStyleTag({content:'header, #card ~ * {visibility:hidden}'});
    const top = await page.locator('#card .stamp').boundingBox();
    const bottom = await page.locator('#card .footnote').boundingBox();
    const width = Math.ceil(top.width)+64;
    const height = Math.round(width * 630 / 1200);
    const content = bottom.y + bottom.height - top.y;
    if (height < content + 32) throw Error('Card no longer fits the preview');
    const clip = {x:Math.floor(top.x)-32, y:Math.round(top.y-(height-content)/2), width, height};
    await page.screenshot({clip, path:path.resolve(__dirname,'../../drivers/coverage.png')});
  } finally {
    await browser.close();
  }
}
render().catch(error => {console.error(error); process.exitCode=1;});

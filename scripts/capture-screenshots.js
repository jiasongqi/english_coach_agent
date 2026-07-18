const { chromium } = require(require('path').join(process.env.TEMP, 'pw-shot', 'node_modules', 'playwright'));
const path = require('path');
const fs = require('fs');

const outDir = path.join(__dirname, '..', 'docs', 'screenshots');
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
  });

  await page.goto('http://localhost:3000/', { waitUntil: 'networkidle', timeout: 60000 });
  await page.waitForSelector('text=随机挑战', { timeout: 45000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(outDir, 'home.png'), fullPage: false });
  console.log('saved home.png');

  await page.goto('http://localhost:3000/practice/coffee_shop_l1', {
    waitUntil: 'networkidle',
    timeout: 60000,
  });
  await page.waitForSelector('text=/What can I get you|Hi!/i', { timeout: 45000 });
  await page.waitForSelector('text=I\'d like', { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outDir, 'practice.png'), fullPage: false });
  console.log('saved practice.png');

  await browser.close();
})().catch((err) => {
  console.error(err);
  process.exit(1);
});

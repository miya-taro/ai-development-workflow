const { test, expect } = require('./local-browser.cjs');
const fs = require('node:fs');
const path = require('node:path');

const { cases } = JSON.parse(fs.readFileSync(path.join(__dirname, '../browser-cases.json'), 'utf8'));

for (const item of cases) {
  test(`[${item.id}] ${item.scenario}`, async ({ page }) => {
    if ('viewport' in item.input) {
      await page.setViewportSize({ width: item.input.viewport, height: 720 });
      await page.goto('/');
      await expect(page.locator('body')).toHaveCSS('background-color', item.expected.background);
      const fits = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
      expect(fits).toBe(item.expected.fits);
      return;
    }
    await page.goto('/');
    await page.getByLabel('数量').fill(String(item.input.quantity));
    await page.getByLabel('単価').fill(String(item.input.unit_price));
    await page.getByRole('button', { name: '計算', exact: true }).click();
    await expect(page.locator('#code')).toHaveText(item.expected.code);
    await expect(page.locator('#total')).toHaveText(String(item.expected.total));
  });
}

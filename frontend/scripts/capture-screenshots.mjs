/**
 * Captures documentation screenshots from a running dev stack with seeded demo data.
 * Usage: (from frontend/) node scripts/capture-screenshots.mjs
 */
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';

const base = process.env.APP_URL ?? 'http://localhost:4200';
const outDir = new URL('../../docs/screenshots/', import.meta.url).pathname;
mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch();

async function contextFor(email, password) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  await page.goto(`${base}/login`);
  await page.locator('input[formcontrolname="email"]').fill(email);
  await page.locator('input[formcontrolname="password"]').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForURL((url) => !url.pathname.startsWith('/login') && !url.pathname.startsWith('/register'));
  await page.waitForTimeout(1200);
  return { context, page };
}

async function shot(page, name) {
  await page.waitForTimeout(900);
  await page.screenshot({ path: `${outDir}${name}.png`, fullPage: false });
  console.log('captured', name);
}

// public login page
{
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  await page.goto(`${base}/login`);
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${outDir}login.png` });
  console.log('captured login');
  await context.close();
}

const { context, page } = await contextFor('admin@acme.demo', 'Demo1234!');
await shot(page, 'dashboard');
for (const [label, name] of [
  ['Vehicles', 'vehicles'],
  ['Dispatch Board', 'dispatch'],
  ['Live Tracking', 'tracking'],
  ['Shipments', 'shipments'],
  ['Maintenance', 'maintenance'],
  ['Expenses', 'expenses'],
  ['Fleet Analytics', 'analytics'],
]) {
  await page.locator('aside a', { hasText: label }).first().click();
  await page.waitForTimeout(1200);
  await shot(page, name);
}
await context.close();

const driver = await contextFor('driver@acme.demo', 'Demo1234!');
await driver.page.locator('aside a', { hasText: 'My Trips' }).first().click();
await driver.page.waitForTimeout(1200);
await shot(driver.page, 'driver-portal');
await driver.context.close();

const customer = await contextFor('customer@acme.demo', 'Demo1234!');
await customer.page.locator('aside a', { hasText: 'My Shipments' }).first().click();
await customer.page.waitForTimeout(1200);
await shot(customer.page, 'customer-portal');
await customer.context.close();

await browser.close();

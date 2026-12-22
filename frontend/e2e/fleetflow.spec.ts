import { Page, expect, test } from '@playwright/test';

const stamp = Date.now();
const email = `e2e-${stamp}@example.com`;
const customerName = `E2E Customer ${stamp}`;

async function registerCompany(page: Page): Promise<void> {
  await page.goto('/register');
  await page.locator('input[formcontrolname="company_name"]').fill('E2E Logistics');
  await page.locator('input[formcontrolname="full_name"]').fill('E2E Admin');
  await page.locator('input[formcontrolname="email"]').fill(email);
  await page.locator('input[formcontrolname="password"]').fill('Password123');
  await page.getByRole('button', { name: 'Create workspace' }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
}

async function openNav(page: Page, label: string): Promise<void> {
  await page.locator('aside a', { hasText: label }).first().click();
}

test('register a company, add fleet data and complete a delivery end to end', async ({ page }) => {
  await registerCompany(page);

  // ---- vehicle ----
  await openNav(page, 'Vehicles');
  await expect(page.getByRole('heading', { name: 'Vehicles' })).toBeVisible();
  await page.getByRole('button', { name: /Add vehicle/ }).click();
  const vehicleDialog = page.getByRole('dialog');
  await vehicleDialog.locator('input[formcontrolname="registration_number"]').fill(`E2E-${stamp}`);
  await vehicleDialog.locator('input[formcontrolname="name"]').fill('E2E Truck');
  await vehicleDialog.locator('input[formcontrolname="capacity"]').fill('5000');
  await vehicleDialog.getByRole('button', { name: 'Save vehicle' }).click();
  await expect(page.getByText(`E2E-${stamp}`).first()).toBeVisible();

  // ---- driver ----
  await openNav(page, 'Drivers');
  await page.getByRole('button', { name: /Add driver/ }).click();
  const driverDialog = page.getByRole('dialog');
  await driverDialog.locator('input[formcontrolname="full_name"]').fill('E2E Driver');
  await driverDialog.locator('input[formcontrolname="phone"]').fill('+1-555-0100');
  await driverDialog.locator('input[formcontrolname="license_number"]').fill(`DL-${stamp}`);
  await driverDialog.getByRole('button', { name: 'Save driver' }).click();
  await expect(page.getByText('E2E Driver').first()).toBeVisible();

  // ---- customer ----
  await openNav(page, 'Customers');
  await page.getByRole('button', { name: /Add customer/ }).click();
  const customerDialog = page.getByRole('dialog');
  await customerDialog.locator('input[formcontrolname="name"]').fill(customerName);
  await customerDialog.getByRole('button', { name: 'Save customer' }).click();
  await expect(page.getByText(customerName).first()).toBeVisible();

  // ---- shipment ----
  await openNav(page, 'Shipments');
  await page.getByRole('button', { name: /New shipment/ }).click();
  const shipmentDialog = page.getByRole('dialog');
  await shipmentDialog.locator('select[formcontrolname="customer_id"]').selectOption({ index: 1 });
  await shipmentDialog.locator('input[formcontrolname="pickup_address"]').fill('1 E2E Origin Street');
  await shipmentDialog.locator('input[formcontrolname="delivery_address"]').fill('99 E2E Destination Avenue');
  await shipmentDialog.locator('select[formcontrolname="status"]').selectOption('confirmed');
  await shipmentDialog.getByRole('button', { name: 'Create shipment' }).click();
  await expect(page.getByText('SHP-00001').first()).toBeVisible();

  // ---- plan trip ----
  await openNav(page, 'Trips');
  await page.getByRole('button', { name: /Plan trip/ }).click();
  const tripDialog = page.getByRole('dialog');
  await tripDialog.locator('input[type="checkbox"]').first().check();
  await tripDialog.locator('input[formcontrolname="start_location"]').fill('E2E Origin hub');
  await tripDialog.locator('input[formcontrolname="destination"]').fill('E2E Destination hub');
  await tripDialog.locator('select[formcontrolname="vehicle_id"]').selectOption({ index: 1 });
  await tripDialog.locator('select[formcontrolname="driver_id"]').selectOption({ index: 1 });
  await tripDialog.getByRole('button', { name: 'Create trip' }).click();
  await expect(page.getByText('TRP-00001').first()).toBeVisible();

  // ---- start trip ----
  await page.locator('tbody tr').first().locator('a').click();
  await expect(page.getByRole('heading', { name: 'TRP-00001' })).toBeVisible();
  await page.getByRole('button', { name: /Start trip/ }).click();
  await expect(page.getByText('in progress').first()).toBeVisible();

  // ---- GPS simulator is clearly labeled and produces tracking data ----
  await openNav(page, 'Live Tracking');
  await expect(page.getByText('Development GPS simulator')).toBeVisible();
  await page.locator('form select[formcontrolname="vehicle_id"]').selectOption({ index: 1 });
  await page.getByRole('button', { name: 'Start simulator' }).click();
  await page.waitForTimeout(3000);
  await page.locator('button', { hasText: `E2E-${stamp}` }).first().click();
  await page.getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByText(/points ·/)).not.toContainText('0 points');
  await page.getByRole('button', { name: 'Stop', exact: true }).click();

  // ---- shipment delivery with proof ----
  await openNav(page, 'Shipments');
  await page.locator('tbody tr').first().locator('a').click();
  await page.getByRole('button', { name: 'Mark in transit' }).click();
  await page.getByRole('button', { name: 'Mark out for delivery' }).click();
  await page.getByRole('button', { name: /Capture delivery proof/ }).click();
  const proofDialog = page.getByRole('dialog');
  await proofDialog.locator('input[formcontrolname="receiver_name"]').fill('E2E Receiver');
  const canvas = proofDialog.locator('canvas');
  const box = await canvas.boundingBox();
  if (box) {
    await page.mouse.move(box.x + 30, box.y + 40);
    await page.mouse.down();
    await page.mouse.move(box.x + 90, box.y + 70, { steps: 6 });
    await page.mouse.move(box.x + 140, box.y + 45, { steps: 6 });
    await page.mouse.up();
  }
  await proofDialog.getByRole('button', { name: 'Confirm delivery' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page.getByText('delivered').first()).toBeVisible();

  // ---- complete the trip ----
  await openNav(page, 'Trips');
  await page.locator('tbody tr').first().locator('a').click();
  await page.getByRole('button', { name: /Complete trip/ }).click();
  const completeDialog = page.getByRole('dialog');
  await completeDialog.locator('input[formcontrolname="actual_distance_km"]').fill('42');
  await completeDialog.getByRole('button', { name: 'Complete trip' }).click();
  await expect(page.getByText('completed').first()).toBeVisible();

  // ---- analytics reflect the delivered shipment ----
  await openNav(page, 'Dashboard');
  const completedCard = page.locator('app-stat-card', { hasText: 'Completed Deliveries' });
  await expect(completedCard).not.toContainText('–');
  await expect(completedCard).toContainText('1');
});

test('login with seeded demo credentials shows role filtered navigation', async ({ page }) => {
  await page.goto('/login');
  await page.locator('input[formcontrolname="email"]').fill('admin@acme.demo');
  await page.locator('input[formcontrolname="password"]').fill('Demo1234!');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.locator('aside')).toContainText('Dispatch Board');
  await expect(page.locator('aside')).toContainText('Users');
});

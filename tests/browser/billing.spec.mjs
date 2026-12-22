import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const password = process.env.PILOT_REVIEW_PASSWORD;
if (!password || password.length < 16) throw new Error('Set an ephemeral review password.');

test.beforeEach(async ({ page, baseURL }) => {
  await page.route('**/*', route => new URL(route.request().url()).origin === new URL(baseURL).origin
    ? route.continue() : route.abort());
});

async function login(page, state, viewport) {
  await page.goto('/accounts/login/?next=/billing/');
  await page.getByRole('textbox', { name: 'Work email', exact: true })
    .fill(`billing-${state}-${viewport}@pilot.example.test`);
  await page.locator('input[name="password"]').fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/billing\/$/);
}

async function audit(page) {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(result.violations).toEqual([]);
  for (const width of [320, 390, 640, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
}

test('owner confirms end-of-period cancellation and retains paid access', async ({ page }, info) => {
  await login(page, 'active', info.project.name);
  await page.getByRole('link', { name: 'Stop renewals', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Stop subscription renewals', exact: true })).toBeVisible();
  await expect(page.getByText('Your current paid period ends', { exact: false })).toBeVisible();
  await audit(page);
  await page.setViewportSize(info.project.use.viewport);
  await page.screenshot({ path: `phase6-artifacts/billing-cancel-${info.project.name}.png`, fullPage: true });
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: 'Confirm stop renewals', exact: true }).click();
  await expect(page).toHaveURL(/\/billing\/$/);
  await expect(page.getByText('Subscription access is current.', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Stop renewals', exact: true })).toHaveCount(0);
  await expect(page.getByText('Renewals stop at the end of your paid period:', { exact: false })).toBeVisible();
  await page.reload();
  await expect(page.getByText('Renewals stop at the end of your paid period:', { exact: false })).toBeVisible();
  await audit(page);
});

test('uncertain cancellation shows a review state and cannot be resubmitted', async ({ page }, info) => {
  await login(page, 'uncertain', info.project.name);
  await expect(page.getByText('Cancellation needs verification.', { exact: false })).toBeVisible();
  await page.goto('/billing/cancel/');
  await expect(page.getByText('Your cancellation needs verification.', { exact: false })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirm stop renewals', exact: true })).toHaveCount(0);
  await audit(page);
});

test('owner opts into one free Pro trial', async ({ page }, info) => {
  await login(page, 'eligible', info.project.name);
  const custom = page.locator('a[href="/dashboard/custom/"]');
  if (process.env.REVIEW_PLAN_LIMITS === '1') {
    await expect(custom).toHaveCount(0);
    expect((await page.request.get('/dashboard/custom/')).status()).toBe(403);
  }
  await page.getByRole('link', { name: 'Review Pro' }).click();
  await page.getByRole('button', { name: 'Start 14-day free trial' }).click();
  await expect(page.getByText('Pro trial active')).toBeVisible();
  if (process.env.REVIEW_PLAN_LIMITS === '1') {
    await expect(custom.first()).toBeAttached();
    expect((await page.request.get('/dashboard/custom/')).status()).toBe(200);
  }
  await page.reload();
  await expect(page.getByRole('button', { name: /Start 14-day/ })).toHaveCount(0);
  await audit(page);
});

test('expired trial requires explicit simulated consent', async ({ page }, info) => {
  await login(page, 'expired', info.project.name);
  await page.getByRole('link', { name: 'Review trial options' }).click();
  const confirm = page.getByRole('button', { name: 'Confirm simulated Pro' });
  const consent = page.getByRole('checkbox', { name: /I confirm Pro at ₹299/ });
  await expect(consent).not.toBeChecked();
  await confirm.click();
  await expect(consent).toHaveJSProperty('required', true);
  await expect(page.getByText(/No bill was created/)).toBeVisible();
  await audit(page);
  await consent.check();
  await confirm.click();
  await expect(page.getByText(/Simulated Pro access until/)).toBeVisible();
  await expect(confirm).toHaveCount(0);
});

test('owner keeps Basic after expiry without accepting paid terms', async ({ page }, info) => {
  await login(page, 'decline', info.project.name);
  await page.getByRole('link', { name: 'Review trial options' }).click();
  await page.getByRole('button', { name: 'Keep free Basic' }).click();
  await expect(page.getByText(/You chose to keep Basic/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Confirm simulated/ })).toHaveCount(0);
});

for (const [state, status, balance] of [
  ['grace', 'Due', '₹299.00'],
  ['overdue', 'Overdue', '₹299.00'],
  ['recovered', 'Paid', '₹0.00'],
]) {
  test(`postpaid dashboard shows ${state} and billing history`, async ({ page }, info) => {
    await login(page, state, info.project.name);
    const history = page.getByRole('region', { name: 'Billing history' });
    await expect(history.getByText(status, { exact: true })).toBeVisible();
    await expect(history.getByText(balance, { exact: true }).first()).toBeVisible();
    await expect(history.getByText('Simulated Pro bill')).toBeVisible();
    if (state === 'grace') await expect(history.getByRole('status')).toContainText('Payment reminder');
    if (state === 'recovered') await expect(history.getByText('Simulated payment verified')).toBeVisible();
    await audit(page);
  });
}

test('platform billing totals reconcile with workspace bills', async ({ page, context }, info) => {
  await login(page, 'overdue', info.project.name);
  const history = page.getByRole('region', { name: 'Billing history' });
  await expect(history.getByText('Overdue', { exact: true })).toBeVisible();
  await expect(history.getByText('₹299.00', { exact: true }).first()).toBeVisible();
  await context.clearCookies();

  await page.goto('/admin-portal/login/');
  await page.locator('input[name="login"]').fill('billing-platform-admin@pilot.example.test');
  await page.locator('input[name="password"]').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.goto('/admin/');
  const billing = page.getByRole('region', { name: 'Simulated postpaid billing' });
  await expect(billing.getByText(/1,?794\.00/)).toBeVisible();
  await expect(billing.getByText(/598\.00/)).toBeVisible();
  await expect(billing.getByText(/1,?196\.00/)).toBeVisible();
  await billing.getByRole('link', { name: 'Review simulated bills' }).click();
  await expect(page.getByText(`billing-overdue-${info.project.name}`, { exact: true })).toBeVisible();
});

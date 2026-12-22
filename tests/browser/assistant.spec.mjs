import { expect, test } from '@playwright/test';

test('mobile assistant reports and shortcuts work', async ({ page }, info) => {
  test.skip(info.project.name !== 'mobile', 'Mobile workspace journey');
  await page.goto('/accounts/login/?next=/dashboard/assistant/');
  await page.getByRole('textbox', { name: 'Work email', exact: true }).fill('owner-a@pilot.example.test');
  await page.locator('input[name="password"]').fill(process.env.PILOT_REVIEW_PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Business assistant', exact: true })).toBeVisible();
  await page.getByRole('textbox', { name: 'Ask about your business' }).fill('What is my outstanding balance?');
  await page.getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page.getByText(/Outstanding invoice balance:/)).toBeVisible();
  await page.getByRole('link', { name: 'Check stock', exact: true }).click();
  await expect(page).toHaveURL(/\/inventory\/$/);
  await page.goto('/dashboard/assistant/');
  await page.getByRole('link', { name: 'Counter sale', exact: true }).click();
  await expect(page).toHaveURL(/\/invoices\/quick-sale\/$/);
});

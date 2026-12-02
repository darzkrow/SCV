import { test, expect } from '@playwright/test';

async function login(page, username = 'superadmin', password = 'SuperAdmin123!') {
  await page.goto('/login');
  await page.fill('#nombre-de-usuario', username);
  await page.fill('#contraseña', password);
  // Click and wait for navigation
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

test.describe('Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  test('should display dashboard with stats', async ({ page }) => {
    await expect(page.locator('h1, h2')).toContainText(/Dashboard|Panel/);
  });

  test('should navigate to sedes page', async ({ page }) => {
    // Click on sedes link in sidebar
    await page.click('a[href="/sedes"], a:has-text("Sedes"), button:has-text("Sedes")');
    await expect(page).toHaveURL(/\/sedes/);
    await expect(page.locator('h2, h1')).toContainText('Gestión de Sedes');
  });

  test('should navigate to organization page (superadmin)', async ({ page }) => {
    await page.click('a[href="/organizacion"], a:has-text("Organización"), button:has-text("Organización")');
    await expect(page).toHaveURL(/\/organizacion/);
    await expect(page.locator('h2, h1')).toContainText('Organización');
  });
});
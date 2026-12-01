import { test, expect } from '@playwright/test';

const USERS = {
  superadmin: { username: 'superadmin', password: 'SuperAdmin123!', role: 'Super Admin' },
  recepcion: { username: 'recepcion_cen', password: 'Recepcion123!', role: 'Recepción' },
  seguridad: { username: 'seguridad_cen', password: 'Seguridad123!', role: 'Seguridad' },
  auditor: { username: 'auditor_cen', password: 'Auditor123!', role: 'Auditor Local' },
  anfitrion: { username: 'anfitrion_cen', password: 'Anfitrion123!', role: 'Anfitrión' },
};

async function login(page, username = 'superadmin', password = 'SuperAdmin123!') {
  await page.goto('/login');
  await page.fill('#nombre-de-usuario', username);
  await page.fill('#contraseña', password);
  // Submit form by clicking the submit button
  await page.click('button[type="submit"]');
  // Wait for navigation to dashboard
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

test.describe('Login', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
  });

  test('should display login page', async ({ page }) => {
    await expect(page.locator('h1')).toContainText('SCGV');
    await expect(page.locator('#nombre-de-usuario')).toBeVisible();
    await expect(page.locator('#contraseña')).toBeVisible();
    await expect(page.locator('button[type="submit"]')).toContainText('Iniciar Sesión');
  });

  test('should show error with invalid credentials', async ({ page }) => {
    await page.fill('#nombre-de-usuario', 'invalid');
    await page.fill('#contraseña', 'invalid');
    await page.click('button[type="submit"]');
    await expect(page.locator('.text-danger, [style*="color: var(--color-danger)"]')).toBeVisible();
  });

  for (const [key, user] of Object.entries(USERS)) {
    test(`should login as ${user.role} (${user.username})`, async ({ page }) => {
      await login(page, user.username, user.password);
      // Check that user is logged in (URL changed to dashboard)
      await expect(page).toHaveURL(/\/dashboard/);
    });
  }
});
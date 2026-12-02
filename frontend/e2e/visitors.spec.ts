import { test, expect } from '@playwright/test';

async function login(page, username = 'recepcion_cen', password = 'Recepcion123!') {
  await page.goto('/login');
  await page.fill('#nombre-de-usuario', username);
  await page.fill('#contraseña', password);
  // Click and wait for navigation
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

test.describe('Visitors / Recepción', () => {
  test.beforeEach(async ({ page }) => {
    await login(page, 'recepcion_cen', 'Recepcion123!');
  });

  test('should navigate to visitors page', async ({ page }) => {
    await page.click('a[href="/visitantes"], a:has-text("Visitantes"), a:has-text("Recepción")');
    await expect(page).toHaveURL(/\/visitantes/);
  });

  test('should display visitor list', async ({ page }) => {
    await page.goto('/visitantes');
    await expect(page.locator('table, [role="table"], .data-table')).toBeVisible();
  });

  test('should create pre-registro', async ({ page }) => {
    await page.goto('/visitantes');
    
    // Click pre-registro button
    await page.click('button:has-text("Pre-registro"), button:has-text("Nueva Visita")');
    
    // Wait for modal/form
    await expect(page.locator('[role="dialog"], .modal, form')).toBeVisible();
    
    // Fill pre-registro form
    await page.fill('input[name="dni"], input[name="tipo_documento"]', 'V-12345678');
    await page.fill('input[name="nombre_completo"]', 'Juan Pérez Test');
    await page.fill('input[name="telefono_e164"]', '+584121234567');
    await page.fill('input[name="anfitrion_nombre"]', 'María González');
    await page.fill('input[name="fecha_cita"]', '2025-12-31');
    await page.fill('input[name="hora_cita_estimada"]', '10:00');
    await page.selectOption('select[name="tipo_ingreso"]', 'VISITA');
    await page.check('input[name="consentimiento_datos"]');
    
    await page.click('button[type="submit"]:has-text("Registrar"), button:has-text("Pre-registrar")');
    
    // Verify success
    await expect(page.locator('text=Juan Pérez Test')).toBeVisible();
  });
});
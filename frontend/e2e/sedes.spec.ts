import { test, expect } from '@playwright/test';

async function login(page, username = 'superadmin', password = 'SuperAdmin123!') {
  await page.goto('/login');
  await page.fill('#nombre-de-usuario', username);
  await page.fill('#contraseña', password);
  // Click and wait for navigation
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

async function goToSedes(page) {
  await page.click('a[href="/sedes"], a:has-text("Sedes")');
  await expect(page).toHaveURL(/\/sedes/);
  await expect(page.locator('h2')).toContainText('Gestión de Sedes');
}

test.describe('Sedes CRUD', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
    await goToSedes(page);
  });

  test('should display sedes table', async ({ page }) => {
    // Wait for table to load
    await expect(page.locator('table, [role="table"], .data-table')).toBeVisible();
  });

  test('should create new sede', async ({ page }) => {
    // Click "Nueva Sede" button
    await page.click('button:has-text("Nueva Sede")');
    
    // Wait for modal
    await expect(page.locator('[role="dialog"], .modal')).toBeVisible();
    await expect(page.locator('h3, h2')).toContainText('Nueva Sede');

    // Fill form
    const testCode = `TEST${Date.now().toString().slice(-4)}`;
    await page.fill('input[name="codigo"]', testCode);
    await page.fill('input[name="nombre"]', 'Sede de Prueba Playwright');
    await page.fill('input[name="direccion"]', 'Calle Test 123');
    await page.fill('input[name="ciudad"]', 'Caracas');
    await page.fill('input[name="estado"]', 'Distrito Capital');
    await page.selectOption('select[name="timezone"]', 'America/Caracas');

    // Submit
    await page.click('button[type="submit"]:has-text("Crear Sede")');

    // Verify success - modal closes and new row appears
    await expect(page.locator('[role="dialog"], .modal')).not.toBeVisible();
    await expect(page.locator(`text=${testCode}`)).toBeVisible();
    await expect(page.locator('text=Sede de Prueba Playwright')).toBeVisible();
  });

  test('should edit existing sede', async ({ page }) => {
    // First create a sede to edit
    await page.click('button:has-text("Nueva Sede")');
    const testCode = `EDIT${Date.now().toString().slice(-4)}`;
    await page.fill('input[name="codigo"]', testCode);
    await page.fill('input[name="nombre"]', 'Sede Para Editar');
    await page.fill('input[name="ciudad"]', 'Maracaibo');
    await page.fill('input[name="estado"]', 'Zulia');
    await page.click('button[type="submit"]:has-text("Crear Sede")');
    await expect(page.locator(`text=${testCode}`)).toBeVisible();

    // Click edit button for this sede
    await page.click(`tr:has-text("${testCode}") button:has-text("Editar"), tr:has-text("${testCode}") button[aria-label*="Editar"], tr:has-text("${testCode}") [data-testid="edit"]`);
    
    await expect(page.locator('[role="dialog"], .modal')).toBeVisible();
    await expect(page.locator('h3, h2')).toContainText('Editar Sede');

    // Edit the nombre
    await page.fill('input[name="nombre"]', 'Sede Editada Playwright');
    await page.click('button[type="submit"]:has-text("Actualizar Sede")');

    // Verify update
    await expect(page.locator('[role="dialog"], .modal')).not.toBeVisible();
    await expect(page.locator('text=Sede Editada Playwright')).toBeVisible();
  });

  test('should delete sede', async ({ page }) => {
    // First create a sede to delete
    await page.click('button:has-text("Nueva Sede")');
    const testCode = `DEL${Date.now().toString().slice(-4)}`;
    await page.fill('input[name="codigo"]', testCode);
    await page.fill('input[name="nombre"]', 'Sede Para Borrar');
    await page.fill('input[name="ciudad"]', 'Valencia');
    await page.fill('input[name="estado"]', 'Carabobo');
    await page.click('button[type="submit"]:has-text("Crear Sede")');
    await expect(page.locator(`text=${testCode}`)).toBeVisible();

    // Click delete button
    await page.click(`tr:has-text("${testCode}") button:has-text("Eliminar"), tr:has-text("${testCode}") button[aria-label*="Eliminar"], tr:has-text("${testCode}") [data-testid="delete"]`);
    
    // Confirm deletion in modal
    await expect(page.locator('[role="dialog"], .modal')).toBeVisible();
    await expect(page.locator('text=Confirmar Eliminación')).toBeVisible();
    await page.click('button:has-text("Eliminar"):not([variant="secondary"])');

    // Verify deletion
    await expect(page.locator('[role="dialog"], .modal')).not.toBeVisible();
    await expect(page.locator(`text=${testCode}`)).not.toBeVisible();
  });

  test('should search sedes', async ({ page }) => {
    // Search for existing sede
    await page.fill('input[placeholder*="Buscar"], input[type="search"]', 'Central');
    await expect(page.locator('text=Planta Central')).toBeVisible();
  });

  test('should filter by estado', async ({ page }) => {
    // Check that badge shows Activa/Inactiva
    await expect(page.locator('.badge, [class*="badge"], [data-testid="estado"]')).toBeVisible();
  });
});
import { test, expect } from '@playwright/test';

test.use({ baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:5173' });

async function loginAsSuperAdmin(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.locator('input[type="text"], input#nombre-de-usuario').first().fill('superadmin');
  await page.locator('input[type="password"]').first().fill('SuperAdmin123!');
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

async function navigateSidebar(page: import('@playwright/test').Page, href: string, groupName?: string) {
  const link = page.locator(`aside a[href="${href}"], nav a[href="${href}"]`).first();
  if (!(await link.isVisible()) && groupName) {
    await page.locator(`button:has-text("${groupName}")`).first().click();
  }
  await link.click();
}

test.describe('Flujos Principales del Frontend (HIDROVEN)', () => {
  test('1. Login, Dashboard KPIs y Cambio de Tema en vivo', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await expect(page.getByText('Resumen Operativo del Día (Caché Redis)')).toBeVisible({ timeout: 10000 });

    const themeBtn = page.locator('button[title*="Apariencia" i], button:has-text("Apariencia")').first();
    if (await themeBtn.isVisible()) {
      await themeBtn.click();
      await page.locator('button:has-text("Oscuro")').click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await page.locator('button:has-text("Guardar")').click();
      await page.reload();
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await loginAsSuperAdmin(page);
      await page.locator('button[title*="Apariencia" i], button:has-text("Apariencia")').first().click();
      await page.locator('button:has-text("Claro")').click();
      await page.locator('button:has-text("Guardar")').click();
    }
  });

  test('2. Organización HIDROVEN carga datos reales sin campos en blanco', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await navigateSidebar(page, '/organizacion', 'Estructura');
    await expect(page.getByText('HIDROVEN', { exact: true }).first()).toBeVisible({ timeout: 10000 });
    const nombreCorto = page.locator('input').first();
    await expect(nombreCorto).not.toHaveValue('');
  });

  test('3. Configuración: Matriz (Áreas/Oficinas) y Alerta de Estadía (Apagar/Activar)', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await navigateSidebar(page, '/configuracion', 'Estructura');

    await page.locator('button:has-text("Áreas y Oficinas")').click();
    await expect(page.getByText('Áreas Funcionales (Catálogo Orgánico)')).toBeVisible({ timeout: 8000 });
    await expect(page.getByText('RRHH').first()).toBeVisible();

    await page.locator('button:has-text("Alerta de Estadía")').click();
    await expect(page.getByText(/Control de Alerta de Estadía/)).toBeVisible({ timeout: 8000 });

    const toggleBtn = page.locator('button:has-text("Apagar Alerta de Estadía"), button:has-text("Activar Alerta de Estadía")').first();
    const initialText = await toggleBtn.innerText();
    await toggleBtn.click();
    if (initialText.includes('Apagar')) {
      await expect(page.getByText('APAGADA').first()).toBeVisible({ timeout: 8000 });
      await page.locator('button:has-text("Activar Alerta de Estadía")').click();
      await expect(page.getByText('ACTIVA').first()).toBeVisible({ timeout: 8000 });
    } else {
      await expect(page.getByText('ACTIVA').first()).toBeVisible({ timeout: 8000 });
    }
  });

  test('4. Pre-registro en cascada (Estado -> Sede -> SedeUnidad)', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await page.click('a[href="/pre-registro"]');
    await expect(page.getByText('Ubicación Física (Estado → Sede) y Oficina Destino')).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('Oficina / Unidad Funcional (SedeUnidad)')).toBeVisible();
  });

  test('5. Estacionamiento con múltiples Sub-estacionamientos y flujo completo de Croquis', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await navigateSidebar(page, '/estacionamiento', 'Seguridad');
    await expect(page.getByText(/Sub-estacionamientos/)).toBeVisible({ timeout: 10000 });

    // Verificar múltiples sub-estacionamientos existentes y cambiar entre ellos
    await page.locator('button:has-text("Sótano 1")').click();
    await expect(page.locator('svg').first()).toBeVisible();
    await page.locator('button:has-text("Patio del Frente")').click();
    await expect(page.getByText('PF-01').first()).toBeVisible({ timeout: 8000 });
    await page.locator('button:has-text("Anexo Norte")').click();
    await expect(page.getByText('AN-01').first()).toBeVisible({ timeout: 8000 });

    // Crear nuevo sub-estacionamiento desde el modal
    await page.locator('button:has-text("Nuevo Sub-estacionamiento")').click();
    await page.locator('input[placeholder*="Sótano 2" i]').fill('Torre Ejecutiva');
    await page.locator('button:has-text("Crear Sub-estacionamiento")').click();
    await expect(page.locator('button:has-text("Torre Ejecutiva")')).toBeVisible({ timeout: 8000 });

    // Cambiar a Modo Editor / Calco
    await page.locator('button:has-text("Modo Editor / Calco")').click();
    await expect(page.locator('button:has-text("Modo Operación")')).toBeVisible();

    // Eliminar el sub-estacionamiento de prueba con SweetAlert2
    await page.locator('button[title="Eliminar sub-estacionamiento"]').last().click();
    await page.locator('button.swal2-confirm:has-text("Sí, eliminar")').click();
    await expect(page.locator('button:has-text("Torre Ejecutiva")')).toHaveCount(0, { timeout: 8000 });
  });

  test('6. Libro de Novedades: Ver Detalle del Asiento e Imprimir PDF del Asiento', async ({ page }) => {
    await loginAsSuperAdmin(page);
    await navigateSidebar(page, '/novedades', 'Seguridad');
    await expect(page.getByText('Libro de Novedades').first()).toBeVisible({ timeout: 10000 });

    const detailBtn = page.locator('button[title="Ver detalles del asiento"]').first();
    await expect(detailBtn).toBeVisible({ timeout: 10000 });
    await detailBtn.click();
    await expect(page.getByText(/Detalle del Asiento #/)).toBeVisible();
    await expect(page.getByText('Vigilante en Ronda / Reporta')).toBeVisible();

    const [download] = await Promise.all([
      page.waitForEvent('download', { timeout: 15000 }),
      page.locator('button:has-text("Imprimir PDF del Asiento")').click(),
    ]);
    expect(download.suggestedFilename()).toContain('asiento_');
    expect(download.suggestedFilename()).toContain('.pdf');
  });
});

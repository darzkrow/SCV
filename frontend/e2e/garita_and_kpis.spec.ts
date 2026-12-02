import { test, expect } from '@playwright/test';

test.use({ baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:5173' });

const TEST_USER = process.env.E2E_USER || 'superadmin';
const TEST_PASS = process.env.E2E_PASS || 'SuperAdmin123!';

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.locator('input[type="text"], input#nombre-de-usuario').first().fill(TEST_USER);
  await page.locator('input[type="password"]').first().fill(TEST_PASS);
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 15000 });
}

test.describe('Dashboard KPIs & Garita Offline-First E2E', () => {
  test('muestra KPIs segmentados en Dashboard y opera Garita en modo Offline + Sync', async ({ page, context }) => {
    await login(page);

    // 1. Verificar bloque de KPIs cacheados en Redis + Alcance en Dashboard
    await expect(page.getByText('Resumen Operativo del Día (Caché Redis)')).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/Alcance:/)).toBeVisible();

    // 2. Navegar a Garita Rápida (/garita) vía Sidebar SPA
    await page.click('a[href="/garita"]');
    await expect(page).toHaveURL(/\/garita/);
    await expect(page.getByText('Garita Rápida Offline-First (10s / 3-5s)')).toBeVisible({ timeout: 10000 });

    // 3. Simular corte de red (100% Offline-First)
    await context.setOffline(true);
    await expect(page.getByText('MODO OFFLINE')).toBeVisible({ timeout: 5000 });

    // 4. Flujo de entrada en 10s (Contingencia offline en IndexedDB)
    const cedulaTest = `77${Math.floor(100000 + Math.random() * 899999)}`;
    const scanInput = page.getByPlaceholder(/Escanear QR \/ Cédula/i);
    await scanInput.fill(cedulaTest);
    await scanInput.press('Enter');

    await expect(page.getByText(/CONTINGENCIA/i)).toBeVisible({ timeout: 5000 });
    await page.locator('input').nth(2).fill('Visitante E2E Offline');
    await page.getByRole('button', { name: /Confirmar Entrada/i }).click();

    await expect(page.getByText(/1 en Outbox/i)).toBeVisible({ timeout: 5000 });

    // 5. Recuperar red y sincronizar Outbox
    await context.setOffline(false);
    await expect(page.getByText('ONLINE')).toBeVisible({ timeout: 10000 });
    await page.getByRole('button', { name: /Sync Now/i }).click();
    await expect(page.getByText(/Sincronizados:/i)).toBeVisible({ timeout: 10000 });
  });
});

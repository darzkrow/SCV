/**
 * Service Worker Registration for PWA
 * Registers the Workbox-generated service worker for offline caching
 */

type SWRegistration = ServiceWorkerRegistration | null;

let swRegistration: SWRegistration = null;

export async function registerSW(): Promise<SWRegistration> {
  if (typeof window === 'undefined' || !('serviceWorker' in navigator)) {
    console.log('[PWA] Service Worker not supported in this environment');
    return null;
  }

  // En modo desarrollo local de Vite dev server, sw.js no está construido en memoria
  // para evitar problemas de colisión de MIME type y caché agresiva con Vite HMR.
  // En producción (preview / build / docker) se registra automáticamente.
  if (import.meta.env.DEV) {
    // Limpiar cualquier Service Worker previo en desarrollo para evitar errores de MIME y caché fantasma
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.getRegistrations().then((registrations) => {
        for (const reg of registrations) {
          reg.unregister();
        }
      });
    }
    return null;
  }

  try {
    // Wait for the page to load completely before registering
    if (document.readyState === 'complete') {
      return await doRegister();
    } else {
      return await new Promise((resolve) => {
        window.addEventListener('load', async () => {
          const reg = await doRegister();
          resolve(reg);
        });
      });
    }
  } catch (error) {
    console.error('[PWA] Service Worker registration failed:', error);
    return null;
  }
}

async function doRegister(): Promise<SWRegistration> {
  try {
    const registration = await navigator.serviceWorker.register('/sw.js', {
      scope: '/',
    });

    swRegistration = registration;

    console.log('[PWA] Service Worker registered successfully:', registration.scope);

    // Handle updates
    registration.addEventListener('updatefound', () => {
      const newWorker = registration.installing;
      if (newWorker) {
        newWorker.addEventListener('statechange', () => {
          if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
            // New version available, notify user
            console.log('[PWA] New version available!');
            dispatchCustomEvent('sw-update-available');
          }
        });
      }
    });

    // Listen for controller change (new SW took control)
    let refreshing = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (refreshing) return;
      refreshing = true;
      console.log('[PWA] Controller changed, reloading...');
      window.location.reload();
    });

    // Check if we're already controlled
    if (navigator.serviceWorker.controller) {
      console.log('[PWA] Already controlled by Service Worker');
    }

    return registration;
  } catch (error) {
    console.error('[PWA] Service Worker registration failed:', error);
    return null;
  }
}

export function unregisterSW(): Promise<boolean> {
  if (swRegistration) {
    return swRegistration.unregister();
  }
  if ('serviceWorker' in navigator) {
    return navigator.serviceWorker.getRegistrations().then((registrations) => {
      return Promise.all(registrations.map((reg) => reg.unregister())).then(
        (results) => results.some((r) => r)
      );
    });
  }
  return Promise.resolve(false);
}

export function getSWRegistration(): SWRegistration {
  return swRegistration;
}

export async function checkForUpdate(): Promise<boolean> {
  if (swRegistration) {
    await swRegistration.update();
    return swRegistration.waiting !== null;
  }
  return false;
}

export function skipWaiting(): void {
  if (swRegistration?.waiting) {
    swRegistration.waiting.postMessage({ type: 'SKIP_WAITING' });
  }
}

function dispatchCustomEvent(eventName: string, detail?: unknown): void {
  window.dispatchEvent(new CustomEvent(eventName, { detail }));
}

// Auto-register on import if in browser environment
if (typeof window !== 'undefined') {
  registerSW().catch(console.error);
}
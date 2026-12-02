import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';
import { registerSW } from './registerServiceWorker';
import { initOfflineSync } from './api/offlineClient';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

// Initialize offline sync & PWA
if (typeof window !== 'undefined') {
  // Register Service Worker for PWA
  registerSW().catch(console.error);
  
  // Initialize offline sync (periodic + on-reconnect)
  initOfflineSync(60000);
}

(function bootTheme() {
  try {
    const raw = localStorage.getItem('scv_theme_last');
    if (!raw) return;
    const cfg = JSON.parse(raw);
    const isDark =
      cfg.mode === 'dark' ||
      (cfg.mode === 'system' &&
        typeof window.matchMedia === 'function' &&
        window.matchMedia('(prefers-color-scheme: dark)').matches);
    const r = document.documentElement;
    r.setAttribute('data-theme', isDark ? 'dark' : 'light');
    r.setAttribute('data-density', cfg.density === 'compact' ? 'compact' : 'spacious');
    if (isDark) r.classList.add('dark');
    r.style.setProperty('--color-surface', isDark ? '#0f172a' : '#f8fafc');
    r.style.setProperty('--color-surface-card', isDark ? '#1a2336' : '#ffffff');
    r.style.setProperty('--color-text-primary', isDark ? '#f1f5f9' : '#0f172a');
    if (typeof cfg.primary_color === 'string' && /^#[0-9a-fA-F]{6}$/.test(cfg.primary_color)) {
      r.style.setProperty('--color-primary', cfg.primary_color);
    }
  } catch {
    // Ignore malformed persisted theme config
  }
})();

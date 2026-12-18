// ==========================================================================
// NoteBridge Theme System - light/dark mode
// ==========================================================================

(function() {
  'use strict';

  // ========================================================================
  // Initialize Theme from Storage
  // ========================================================================
  function initTheme() {
    const storedTheme = localStorage.getItem('nb-theme');
    applyTheme(storedTheme === 'dark' ? 'dark' : 'light');

  }

  // ========================================================================
  // Apply Theme (light/dark)
  // ========================================================================
  function applyTheme(themeMode) {
    if (themeMode === 'dark') {
      document.documentElement.setAttribute('data-bs-theme', 'dark');
      document.documentElement.setAttribute('data-theme', 'dark');
      document.body.classList.remove('light');
      document.body.classList.add('dark');
    } else {
      document.documentElement.setAttribute('data-bs-theme', 'light');
      document.documentElement.setAttribute('data-theme', 'light');
      document.body.classList.remove('dark');
      document.body.classList.add('light');
    }

    // Save preference
    localStorage.setItem('nb-theme', themeMode);

    // Dispatch event for other components
    window.dispatchEvent(new CustomEvent('themeChanged', { detail: { theme: themeMode } }));
  }

  // ========================================================================
  // Public API
  // ========================================================================
  window.NoteBridgeTheme = {
    initTheme,
    applyTheme
  };

  // Initialize on DOMContentLoaded
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTheme);
  } else {
    initTheme();
  }

})();
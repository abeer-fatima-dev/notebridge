// ==========================================================================
// NoteBridge Navbar JavaScript
// Handles: mobile offcanvas, theme toggle, user menu
// ==========================================================================

(function() {
  'use strict';

  // ========================================================================
  // Initialize on DOM Ready
  // ========================================================================
  function initNavbar() {
    initThemeToggle();
    initMobileOffcanvas();
    initGlobalSearch();
    initFlashMessages();
  }

  function initFlashMessages() {
    document.querySelectorAll('.alert[data-auto-dismiss]').forEach(alert => {
      const delay = Number(alert.dataset.autoDismiss) || 5000;
      window.setTimeout(function() {
        if (alert.isConnected) {
          bootstrap.Alert.getOrCreateInstance(alert).close();
        }
      }, delay);
    });
  }

  // ========================================================================
  // Theme Toggle (Light/Dark)
  // ========================================================================
  function initThemeToggle() {
    const themeToggleButtons = document.querySelectorAll('.theme-toggle-btn');
    themeToggleButtons.forEach(themeToggleBtn => {
      themeToggleBtn.addEventListener('click', function() {
        const html = document.documentElement;
        const currentTheme = html.getAttribute('data-bs-theme') || 'light';
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';

        html.setAttribute('data-bs-theme', newTheme);
        html.setAttribute('data-theme', newTheme);
        document.body.classList.remove('light', 'dark');
        document.body.classList.add(newTheme);
        localStorage.setItem('nb-theme', newTheme);

        window.dispatchEvent(new CustomEvent('themeChanged', { detail: { theme: newTheme } }));
      });
    });
  }

  // ========================================================================
  // Mobile Offcanvas
  // ========================================================================
  function initMobileOffcanvas() {
    const mobileSidebar = document.getElementById('mobileSidebar');
    const sidebarOverlay = document.getElementById('sidebar-overlay');
    const navbarToggler = document.querySelector('.navbar-toggler');

    if (mobileSidebar && navbarToggler) {
      // Close offcanvas when clicking overlay
      if (sidebarOverlay) {
        sidebarOverlay.addEventListener('click', function() {
          const offcanvas = bootstrap.Offcanvas.getInstance(mobileSidebar);
          if (offcanvas) offcanvas.hide();
        });
      }

      // Handle escape key
      document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
          const offcanvas = bootstrap.Offcanvas.getInstance(mobileSidebar);
          if (offcanvas) offcanvas.hide();
        }
      });

      // Add overlay when offcanvas shows
      mobileSidebar.addEventListener('show.bs.offcanvas', function() {
        if (sidebarOverlay) {
          sidebarOverlay.classList.add('visible');
        }
      });

      mobileSidebar.addEventListener('hide.bs.offcanvas', function() {
        if (sidebarOverlay) {
          sidebarOverlay.classList.remove('visible');
        }
      });
    }
  }

  // ========================================================================
  // Global Search Enhancement
  // ========================================================================
  function initGlobalSearch() {
    const forms = document.querySelectorAll('.global-search form');
    if (!forms.length) return;

    forms.forEach(form => {
      const searchInput = form.querySelector('.search-input');
      const suggestions = form.querySelector('.search-suggestions');
      if (!searchInput || !suggestions) return;

      let debounceTimer;
      let latestRequest = 0;

      function closeSuggestions() {
        suggestions.hidden = true;
        searchInput.setAttribute('aria-expanded', 'false');
      }

      function showMessage(message) {
        suggestions.replaceChildren();
        const item = document.createElement('div');
        item.className = 'search-suggestions-empty';
        item.textContent = message;
        suggestions.appendChild(item);
        suggestions.hidden = false;
        searchInput.setAttribute('aria-expanded', 'true');
      }

      function renderSuggestions(items, query) {
        suggestions.replaceChildren();
        if (!items.length) {
          showMessage('No matches yet. Press Enter to search all documents.');
          return;
        }

        items.forEach(item => {
          const link = document.createElement('a');
          link.className = 'search-suggestion-item';
          link.setAttribute('role', 'option');
          link.href = item.url;

          const details = document.createElement('span');
          details.className = 'search-suggestion-details';
          const filename = document.createElement('strong');
          filename.textContent = item.filename;
          const meta = document.createElement('small');
          meta.textContent = item.subject;
          details.append(filename, meta);

          const snippet = document.createElement('span');
          snippet.className = 'search-suggestion-snippet';
          snippet.textContent = item.snippet;
          link.append(details, snippet);
          suggestions.appendChild(link);
        });

        const allResults = document.createElement('a');
        allResults.className = 'search-suggestions-all';
        allResults.href = `${form.action}?q=${encodeURIComponent(query)}`;
        allResults.textContent = `View all results for “${query}”`;
        suggestions.appendChild(allResults);
        suggestions.hidden = false;
        searchInput.setAttribute('aria-expanded', 'true');
      }

      searchInput.addEventListener('input', function() {
        window.clearTimeout(debounceTimer);
        const query = this.value.trim();
        const requestId = ++latestRequest;
        if (query.length < 2) {
          closeSuggestions();
          return;
        }

        debounceTimer = window.setTimeout(async function() {
          const url = new URL(form.dataset.suggestionsUrl, window.location.origin);
          url.searchParams.set('q', query);
          try {
            const response = await fetch(url, { headers: { Accept: 'application/json' } });
            if (!response.ok) throw new Error(`Search suggestions failed (${response.status})`);
            const data = await response.json();
            if (requestId === latestRequest && searchInput.value.trim() === query) {
              renderSuggestions(data.suggestions, query);
            }
          } catch (error) {
            if (requestId === latestRequest) {
              console.error(error);
              showMessage('Suggestions are unavailable. Press Enter to search.');
            }
          }
        }, 220);
      });

      searchInput.addEventListener('keydown', function(event) {
        if (event.key === 'Escape') {
          closeSuggestions();
          return;
        }
        if (event.key === 'ArrowDown' && !suggestions.hidden) {
          const firstSuggestion = suggestions.querySelector('.search-suggestion-item');
          if (firstSuggestion) {
            event.preventDefault();
            firstSuggestion.focus();
          }
        }
      });

      suggestions.addEventListener('keydown', function(event) {
        const links = Array.from(suggestions.querySelectorAll('a'));
        const currentIndex = links.indexOf(document.activeElement);
        if (event.key === 'ArrowDown' && currentIndex < links.length - 1) {
          event.preventDefault();
          links[currentIndex + 1].focus();
        } else if (event.key === 'ArrowUp') {
          event.preventDefault();
          if (currentIndex <= 0) searchInput.focus();
          else links[currentIndex - 1].focus();
        } else if (event.key === 'Escape') {
          closeSuggestions();
          searchInput.focus();
        }
      });
    });

    // Add keyboard shortcut (Cmd/Ctrl + K)
    document.addEventListener('keydown', function(event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        const searchInput = document.querySelector('.global-search .search-input');
        if (!searchInput) return;
        event.preventDefault();
        searchInput.focus();
      }
    });

    document.addEventListener('click', function(event) {
      document.querySelectorAll('.search-suggestions').forEach(suggestions => {
        if (!suggestions.parentElement.contains(event.target)) {
          suggestions.hidden = true;
          const input = suggestions.parentElement.querySelector('.search-input');
          if (input) input.setAttribute('aria-expanded', 'false');
        }
      });
    });
  }

  // ========================================================================
  // Public API
  // ========================================================================
  window.NoteBridgeNavbar = {
    initNavbar
  };

  // Initialize
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initNavbar);
  } else {
    initNavbar();
  }

})();
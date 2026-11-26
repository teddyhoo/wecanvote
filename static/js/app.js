// WeCanVote Virginia — SPA Router and Shared Initialization

import { destroyCharts } from './lib/charts.js';

const _v = '?v=20261119';
const routes = {
  '':          () => import('./pages/overview.js' + _v),
  'government': () => import('./pages/government.js' + _v),
  'ga':        () => import('./pages/ga.js' + _v),
  'federal':   () => import('./pages/federal.js' + _v),
  'officers':  () => import('./pages/officers.js' + _v),
  'bodies':    () => import('./pages/bodies.js' + _v),
  'departments': () => import('./pages/departments.js' + _v),
  'schools':   () => import('./pages/schools.js' + _v),
  'judicial':  () => import('./pages/judicial.js' + _v),
  'special':   () => import('./pages/special.js' + _v),
  'voting':    () => import('./pages/voting.js' + _v),
  'deviants':  () => import('./pages/deviants.js' + _v),
  'lobbying':  () => import('./pages/lobbying.js' + _v),
  'map':       () => import('./pages/map.js' + _v),
};

const tabLabels = {
  '': 'Overview',
  'government': 'My Government',
  'ga': 'General Assembly',
  'federal': 'Federal Delegation',
  'officers': 'Constitutional Officers',
  'bodies': 'Governing Bodies',
  'departments': 'Departments',
  'schools': 'School Boards',
  'judicial': 'Judicial System',
  'special': 'Special Districts',
  'voting': 'Voting Records',
  'deviants': 'Party Deviations',
  'lobbying': 'Lobbying',
  'map': 'Map',
};

// Chart.js global config
Chart.register(ChartDataLabels);
Chart.defaults.color = '#b0b0b0';
Chart.defaults.borderColor = 'rgba(255,255,255,0.08)';

// Theme toggle
function toggleTheme() {
  const html = document.documentElement;
  const current = html.getAttribute('data-theme');
  const next = current === 'light' ? 'dark' : 'light';
  html.setAttribute('data-theme', next);
  const isDark = next === 'dark';
  Chart.defaults.color = isDark ? '#b0b0b0' : '#616161';
  Chart.defaults.borderColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.08)';
  Object.values(Chart.instances).forEach(c => c.update());
}

// Build nav tabs
function renderNav() {
  const nav = document.getElementById('nav');
  let html = '';
  for (const [route, label] of Object.entries(tabLabels)) {
    const hash = route ? `#/${route}` : '#/';
    html += `<button class="tab-btn" data-route="${route}" onclick="location.hash='${hash}'">${label}</button>`;
  }
  nav.innerHTML = html;
}

function updateActiveTab(route) {
  document.querySelectorAll('#nav .tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.route === route);
  });
}

let currentRoute = null;

async function navigate() {
  const raw = location.hash.slice(1) || '/';
  const route = raw.startsWith('/') ? raw.slice(1) : raw;
  const baseRoute = route.split('/')[0]; // Handle sub-routes like voting/HB1234

  if (baseRoute === currentRoute) return;

  const loader = routes[baseRoute];
  if (!loader) {
    location.hash = '#/';
    return;
  }

  const app = document.getElementById('app');

  // Destroy existing charts before clearing
  destroyCharts(app);

  app.innerHTML = '<div style="text-align:center;padding:60px;color:var(--text2);">Loading...</div>';

  try {
    const module = await loader();
    app.innerHTML = '';
    await module.render(app);
    currentRoute = baseRoute;
    updateActiveTab(baseRoute);
  } catch (e) {
    console.error('Route error:', e);
    app.innerHTML = `<div style="padding:20px;color:#ef5350;">Error loading page: ${e.message}</div>`;
  }

  // Trigger chart resize after render
  setTimeout(() => Object.values(Chart.instances).forEach(c => c.resize()), 50);
}

// Initialize
window.addEventListener('DOMContentLoaded', () => {
  renderNav();
  document.getElementById('theme-toggle').addEventListener('click', toggleTheme);
  navigate();
});

window.addEventListener('hashchange', () => {
  currentRoute = null; // Force re-render on hash change
  navigate();
});

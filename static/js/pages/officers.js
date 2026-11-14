import { makeStackedBar } from '../lib/charts.js';
import { filterLocalities } from '../lib/tables.js';
import { DEM, REP, IND, NCC, partyColor } from '../lib/utils.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/local-officers.json');
    cache = await resp.json();
  }

  const localities = cache.localities || [];
  const summary = cache.summary || {};

  // Compute bar data from localities
  const officeTypes = ['Commonwealth\'s Attorney', 'Sheriff', 'Commissioner of the Revenue', 'Treasurer', 'Clerk of the Circuit Court'];
  const labels = ['CA', 'Sheriff', 'CoR', 'Treasurer', 'Clerk'];
  const counts = { D: [0,0,0,0,0], R: [0,0,0,0,0], I: [0,0,0,0,0], NC: [0,0,0,0,0] };

  localities.forEach(loc => {
    (loc.officers || []).forEach(o => {
      const idx = officeTypes.indexOf(o.office);
      if (idx === -1) return;
      const p = o.party || 'NC';
      if (p === 'D') counts.D[idx]++;
      else if (p === 'R') counts.R[idx]++;
      else if (p === 'I') counts.I[idx]++;
      else counts.NC[idx]++;
    });
  });

  // Build locality cards
  let cards = '';
  localities.forEach(loc => {
    const typeLabel = loc.type === 'city' ? 'Independent City' : 'County';
    let officers = '';
    (loc.officers || []).forEach(o => {
      if (o.abolished) {
        officers += `<div class="officer-row"><span class="office">${o.office}</span><span class="name" style="color:var(--text2);font-style:italic;">Abolished</span></div>`;
      } else {
        const pc = partyColor(o.party || 'NC');
        officers += `<div class="officer-row"><span class="office">${o.office}</span><span class="name">${o.name}</span><span class="party-badge" style="background:${pc}">${o.party || 'NC'}</span></div>`;
      }
    });
    const dataName = (loc.name + (loc.type === 'county' ? ' county' : '')).toLowerCase();
    cards += `<div class="locality-card" data-name="${dataName}" data-type="${loc.type}">${
      `<h4>${loc.name} <span class="type-label">${typeLabel}</span></h4>${officers}`
    }</div>`;
  });

  const total = summary.total_positions || localities.length * 5;
  const numCounties = localities.filter(l => l.type === 'county').length;
  const numCities = localities.filter(l => l.type === 'city').length;

  container.innerHTML = `
  <div class="section-title">Local Constitutional Officers</div>
  <p style="font-size:0.85rem;color:var(--text2);">${total} active positions across ${localities.length} localities &middot; 4-year terms (Clerks: 8-year) &middot; Next election: November 2027</p>
  <div class="card" style="margin:16px 0;">
    <h3>Party Breakdown by Office Type</h3>
    <div class="chart-container-wide"><canvas id="chart-officers-bar"></canvas></div>
  </div>
  <input class="search-bar" placeholder="Search localities..." oninput="window._filterLocalities('officers-list', this.value)">
  <div class="filter-pills">
    <span class="pill active" onclick="window._filterByType('officers-list','all',this)">All (${localities.length})</span>
    <span class="pill" onclick="window._filterByType('officers-list','county',this)">Counties (${numCounties})</span>
    <span class="pill" onclick="window._filterByType('officers-list','city',this)">Cities (${numCities})</span>
  </div>
  <div id="officers-list">${cards}</div>`;

  window._filterLocalities = filterLocalities;
  window._filterByType = function(listId, type, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    const items = document.getElementById(listId).querySelectorAll('.locality-card');
    items.forEach(c => {
      if (type === 'all') { c.style.display = ''; return; }
      c.style.display = c.getAttribute('data-type') === type ? '' : 'none';
    });
  };

  makeStackedBar('chart-officers-bar', labels, [
    { label: 'Democrat', data: counts.D, backgroundColor: DEM },
    { label: 'Republican', data: counts.R, backgroundColor: REP },
    { label: 'Independent', data: counts.I, backgroundColor: IND },
    { label: 'NC', data: counts.NC, backgroundColor: NCC }
  ]);
}

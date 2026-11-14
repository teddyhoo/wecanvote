import { makeDoughnut } from '../lib/charts.js';
import { filterLocalities } from '../lib/tables.js';
import { DEM, REP, IND, NPC, NCC, partyColor } from '../lib/utils.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/local-governing-bodies.json');
    cache = await resp.json();
  }

  const localities = cache.localities || [];
  const summary = cache.summary || {};
  const pb = summary.party_breakdown || {};

  let cards = '';
  localities.forEach((loc, idx) => {
    const typeLabel = loc.type === 'city' ? 'Independent City' : 'County';
    const dataName = (loc.name + (loc.type === 'county' ? ' county' : '')).toLowerCase();
    let info = `<p style="font-size:0.8rem;color:var(--text2);">${loc.governing_body || ''} &middot; ${loc.form_of_government || ''} &middot; ${loc.total_seats || ''} seats</p>`;
    if (loc.election_method) info += `<p style="font-size:0.75rem;color:var(--text2);">${loc.election_method}</p>`;
    if (loc.notes) info += `<p style="font-size:0.75rem;color:#ff9800;">${loc.notes}</p>`;

    // Members toggle
    const membersId = 'bm-' + idx;
    let memberBtn = '';
    if (loc.members && loc.members.length > 0) {
      memberBtn = `<button class="members-toggle" onclick="window._showBodyMembers(${idx}, this)">Show members</button>`;
    }

    cards += `<div class="locality-card" data-name="${dataName}" data-type="${loc.type}">
      <h4>${loc.name} <span class="type-label">${typeLabel}</span></h4>
      ${info}${memberBtn}
      <div class="hidden-members" id="${membersId}"></div>
    </div>`;
  });

  const numCounties = localities.filter(l => l.type === 'county').length;
  const numCities = localities.filter(l => l.type === 'city').length;

  container.innerHTML = `
  <div class="section-title">Local Governing Bodies</div>
  <p style="font-size:0.85rem;color:var(--text2);">${summary.total_localities || localities.length} localities &middot; ${summary.total_seats || ''} total seats</p>
  <div class="grid-2">
    <div class="card">
      <h3>Party Composition</h3>
      <div class="chart-container"><canvas id="chart-bodies-donut"></canvas></div>
    </div>
  </div>
  <input class="search-bar" placeholder="Search localities..." oninput="window._filterLocalities('bodies-list', this.value)">
  <div class="filter-pills">
    <span class="pill active" onclick="window._filterByType('bodies-list','all',this)">All (${localities.length})</span>
    <span class="pill" onclick="window._filterByType('bodies-list','county',this)">Counties (${numCounties})</span>
    <span class="pill" onclick="window._filterByType('bodies-list','city',this)">Cities (${numCities})</span>
  </div>
  <div id="bodies-list">${cards}</div>`;

  window._filterLocalities = filterLocalities;
  window._filterByType = function(listId, type, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    document.getElementById(listId).querySelectorAll('.locality-card').forEach(c => {
      c.style.display = (type === 'all' || c.getAttribute('data-type') === type) ? '' : 'none';
    });
  };

  // Store localities for member expansion
  window._bodiesData = localities;
  window._showBodyMembers = function(idx, btn) {
    const el = document.getElementById('bm-' + idx);
    if (!el) return;
    if (el.classList.contains('show')) { el.classList.remove('show'); btn.textContent = 'Show members'; return; }
    if (!el.innerHTML) {
      const ms = window._bodiesData[idx].members || [];
      let h = '<table><thead><tr><th>Seat</th><th>Name</th><th>Party</th></tr></thead><tbody>';
      ms.forEach(m => {
        const pc = partyColor(m.party || 'NC');
        h += `<tr><td>${m.seat || ''}</td><td>${m.name}</td><td><span class="party-badge" style="background:${pc}">${m.party || 'NC'}</span></td></tr>`;
      });
      h += '</tbody></table>';
      el.innerHTML = h;
    }
    el.classList.add('show');
    btn.textContent = 'Hide members';
  };

  const d = pb.D || 0, r = pb.R || 0, i = pb.I || 0, np = pb.NP || 0, nc = pb.NC || 0;
  makeDoughnut('chart-bodies-donut',
    [`D (${d})`, `R (${r})`, `I (${i})`, `NP (${np})`, `NC (${nc})`],
    [d, r, i, np, nc], [DEM, REP, IND, NPC, NCC]);
}

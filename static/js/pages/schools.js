import { makeDoughnut } from '../lib/charts.js';
import { filterLocalities } from '../lib/tables.js';
import { partyColor } from '../lib/utils.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/school-boards.json');
    cache = await resp.json();
  }

  const localities = cache.localities || cache.school_divisions || [];
  const summary = cache.summary || {};

  let cards = '';
  localities.forEach((loc, idx) => {
    const dataName = (loc.name || loc.division || '').toLowerCase();
    const method = loc.selection_method || loc.method || 'elected';
    const seats = loc.total_seats || loc.seats || 0;
    const chair = loc.chair || '';

    let info = `<p style="font-size:0.8rem;color:var(--text2);">${method} &middot; ${seats} seats</p>`;
    if (chair) info += `<p style="font-size:0.75rem;color:var(--text2);">Chair: ${chair}</p>`;

    const membersId = 'sm-' + idx;
    let memberBtn = '';
    if (loc.members && loc.members.length > 0) {
      memberBtn = `<button class="members-toggle" onclick="window._showSchoolMembers(${idx}, this)">Show members</button>`;
    }

    cards += `<div class="locality-card" data-name="${dataName}" data-method="${method.toLowerCase()}">
      <h4>${loc.name || loc.division}</h4>
      ${info}${memberBtn}
      <div class="hidden-members" id="${membersId}"></div>
    </div>`;
  });

  // Count methods
  const elected = localities.filter(l => (l.selection_method || l.method || '').toLowerCase().includes('elected')).length;
  const appointed = localities.filter(l => (l.selection_method || l.method || '').toLowerCase().includes('appointed')).length;
  const hybrid = localities.length - elected - appointed;

  container.innerHTML = `
  <div class="section-title">School Boards</div>
  <p style="font-size:0.85rem;color:var(--text2);">${localities.length} school divisions &middot; ${summary.total_seats || ''} total seats</p>
  <div class="grid-2">
    <div class="card">
      <h3>Selection Method</h3>
      <div class="chart-container"><canvas id="chart-schools-donut"></canvas></div>
    </div>
  </div>
  <input class="search-bar" placeholder="Search school divisions..." oninput="window._filterLocalities('schools-list', this.value)">
  <div class="filter-pills">
    <span class="pill active" onclick="window._filterSchoolMethod('all', this)">All</span>
    <span class="pill" onclick="window._filterSchoolMethod('elected', this)">Elected</span>
    <span class="pill" onclick="window._filterSchoolMethod('appointed', this)">Appointed</span>
  </div>
  <div id="schools-list">${cards}</div>`;

  window._filterLocalities = filterLocalities;
  window._filterSchoolMethod = function(method, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('schools-list').querySelectorAll('.locality-card').forEach(c => {
      if (method === 'all') { c.style.display = ''; return; }
      c.style.display = (c.getAttribute('data-method') || '').includes(method) ? '' : 'none';
    });
  };

  window._schoolsData = localities;
  window._showSchoolMembers = function(idx, btn) {
    const el = document.getElementById('sm-' + idx);
    if (!el) return;
    if (el.classList.contains('show')) { el.classList.remove('show'); btn.textContent = 'Show members'; return; }
    if (!el.innerHTML) {
      const ms = window._schoolsData[idx].members || [];
      let h = '<table><thead><tr><th>Name</th><th>Role</th></tr></thead><tbody>';
      ms.forEach(m => {
        const name = typeof m === 'string' ? m : (m.name || '');
        const role = typeof m === 'object' ? (m.role || m.seat || '') : '';
        h += `<tr><td>${name}</td><td>${role}</td></tr>`;
      });
      h += '</tbody></table>';
      el.innerHTML = h;
    }
    el.classList.add('show');
    btn.textContent = 'Hide members';
  };

  makeDoughnut('chart-schools-donut',
    [`Elected (${elected})`, `Appointed (${appointed})`, `Hybrid (${hybrid})`],
    [elected, appointed, hybrid],
    ['#4caf50', '#ff9800', '#9c27b0']);
}

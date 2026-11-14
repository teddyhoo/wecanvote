import { makeHBar } from '../lib/charts.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/special-districts.json');
    cache = await resp.json();
  }

  const catDict = cache.categories || {};
  const catKeys = Object.keys(catDict);
  const labels = catKeys.map(k => catDict[k].label || k.replace(/_/g, ' '));
  const counts = catKeys.map(k => catDict[k].count || (catDict[k].entities || []).length);
  const colors = ['#4fc3f7','#26c6da','#26a69a','#66bb6a','#9ccc65','#d4e157','#ffee58','#ffa726','#ef5350','#ab47bc'];

  function getLeader(e) {
    return e.executive_director || e.superintendent || e.executive_leader || e.board_chair || e.chair || e.authority_board_chair || '—';
  }
  function getLocalities(e) {
    const locs = e.member_localities || e.localities_served || e.counties_served || e.service_area || e.locality || '';
    if (Array.isArray(locs)) return locs.length + ' localities';
    return locs;
  }

  let sections = '';
  catKeys.forEach((key, idx) => {
    const cat = catDict[key];
    const catName = cat.label || key.replace(/_/g, ' ');
    const catId = 'special-' + key;
    const entities = cat.entities || [];
    const count = cat.count || entities.length;

    let rows = '';
    entities.forEach(e => {
      const name = e.name || '';
      rows += `<tr><td>${name}</td><td>${getLeader(e)}</td><td>${getLocalities(e)}</td></tr>`;
    });

    sections += `
    <div class="collapsible-header" onclick="window._toggleCollapsible('${catId}', this)">
      <span>${catName} (${count})</span>
      <span class="arrow">&#9654;</span>
    </div>
    <div class="collapsible-body" id="${catId}">
      <div class="table-wrap">
        <table><thead><tr><th>Entity</th><th>Leadership</th><th>Localities</th></tr></thead>
        <tbody>${rows}</tbody></table>
      </div>
    </div>`;
  });

  const totalEntities = counts.reduce((a, b) => a + b, 0);

  container.innerHTML = `
  <div class="section-title">Special Districts & Authorities</div>
  <p style="font-size:0.85rem;color:var(--text2);">${totalEntities} entities across ${catKeys.length} categories</p>
  <div class="card" style="margin:16px 0;">
    <h3>Entities by Category</h3>
    <div class="chart-container-wide"><canvas id="chart-special-bar"></canvas></div>
  </div>
  ${sections}`;

  window._toggleCollapsible = function(id, header) {
    const body = document.getElementById(id);
    if (!body) return;
    body.classList.toggle('open');
    header.classList.toggle('open');
  };

  makeHBar('chart-special-bar', labels, counts, colors);
}

import { makeDoughnut } from '../lib/charts.js';
import { sortTable } from '../lib/tables.js';
import { DEM, REP, partyColor, escapeHtml } from '../lib/utils.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/federal-delegation.json');
    cache = await resp.json();
  }

  const senators = cache.senators || cache.us_senators || [];
  const reps = cache.representatives || cache.us_house || [];

  // Build senator cards
  let senatorCards = '';
  senators.forEach(s => {
    const pc = partyColor(s.party);
    const committees = s.committees ? `<p style="font-size:0.75rem;color:var(--text2);">Committees: ${escapeHtml(s.committees.join(', '))}</p>` : '';
    const notes = s.notes ? `<p style="color:#ff9800;font-size:0.75rem;">${escapeHtml(s.notes)}</p>` : '';
    senatorCards += `<div class="senator-card">
      <h3>${escapeHtml(s.name)} <span class="party-badge" style="background:${pc}">${s.party}</span></h3>
      <p>Class ${s.class || ''} &middot; First elected ${s.first_elected || ''} &middot; Term expires ${s.term_end || ''}</p>
      ${committees}${notes}
    </div>`;
  });

  // Build house rows
  const dReps = reps.filter(r => r.party === 'D').length;
  const rReps = reps.filter(r => r.party === 'R').length;
  let houseRows = '';
  reps.forEach(r => {
    const pc = partyColor(r.party);
    houseRows += `<tr><td>VA-${r.district}</td><td>${escapeHtml(r.name)}</td><td><span class="party-badge" style="background:${pc}">${r.party}</span></td><td>${r.first_elected || ''}</td></tr>`;
  });

  container.innerHTML = `
  <div class="section-title">U.S. Senate</div>
  <div class="grid-2">${senatorCards}</div>

  <div class="section-title" style="margin-top:24px;">U.S. House of Representatives</div>
  <p style="font-size:0.85rem;color:var(--text2);">11 seats &middot; ${dReps}D-${rReps}R &middot; Next election: November 2028</p>
  <div class="grid-2">
    <div class="card"><div class="chart-container"><canvas id="chart-house-fed"></canvas></div></div>
  </div>
  <div class="table-wrap">
    <table id="fed-house-table">
      <thead><tr><th onclick="window._sortTable('fed-house-table',0)">District</th><th onclick="window._sortTable('fed-house-table',1)">Name</th><th onclick="window._sortTable('fed-house-table',2)">Party</th><th onclick="window._sortTable('fed-house-table',3)">First Elected</th></tr></thead>
      <tbody>${houseRows}</tbody>
    </table>
  </div>`;

  window._sortTable = sortTable;
  makeDoughnut('chart-house-fed', [`Democrat (${dReps})`, `Republican (${rReps})`], [dReps, rReps], [DEM, REP]);
}

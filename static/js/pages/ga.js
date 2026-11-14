import { makeDoughnut } from '../lib/charts.js';
import { sortTable, filterTable } from '../lib/tables.js';
import { DEM, REP, partyColor } from '../lib/utils.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/officeholders-ga.json');
    cache = await resp.json();
  }

  const ga = cache.general_assembly || {};
  const senate = ga.senate || {};
  const house = ga.house_of_delegates || {};
  const senateMembers = senate.members || [];
  const houseMembers = house.members || [];

  // Build senate rows
  let senateRows = '';
  senateMembers.forEach(m => {
    const pc = partyColor(m.party);
    const note = m.notes ? ` <span style="color:var(--text2);font-size:0.7rem;">(${m.notes})</span>` : '';
    senateRows += `<tr><td>SD-${m.district}</td><td>${m.name}${note}</td><td><span class="party-badge" style="background:${pc}">${m.party}</span></td><td>${m.first_elected || ''}</td></tr>`;
  });

  // Build house rows
  let houseRows = '';
  houseMembers.forEach(m => {
    const pc = partyColor(m.party);
    const note = m.notes ? ` <span style="color:var(--text2);font-size:0.7rem;">(${m.notes})</span>` : '';
    houseRows += `<tr><td>HD-${m.district}</td><td>${m.name}${note}</td><td><span class="party-badge" style="background:${pc}">${m.party}</span></td></tr>`;
  });

  const dSenate = senateMembers.filter(m => m.party === 'D').length;
  const rSenate = senateMembers.filter(m => m.party === 'R').length;
  const dHouse = houseMembers.filter(m => m.party === 'D').length;
  const rHouse = houseMembers.filter(m => m.party === 'R').length;

  container.innerHTML = `
  <div class="section-title">Senate of Virginia</div>
  <p style="font-size:0.85rem;color:var(--text2);">${senateMembers.length} seats &middot; ${dSenate}D-${rSenate}R &middot; Next election: 2027-11-02</p>
  <div class="grid-2">
    <div class="card"><div class="chart-container"><canvas id="chart-senate-ga"></canvas></div></div>
    <div class="card">
      <h3>Leadership</h3>
      <div class="leadership-row">
        <div class="leadership-item"><div class="role">Presiding Officer</div>Lt. Gov. Ghazala Hashmi (D)</div>
        <div class="leadership-item"><div class="role">President Pro Tem</div>L. Louise Lucas (D-18)</div>
        <div class="leadership-item"><div class="role">Majority Leader</div>Scott Surovell (D-34)</div>
        <div class="leadership-item"><div class="role">Minority Leader</div>Ryan McDougle (R-26)</div>
      </div>
    </div>
  </div>
  <input class="search-bar" placeholder="Search senators..." oninput="window._filterTable('senate-table', this.value)">
  <div class="table-wrap">
    <table id="senate-table">
      <thead><tr><th onclick="window._sortTable('senate-table',0)">District</th><th onclick="window._sortTable('senate-table',1)">Name</th><th onclick="window._sortTable('senate-table',2)">Party</th><th onclick="window._sortTable('senate-table',3)">First Elected</th></tr></thead>
      <tbody>${senateRows}</tbody>
    </table>
  </div>

  <div class="section-title" style="margin-top:32px;">House of Delegates</div>
  <p style="font-size:0.85rem;color:var(--text2);">${houseMembers.length} seats &middot; ${dHouse}D-${rHouse}R (Supermajority) &middot; Next election: 2027-11-02</p>
  <div class="grid-2">
    <div class="card"><div class="chart-container"><canvas id="chart-house-ga"></canvas></div></div>
    <div class="card">
      <h3>Leadership</h3>
      <div class="leadership-row">
        <div class="leadership-item"><div class="role">Speaker</div>Don L. Scott Jr. (D-88)</div>
        <div class="leadership-item"><div class="role">Majority Leader</div>Charniele L. Herring (D-4)</div>
        <div class="leadership-item"><div class="role">Minority Leader</div>Terry L. Kilgore (R-45)</div>
      </div>
    </div>
  </div>
  <input class="search-bar" placeholder="Search delegates..." oninput="window._filterTable('house-table', this.value)">
  <div class="table-wrap">
    <table id="house-table">
      <thead><tr><th onclick="window._sortTable('house-table',0)">District</th><th onclick="window._sortTable('house-table',1)">Name</th><th onclick="window._sortTable('house-table',2)">Party</th></tr></thead>
      <tbody>${houseRows}</tbody>
    </table>
  </div>`;

  // Expose table functions globally for onclick handlers
  window._sortTable = sortTable;
  window._filterTable = filterTable;

  makeDoughnut('chart-senate-ga', [`Democrat (${dSenate})`, `Republican (${rSenate})`], [dSenate, rSenate], [DEM, REP]);
  makeDoughnut('chart-house-ga', [`Democrat (${dHouse})`, `Republican (${rHouse})`], [dHouse, rHouse], [DEM, REP]);
}

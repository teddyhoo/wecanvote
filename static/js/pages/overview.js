import { makeDoughnut, makeHBar } from '../lib/charts.js';
import { DEM, REP, IND, NPC, NCC } from '../lib/utils.js';

export async function render(container) {
  container.innerHTML = `
  <div class="section-title">Statewide Constitutional Officers</div>
  <div style="margin-bottom:10px;">
    <span class="trifecta-badge">Democratic Trifecta</span>
    <span style="font-size:0.8rem;color:var(--text2);margin-left:8px;">
      Governor + Senate majority + House supermajority
    </span>
  </div>
  <div class="grid">
    <div class="card">
      <h3>Governor of Virginia</h3>
      <p style="font-size:1rem;font-weight:600;">Abigail Davis Spanberger <span class="party-badge" style="background:#2166ac">D</span></p>
      <p>Term: 2026-01-17 — 2030-01-12</p>
    </div>
    <div class="card">
      <h3>Lieutenant Governor of Virginia</h3>
      <p style="font-size:1rem;font-weight:600;">Ghazala Fatima Hashmi <span class="party-badge" style="background:#2166ac">D</span></p>
      <p>Term: 2026-01-17 — 2030-01-12</p>
    </div>
    <div class="card">
      <h3>Attorney General of Virginia</h3>
      <p style="font-size:1rem;font-weight:600;">Jerrauld Charles 'Jay' Jones <span class="party-badge" style="background:#2166ac">D</span></p>
      <p>Term: 2026-01-17 — 2030-01-12</p>
    </div>
  </div>

  <div class="section-title">Party Composition</div>
  <div class="grid-2">
    <div class="card">
      <h3>Senate of Virginia (40 seats)</h3>
      <div class="chart-container"><canvas id="chart-senate-ov"></canvas></div>
    </div>
    <div class="card">
      <h3>House of Delegates (100 seats) — Supermajority</h3>
      <div class="chart-container"><canvas id="chart-house-ov"></canvas></div>
    </div>
    <div class="card">
      <h3>Federal Delegation (13 members)</h3>
      <div class="chart-container"><canvas id="chart-federal-ov"></canvas></div>
    </div>
    <div class="card">
      <h3>Local Governing Bodies (815 seats)</h3>
      <div class="chart-container"><canvas id="chart-local-ov"></canvas></div>
    </div>
  </div>

  <div class="section-title">Seats by Category</div>
  <div class="card">
    <div class="chart-container-wide"><canvas id="chart-seats-ov"></canvas></div>
  </div>

  <div class="section-title">Election Calendar</div>
  <div class="card election-table">
    <div class="table-wrap">
      <table>
        <thead><tr><th>Year</th><th>Type</th><th>Offices on Ballot</th></tr></thead>
        <tbody>
          <tr><td>2027</td><td>State</td><td>All 40 Senate + 100 House seats; Local constitutional officers</td></tr>
          <tr><td>2028</td><td>Federal</td><td>All 11 U.S. House seats</td></tr>
          <tr><td>2029</td><td>Statewide</td><td>Governor, Lt. Governor, Attorney General + local offices</td></tr>
          <tr><td>2030</td><td>Federal</td><td>U.S. Senate Class 1 (Kaine) + 11 House seats</td></tr>
          <tr><td>2031</td><td>State</td><td>Senate + House; Clerks of Circuit Court (8-yr cycle)</td></tr>
          <tr><td>2032</td><td>Federal</td><td>U.S. Senate Class 2 (Warner) + 11 House seats</td></tr>
        </tbody>
      </table>
    </div>
  </div>`;

  makeDoughnut('chart-senate-ov', ['Democrat (21)', 'Republican (19)'], [21, 19], [DEM, REP]);
  makeDoughnut('chart-house-ov', ['Democrat (64)', 'Republican (36)'], [64, 36], [DEM, REP]);
  makeDoughnut('chart-federal-ov', ['Democrat (9)', 'Republican (4)'], [9, 4], [DEM, REP]);
  makeDoughnut('chart-local-ov', ['D (111)', 'R (225)', 'I (348)', 'NP (78)', 'NC (52)'], [111, 225, 348, 78, 52], [DEM, REP, IND, NPC, NCC]);
  makeHBar('chart-seats-ov',
    ['Statewide (3)', 'Senate (40)', 'House (100)', 'Federal (13)', 'Officers (655)', 'Councils/BOS (815)', 'School Boards (820)', 'Judges (473)'],
    [3, 40, 100, 13, 655, 815, 820, 473],
    ['#4fc3f7', DEM, DEM, '#4fc3f7', '#ff9800', IND, '#4caf50', '#9c27b0']);
}

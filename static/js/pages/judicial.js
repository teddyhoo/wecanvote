import { makeHBar } from '../lib/charts.js';
import { sortTable } from '../lib/tables.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    try {
      const resp = await fetch('/data/judicial.json');
      if (resp.ok) cache = await resp.json();
    } catch(e) { /* fallback below */ }
  }

  const circuits = cache?.circuits || [];
  const gdDistricts = cache?.gd_districts || [];
  const jdrDistricts = cache?.jdr_districts || [];

  // Count total judges
  let circuitJudgeCount = 0, gdJudgeCount = 0, jdrJudgeCount = 0;
  circuits.forEach(c => { circuitJudgeCount += (c.judges || []).length; });
  gdDistricts.forEach(d => { gdJudgeCount += (d.judges || []).length; });
  jdrDistricts.forEach(d => { jdrJudgeCount += (d.judges || []).length; });

  const totalJudges = 7 + 17 + circuitJudgeCount + gdJudgeCount + jdrJudgeCount;

  // Build circuit courts table
  let circuitRows = '';
  circuits.forEach(c => {
    const localities = (c.localities || []).join(', ');
    const judgeList = (c.judges || []).map(j => {
      const exp = j.expires ? ` (${j.expires})` : '';
      const isChief = j.name === c.chief ? ' <b>[Chief]</b>' : '';
      return j.name + isChief + exp;
    }).join('<br>');
    circuitRows += `<tr><td style="white-space:nowrap;">Circuit ${c.num}</td><td>${localities}</td><td>${c.chief || ''}</td><td style="font-size:0.8rem;line-height:1.5;">${judgeList}</td></tr>`;
  });

  // Build general district courts table
  let gdRows = '';
  gdDistricts.forEach(d => {
    const localities = (d.localities || []).join(', ');
    const judgeList = (d.judges || []).map(j => {
      const isChief = j.name === d.chief ? ' <b>[Chief]</b>' : '';
      return j.name + isChief;
    }).join('<br>');
    gdRows += `<tr><td style="white-space:nowrap;">District ${d.num}</td><td>${localities}</td><td>${d.chief || ''}</td><td style="font-size:0.8rem;line-height:1.5;">${judgeList}</td></tr>`;
  });

  // Build J&DR district courts table
  let jdrRows = '';
  jdrDistricts.forEach(d => {
    const localities = (d.localities || []).join(', ');
    const judgeList = (d.judges || []).map(j => {
      const isChief = j.name === d.chief ? ' <b>[Chief]</b>' : '';
      return j.name + isChief;
    }).join('<br>');
    jdrRows += `<tr><td style="white-space:nowrap;">District ${d.num}</td><td>${localities}</td><td>${d.chief || ''}</td><td style="font-size:0.8rem;line-height:1.5;">${judgeList}</td></tr>`;
  });

  container.innerHTML = `
  <div class="section-title">Virginia Judicial System</div>
  <p style="font-size:0.85rem;color:var(--text2);">${totalJudges} judges across 5 court levels &middot; All elected by the General Assembly</p>
  <div class="stat-row">
    <div class="stat-box"><div class="num">7</div><div class="label">Supreme Court</div></div>
    <div class="stat-box"><div class="num">17</div><div class="label">Court of Appeals</div></div>
    <div class="stat-box"><div class="num">${circuitJudgeCount}</div><div class="label">Circuit Court Judges</div></div>
    <div class="stat-box"><div class="num">${gdJudgeCount}</div><div class="label">General District</div></div>
    <div class="stat-box"><div class="num">${jdrJudgeCount}</div><div class="label">J&amp;DR District</div></div>
  </div>
  <div class="card" style="margin:16px 0;">
    <h3>Judges per Court Level</h3>
    <div class="chart-container-wide"><canvas id="chart-judicial-bar"></canvas></div>
  </div>

  <div class="sub-title">Circuit Courts (${circuits.length} circuits, ${circuitJudgeCount} judges)</div>
  <p style="font-size:0.8rem;color:var(--text2);">8-year terms &middot; Trial courts of general jurisdiction</p>
  <input class="search-bar" placeholder="Filter circuits..." oninput="window._filterJudicialTable('circuit-table', this.value)">
  <div class="table-wrap" style="max-height:500px;">
    <table id="circuit-table"><thead><tr>
      <th onclick="window._sortTable('circuit-table',0)">Circuit</th>
      <th onclick="window._sortTable('circuit-table',1)">Localities</th>
      <th onclick="window._sortTable('circuit-table',2)">Chief Judge</th>
      <th>Judges</th>
    </tr></thead><tbody>${circuitRows}</tbody></table>
  </div>

  <div class="sub-title">General District Courts (${gdDistricts.length} districts, ${gdJudgeCount} judges)</div>
  <p style="font-size:0.8rem;color:var(--text2);">6-year terms &middot; Civil claims up to $25,000, traffic, misdemeanors</p>
  <input class="search-bar" placeholder="Filter districts..." oninput="window._filterJudicialTable('gd-table', this.value)">
  <div class="table-wrap" style="max-height:500px;">
    <table id="gd-table"><thead><tr>
      <th onclick="window._sortTable('gd-table',0)">District</th>
      <th onclick="window._sortTable('gd-table',1)">Localities</th>
      <th onclick="window._sortTable('gd-table',2)">Chief Judge</th>
      <th>Judges</th>
    </tr></thead><tbody>${gdRows}</tbody></table>
  </div>

  <div class="sub-title">Juvenile &amp; Domestic Relations District Courts (${jdrDistricts.length} districts, ${jdrJudgeCount} judges)</div>
  <p style="font-size:0.8rem;color:var(--text2);">6-year terms &middot; Juvenile, family, and domestic relations matters</p>
  <input class="search-bar" placeholder="Filter districts..." oninput="window._filterJudicialTable('jdr-table', this.value)">
  <div class="table-wrap" style="max-height:500px;">
    <table id="jdr-table"><thead><tr>
      <th onclick="window._sortTable('jdr-table',0)">District</th>
      <th onclick="window._sortTable('jdr-table',1)">Localities</th>
      <th onclick="window._sortTable('jdr-table',2)">Chief Judge</th>
      <th>Judges</th>
    </tr></thead><tbody>${jdrRows}</tbody></table>
  </div>`;

  window._sortTable = sortTable;

  window._filterJudicialTable = function(tableId, query) {
    const table = document.getElementById(tableId);
    if (!table) return;
    const rows = table.querySelectorAll('tbody tr');
    const q = query.toLowerCase();
    rows.forEach(row => {
      const text = row.textContent.toLowerCase();
      row.style.display = text.includes(q) ? '' : 'none';
    });
  };

  makeHBar('chart-judicial-bar',
    ['Supreme Court', 'Court of Appeals', 'Circuit Courts', 'General District', 'J&DR District'],
    [7, 17, circuitJudgeCount, gdJudgeCount, jdrJudgeCount],
    ['#9c27b0', '#7b1fa2', '#6a1b9a', '#4a148c', '#311b92']);
}

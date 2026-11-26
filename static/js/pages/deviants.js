import { makeBarChart } from '../lib/charts.js';
import { sortTable, filterTable } from '../lib/tables.js';
import { sessionLabel, lisUrl, partyClass } from '../lib/utils.js?v=20261119';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/party-deviations.json');
    cache = await resp.json();
  }

  const dd = cache;
  const stats = dd.stats || {};
  const members = dd.members || {};
  const bills = dd.bills || [];

  // Build member array sorted by deviation rate
  const memberArr = [];
  Object.keys(members).forEach(mno => {
    const m = members[mno];
    if (m.dev > 0) {
      memberArr.push({ no: mno, nm: m.nm, p: m.p, ch: m.ch, dev: m.dev, tot: m.tot, rate: (m.dev / m.tot * 100) });
    }
  });
  memberArr.sort((a, b) => b.rate - a.rate);

  let memberRows = '';
  memberArr.forEach((m, i) => {
    const pc = partyClass(m.p);
    const chamber = m.ch === 'H' ? 'House' : 'Senate';
    memberRows += `<tr data-party="${m.p}">
      <td>${i+1}</td><td>${m.nm}</td>
      <td><span class="party-badge-sm ${pc}">${m.p}</span></td>
      <td>${chamber}</td>
      <td><span class="deviation-badge">${m.dev}</span></td>
      <td>${m.tot}</td><td>${m.rate.toFixed(1)}%</td>
    </tr>`;
  });

  let billRows = '';
  bills.forEach(b => {
    const total = b.ry + b.rn + b.dy + b.dn || 1;
    const pctRY = (b.ry/total*100).toFixed(1);
    const pctRN = (b.rn/total*100).toFixed(1);
    const pctDY = (b.dy/total*100).toFixed(1);
    const pctDN = (b.dn/total*100).toFixed(1);
    const url = lisUrl(b.s, b.b);
    const devs = b.devs || [];

    billRows += `<tr data-session="${b.s}" style="cursor:pointer;" onclick="window._toggleDeviantDetail(this)">
      <td><a class="bill-link" href="${url}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${b.b}</a></td>
      <td>${sessionLabel(b.s)}</td>
      <td style="font-size:0.75rem;max-width:250px;">${b.d}</td>
      <td><div class="deviant-meter" title="R-Yea:${b.ry} R-Nay:${b.rn} D-Yea:${b.dy} D-Nay:${b.dn}">
        <div class="seg-ry" style="width:${pctRY}%"></div>
        <div class="seg-rn" style="width:${pctRN}%"></div>
        <div class="seg-dy" style="width:${pctDY}%"></div>
        <div class="seg-dn" style="width:${pctDN}%"></div>
      </div><div style="font-size:0.68rem;color:var(--text2);">R:${b.ry}Y/${b.rn}N D:${b.dy}Y/${b.dn}N</div></td>
      <td><span class="deviation-badge">${devs.length}</span></td>
    </tr>
    <tr class="deviant-expand-row collapsed" data-session="${b.s}"><td colspan="5"><div class="deviant-expand-list">
      <strong>Deviant votes:</strong> ${devs.map(dv => {
        const name = members[dv.m] ? members[dv.m].nm : dv.m;
        const pc2 = partyClass(dv.p);
        return `<span><span class="party-badge-sm ${pc2}" style="font-size:0.65rem;padding:0 5px;">${dv.p}</span> ${name} voted ${dv.v}</span>`;
      }).join(' ')}
    </div></td></tr>`;
  });

  container.innerHTML = `
  <div class="section-title">Party Deviation Analysis</div>
  <p style="font-size:0.85rem;color:var(--text2);">Identifies legislators who break from their party on party-line votes (&ge;80% cohesion threshold). Source: LIS roll-call data 2022-2024.</p>
  <div class="deviant-stats-row">
    <div class="deviant-stat-box"><div class="num">${(stats.total_party_line_votes || 0).toLocaleString()}</div><div class="label">Party-Line Votes</div></div>
    <div class="deviant-stat-box"><div class="num">${(stats.members_with_deviations || 0).toLocaleString()}</div><div class="label">Members w/ Deviations</div></div>
    <div class="deviant-stat-box"><div class="num">80%</div><div class="label">Cohesion Threshold</div></div>
  </div>
  <div class="section-title" style="margin-top:24px;">Most Independent Members</div>
  <div class="grid-2" style="margin-bottom:8px;">
    <input class="search-bar" placeholder="Search members..." oninput="window._filterTable('deviant-member-table', this.value)">
    <div class="filter-pills">
      <span class="pill active" onclick="window._filterDeviantParty('all',this)">All</span>
      <span class="pill" onclick="window._filterDeviantParty('R',this)">Republican</span>
      <span class="pill" onclick="window._filterDeviantParty('D',this)">Democrat</span>
    </div>
  </div>
  <div class="table-wrap" style="max-height:500px;">
    <table id="deviant-member-table">
      <thead><tr>
        <th onclick="window._sortTable('deviant-member-table',0)">#</th>
        <th onclick="window._sortTable('deviant-member-table',1)">Member</th>
        <th onclick="window._sortTable('deviant-member-table',2)">Party</th>
        <th onclick="window._sortTable('deviant-member-table',3)">Chamber</th>
        <th onclick="window._sortTable('deviant-member-table',4)">Deviations</th>
        <th onclick="window._sortTable('deviant-member-table',5)">Party-Line Votes</th>
        <th onclick="window._sortTable('deviant-member-table',6)">Deviation Rate</th>
      </tr></thead>
      <tbody>${memberRows}</tbody>
    </table>
  </div>
  <div class="section-title" style="margin-top:24px;">Deviation Rate Distribution</div>
  <div class="grid-2">
    <div class="card"><h3>Republican Members</h3><div class="chart-container"><canvas id="chart-dev-rep"></canvas></div></div>
    <div class="card"><h3>Democratic Members</h3><div class="chart-container"><canvas id="chart-dev-dem"></canvas></div></div>
  </div>
  <div class="section-title" style="margin-top:24px;">Notable Party-Split Bills</div>
  <div class="grid-2" style="margin-bottom:8px;">
    <input class="search-bar" placeholder="Search bills..." oninput="window._filterTable('deviant-bill-table', this.value)">
    <div class="filter-pills">
      <span class="pill active" onclick="window._filterDeviantSession('all',this)">All Sessions</span>
      <span class="pill" onclick="window._filterDeviantSession('241',this)">2024</span>
      <span class="pill" onclick="window._filterDeviantSession('231',this)">2023</span>
      <span class="pill" onclick="window._filterDeviantSession('221',this)">2022</span>
    </div>
  </div>
  <div class="table-wrap" style="max-height:500px;">
    <table id="deviant-bill-table">
      <thead><tr>
        <th onclick="window._sortTable('deviant-bill-table',0)">Bill</th>
        <th onclick="window._sortTable('deviant-bill-table',1)">Session</th>
        <th onclick="window._sortTable('deviant-bill-table',2)">Description</th>
        <th>Party Breakdown</th>
        <th onclick="window._sortTable('deviant-bill-table',4)">Deviants</th>
      </tr></thead>
      <tbody>${billRows}</tbody>
    </table>
  </div>`;

  window._sortTable = sortTable;
  window._filterTable = filterTable;

  window._filterDeviantParty = function(party, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('deviant-member-table').querySelectorAll('tbody tr').forEach(r => {
      r.style.display = (party === 'all' || r.getAttribute('data-party') === party) ? '' : 'none';
    });
  };

  window._filterDeviantSession = function(session, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('deviant-bill-table').querySelectorAll('tbody tr').forEach(r => {
      if (session === 'all') {
        if (!r.classList.contains('deviant-expand-row')) r.style.display = '';
        else if (!r.classList.contains('collapsed')) r.style.display = '';
        return;
      }
      const rs = r.getAttribute('data-session') || '';
      if (r.classList.contains('deviant-expand-row')) {
        r.style.display = rs === session && !r.classList.contains('collapsed') ? '' : 'none';
      } else {
        r.style.display = rs === session ? '' : 'none';
      }
    });
  };

  window._toggleDeviantDetail = function(row) {
    const next = row.nextElementSibling;
    if (next && next.classList.contains('deviant-expand-row')) next.classList.toggle('collapsed');
  };

  // Histograms
  const repRates = [], demRates = [];
  memberArr.forEach(m => { if (m.p === 'R') repRates.push(m.rate); else if (m.p === 'D') demRates.push(m.rate); });

  function buildBuckets(rates) {
    const b = [0,0,0,0,0,0,0,0,0,0];
    rates.forEach(r => { b[Math.min(Math.floor(r/5), 9)]++; });
    return b;
  }
  const histLabels = ['0-5%','5-10%','10-15%','15-20%','20-25%','25-30%','30-35%','35-40%','40-45%','45%+'];

  makeBarChart('chart-dev-rep', histLabels, buildBuckets(repRates), '#b2182b', { xTitle: 'Deviation Rate', yTitle: 'Members' });
  makeBarChart('chart-dev-dem', histLabels, buildBuckets(demRates), '#2166ac', { xTitle: 'Deviation Rate', yTitle: 'Members' });
}

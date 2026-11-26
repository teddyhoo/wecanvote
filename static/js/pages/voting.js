import { makeDoughnut, makeBarChart } from '../lib/charts.js';
import { sortTable, filterTable } from '../lib/tables.js';
import { sessionLabel, lisUrl, partyClass, debounce } from '../lib/utils.js?v=20261119';

let cache = null;

export async function render(container) {
  if (!cache) {
    const [summariesResp, statsResp] = await Promise.all([
      fetch('/data/vote-summaries.json').then(r => r.ok ? r.json() : []),
      fetch('/api/voting/stats').then(r => r.ok ? r.json() : {}),
    ]);
    cache = { summaries: summariesResp, stats: statsResp };
  }

  const stats = cache.stats;
  const members = Array.isArray(cache.summaries) ? cache.summaries : [];

  // Build member table rows
  let memberRows = '';
  members.forEach(m => {
    const pctY = m.t > 0 ? (m.y / m.t * 100) : 0;
    const pctN = m.t > 0 ? (m.n / m.t * 100) : 0;
    const pctX = m.t > 0 ? (m.x / m.t * 100) : 0;
    const pctA = m.t > 0 ? (m.a / m.t * 100) : 0;
    const sessions = (m.s || []).map(sessionLabel).join(', ');
    const chamber = m.ch === 'H' ? 'House' : 'Senate';
    const pc = partyClass(m.p);

    memberRows += `<tr data-chamber="${m.ch}" data-member="${m.no}">
      <td>${m.nm} <span class="expand-btn" onclick="window._toggleMemberVotes('${m.no}')">[bills]</span></td>
      <td><span class="party-badge-sm ${pc}">${m.p || '?'}</span></td>
      <td>${chamber}</td>
      <td style="font-size:0.75rem;">${sessions}</td>
      <td><div class="vote-bar">
        <div class="vb-y" style="width:${pctY.toFixed(1)}%" title="Y: ${m.y}"></div>
        <div class="vb-n" style="width:${pctN.toFixed(1)}%" title="N: ${m.n}"></div>
        <div class="vb-x" style="width:${pctX.toFixed(1)}%" title="X: ${m.x}"></div>
        <div class="vb-a" style="width:${pctA.toFixed(1)}%" title="A: ${m.a}"></div>
      </div><div class="vote-stats">Y:<b>${m.y}</b> N:<b>${m.n}</b> X:${m.x} A:${m.a}</div></td>
      <td>${(m.t || 0).toLocaleString()}</td>
      <td>${m.r}%</td>
    </tr>
    <tr class="bill-detail-row collapsed" id="bill-detail-${m.no}" data-chamber="${m.ch}"><td colspan="7"></td></tr>`;
  });

  // Compute totals for charts
  let totalY=0, totalN=0, totalX=0, totalA=0;
  members.forEach(m => { totalY+=m.y; totalN+=m.n; totalX+=m.x; totalA+=m.a; });

  container.innerHTML = `
  <div class="section-title">Virginia GA Roll-Call Voting Records</div>
  <p style="font-size:0.85rem;color:var(--text2);">Source: Virginia Legislative Information System (LIS) CSV data</p>
  <div class="stat-row">
    <div class="stat-box"><div class="num">${stats.total_sessions || 4}</div><div class="label">Sessions</div></div>
    <div class="stat-box"><div class="num">${(stats.total_members || members.length).toLocaleString()}</div><div class="label">Members</div></div>
    <div class="stat-box"><div class="num">${(stats.total_roll_calls || 0).toLocaleString()}</div><div class="label">Roll Calls</div></div>
    <div class="stat-box"><div class="num">${(stats.total_individual_votes || 0).toLocaleString()}</div><div class="label">Individual Votes</div></div>
  </div>

  <div class="section-title" style="margin-top:24px;">Bill Search</div>
  <div class="grid-2" style="margin-bottom:8px;">
    <input class="search-bar" id="bill-search-input" placeholder="Search bills (e.g. cannabis, HB1922)...">
    <div class="filter-pills">
      <span class="pill active" data-session="all">All Sessions</span>
      <span class="pill" data-session="241">2024</span>
      <span class="pill" data-session="231">2023</span>
      <span class="pill" data-session="221">2022</span>
    </div>
  </div>
  <div id="bill-search-results"></div>

  <div class="grid-2" style="margin-top:24px;">
    <div class="card">
      <h3>Voting Breakdown — All Members</h3>
      <div class="chart-container"><canvas id="chart-vote-breakdown"></canvas></div>
    </div>
    <div class="card">
      <h3>Vote Legend</h3>
      <div style="font-size:0.85rem;line-height:1.8;margin:8px 0;">
        <span style="display:inline-block;width:14px;height:14px;background:#4caf50;border-radius:3px;vertical-align:middle;"></span> <b>Y</b> — Yea<br>
        <span style="display:inline-block;width:14px;height:14px;background:#ef5350;border-radius:3px;vertical-align:middle;"></span> <b>N</b> — Nay<br>
        <span style="display:inline-block;width:14px;height:14px;background:#ff9800;border-radius:3px;vertical-align:middle;"></span> <b>X</b> — Abstain<br>
        <span style="display:inline-block;width:14px;height:14px;background:#9e9e9e;border-radius:3px;vertical-align:middle;"></span> <b>A</b> — Absent
      </div>
    </div>
  </div>

  <div class="section-title" style="margin-top:24px;">Member Voting Records</div>
  <div class="grid-2" style="margin-bottom:8px;">
    <input class="search-bar" placeholder="Search members..." oninput="window._filterTable('voting-table', this.value)">
    <div class="filter-pills" id="chamber-pills">
      <span class="pill active" onclick="window._filterVoteChamber('all',this)">All</span>
      <span class="pill" onclick="window._filterVoteChamber('H',this)">House</span>
      <span class="pill" onclick="window._filterVoteChamber('S',this)">Senate</span>
    </div>
  </div>
  <div class="table-wrap" style="max-height:600px;">
    <table id="voting-table">
      <thead><tr>
        <th onclick="window._sortTable('voting-table',0)">Member</th>
        <th onclick="window._sortTable('voting-table',1)">Party</th>
        <th onclick="window._sortTable('voting-table',2)">Chamber</th>
        <th onclick="window._sortTable('voting-table',3)">Sessions</th>
        <th onclick="window._sortTable('voting-table',4)" style="min-width:150px;">Vote Breakdown</th>
        <th onclick="window._sortTable('voting-table',5)">Total</th>
        <th onclick="window._sortTable('voting-table',6)">Rate</th>
      </tr></thead>
      <tbody>${memberRows}</tbody>
    </table>
  </div>`;

  // Wire up table functions
  window._sortTable = sortTable;
  window._filterTable = filterTable;

  // Chamber filter
  window._filterVoteChamber = function(ch, el) {
    el.parentElement.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('voting-table').querySelectorAll('tbody tr').forEach(r => {
      if (r.classList.contains('bill-detail-row')) {
        r.style.display = (ch === 'all' || r.getAttribute('data-chamber') === ch) && !r.classList.contains('collapsed') ? '' : 'none';
      } else {
        r.style.display = (ch === 'all' || r.getAttribute('data-chamber') === ch) ? '' : 'none';
      }
    });
  };

  // Member vote expansion via API
  window._toggleMemberVotes = async function(memberNo) {
    const row = document.getElementById('bill-detail-' + memberNo);
    if (!row) return;
    if (row.classList.contains('collapsed')) {
      row.classList.remove('collapsed');
      if (!row.dataset.loaded) {
        const td = row.querySelector('td');
        td.innerHTML = '<div class="bill-list" style="text-align:center;padding:16px;color:var(--text2);">Loading votes...</div>';
        try {
          const resp = await fetch('/api/voting/members/' + memberNo + '/votes?per_page=100');
          const data = await resp.json();
          if (!data.results || data.results.length === 0) {
            td.innerHTML = '<div class="bill-list"><em style="color:var(--text2);">No votes found.</em></div>';
          } else {
            let h = '<div class="bill-list"><table><thead><tr><th>Bill</th><th>Session</th><th>Description</th><th>Vote</th><th>Action</th></tr></thead><tbody>';
            data.results.forEach(v => {
              const url = lisUrl(v.session, v.bill_id);
              const chipClass = v.vote === 'Y' ? 'vote-chip vote-chip-y' : v.vote === 'N' ? 'vote-chip vote-chip-n' : 'vote-chip';
              const desc = (v.bill_description || '').slice(0, 80);
              h += '<tr>';
              h += '<td><a class="bill-link" href="' + url + '" target="_blank" rel="noopener">' + (v.bill_id || '') + '</a></td>';
              h += '<td>' + sessionLabel(v.session) + '</td>';
              h += '<td style="font-size:0.75rem;max-width:300px;">' + desc + '</td>';
              h += '<td><span class="' + chipClass + '">' + v.vote + '</span></td>';
              h += '<td style="font-size:0.72rem;max-width:200px;">' + (v.action || '').slice(0, 60) + '</td>';
              h += '</tr>';
            });
            h += '</tbody></table>';
            if (data.total > data.results.length) {
              h += '<p style="font-size:0.75rem;color:var(--text2);margin-top:6px;">Showing ' + data.results.length + ' of ' + data.total + ' votes</p>';
            }
            h += '</div>';
            td.innerHTML = h;
          }
        } catch(e) {
          td.innerHTML = '<div class="bill-list"><em style="color:#ef5350;">Error loading votes.</em></div>';
        }
        row.dataset.loaded = '1';
      }
    } else {
      row.classList.add('collapsed');
    }
  };

  // Bill search
  let currentSession = '';
  const billSearchInput = document.getElementById('bill-search-input');
  const billResults = document.getElementById('bill-search-results');
  const sessionPills = container.querySelectorAll('.filter-pills .pill[data-session]');

  sessionPills.forEach(pill => {
    pill.addEventListener('click', function() {
      sessionPills.forEach(p => p.classList.remove('active'));
      this.classList.add('active');
      currentSession = this.dataset.session === 'all' ? '' : this.dataset.session;
      doBillSearch();
    });
  });

  const doBillSearch = debounce(async function() {
    const q = billSearchInput.value.trim();
    if (!q && !currentSession) { billResults.innerHTML = ''; return; }
    billResults.innerHTML = '<p style="color:var(--text2);padding:8px;">Searching...</p>';
    try {
      let url = '/api/voting/bills?per_page=50';
      if (q) url += '&q=' + encodeURIComponent(q);
      if (currentSession) url += '&session=' + currentSession;
      const resp = await fetch(url);
      const data = await resp.json();
      if (!data.results || data.results.length === 0) {
        billResults.innerHTML = '<p style="color:var(--text2);padding:8px;">No bills found.</p>';
        return;
      }
      let h = '<div class="table-wrap" style="max-height:500px;margin-top:8px;"><table><thead><tr><th>Bill</th><th>Session</th><th>Description</th><th>Yea</th><th>Nay</th><th>R</th><th>D</th></tr></thead><tbody>';
      data.results.forEach(b => {
        const url = lisUrl(b.session, b.bill_id);
        h += '<tr class="bill-search-row">';
        h += '<td><a class="bill-link" href="' + url + '" target="_blank" rel="noopener">' + b.bill_id + '</a></td>';
        h += '<td>' + sessionLabel(b.session) + '</td>';
        h += '<td style="font-size:0.75rem;max-width:300px;">' + (b.description || '').slice(0, 100) + '</td>';
        h += '<td style="color:#4caf50;font-weight:600;">' + (b.yea || 0) + '</td>';
        h += '<td style="color:#ef5350;font-weight:600;">' + (b.nay || 0) + '</td>';
        h += '<td style="font-size:0.72rem;">' + (b.r_yea||0) + 'Y/' + (b.r_nay||0) + 'N</td>';
        h += '<td style="font-size:0.72rem;">' + (b.d_yea||0) + 'Y/' + (b.d_nay||0) + 'N</td>';
        h += '</tr>';
      });
      h += '</tbody></table></div>';
      if (data.total > data.results.length) {
        h += '<p style="font-size:0.75rem;color:var(--text2);margin-top:4px;">Showing ' + data.results.length + ' of ' + data.total + ' results</p>';
      }
      billResults.innerHTML = h;
    } catch(e) {
      billResults.innerHTML = '<p style="color:#ef5350;padding:8px;">Search error.</p>';
    }
  }, 300);

  billSearchInput.addEventListener('input', doBillSearch);

  // Charts
  makeDoughnut('chart-vote-breakdown',
    ['Yea (' + totalY.toLocaleString() + ')', 'Nay (' + totalN.toLocaleString() + ')', 'Abstain (' + totalX.toLocaleString() + ')', 'Absent (' + totalA.toLocaleString() + ')'],
    [totalY, totalN, totalX, totalA],
    ['#4caf50', '#ef5350', '#ff9800', '#9e9e9e']);
}

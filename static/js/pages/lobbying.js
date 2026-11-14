import { makeDoughnut, makeHBar } from '../lib/charts.js';

let cache = null;

export async function render(container) {
  if (!cache) {
    const resp = await fetch('/data/lobbyist-registrations.json');
    cache = await resp.json();
  }

  const summary = cache.summary || {};
  const regs = cache.registrations || [];
  const discs = cache.disclosures || [];

  // Compute top principals by lobbyist count
  const principalCounts = {};
  regs.forEach(r => {
    const name = r.principal?.name || '';
    if (name) principalCounts[name] = (principalCounts[name] || 0) + 1;
  });
  const topPrincipals = Object.entries(principalCounts)
    .sort((a, b) => b[1] - a[1]).slice(0, 15);

  // Compute top lobbyists by client count
  const lobbyistCounts = {};
  regs.forEach(r => {
    const name = r.lobbyist?.name || '';
    if (name) lobbyistCounts[name] = (lobbyistCounts[name] || 0) + 1;
  });
  const topLobbyists = Object.entries(lobbyistCounts)
    .sort((a, b) => b[1] - a[1]).slice(0, 15);

  // Compute expenditures from disclosures
  const principalExp = {};
  let totalExp = 0;
  const expCategories = { entertainment: 0, gifts: 0, communications: 0, personal: 0, other: 0 };
  const compTypes = { retained: 0, employed: 0, not_compensated: 0, other: 0 };

  discs.forEach(d => {
    const exp = d.expenditures || {};
    const ent = parseFloat(exp.entertainment) || 0;
    const gifts = parseFloat(exp.gifts) || 0;
    const comm = parseFloat(exp.communications) || 0;
    const pers = parseFloat(exp.personal_reimbursement || exp.reimbursement) || 0;
    const hon = parseFloat(exp.honoraria) || 0;
    const sum = ent + gifts + comm + pers + hon;
    totalExp += sum;
    expCategories.entertainment += ent;
    expCategories.gifts += gifts;
    expCategories.communications += comm;
    expCategories.personal += pers;
    expCategories.other += hon;

    const pname = d.principal?.name || '';
    if (pname) principalExp[pname] = (principalExp[pname] || 0) + sum;
  });

  regs.forEach(r => {
    const ct = (r.compensation_type || '').toLowerCase();
    if (ct.includes('retained')) compTypes.retained++;
    else if (ct.includes('employed')) compTypes.employed++;
    else if (ct.includes('not')) compTypes.not_compensated++;
    else compTypes.other++;
  });

  const topByExp = Object.entries(principalExp)
    .sort((a, b) => b[1] - a[1]).slice(0, 25);

  function fmtMoney(n) {
    if (n >= 1000000) return '$' + (n/1000000).toFixed(1) + 'M';
    if (n >= 1000) return '$' + (n/1000).toFixed(0) + 'K';
    return '$' + n.toFixed(0);
  }

  let principalList = '';
  topPrincipals.forEach(([name, count]) => {
    principalList += `<div class="lobby-bar"><span class="lb-name" title="${name}">${name}</span><span class="lb-val">${count}</span></div>`;
  });

  let expList = '';
  topByExp.slice(0, 15).forEach(([name, amt]) => {
    expList += `<div class="lobby-bar"><span class="lb-name" title="${name}">${name}</span><span class="lb-val money">${fmtMoney(amt)}</span></div>`;
  });

  let lobbyistList = '';
  topLobbyists.forEach(([name, count]) => {
    lobbyistList += `<div class="lobby-bar"><span class="lb-name">${name}</span><span class="lb-val">${count} clients</span></div>`;
  });

  container.innerHTML = `
  <div class="section-title">Virginia Lobbyist Activity</div>
  <p style="font-size:0.85rem;color:var(--text2);">Source: Virginia Conflict of Interest and Ethics Advisory Council</p>
  <div class="stat-row">
    <div class="stat-box"><div class="num">${(summary.total_registrations || regs.length).toLocaleString()}</div><div class="label">Registrations</div></div>
    <div class="stat-box"><div class="num">${(summary.total_disclosures || discs.length).toLocaleString()}</div><div class="label">Disclosures</div></div>
    <div class="stat-box"><div class="num">${(summary.unique_lobbyists || Object.keys(lobbyistCounts).length).toLocaleString()}</div><div class="label">Unique Lobbyists</div></div>
    <div class="stat-box"><div class="num">${(summary.unique_principals || Object.keys(principalCounts).length).toLocaleString()}</div><div class="label">Unique Principals</div></div>
    <div class="stat-box"><div class="num money">${fmtMoney(totalExp)}</div><div class="label">Total Expenditures</div></div>
  </div>
  <div class="grid-2">
    <div class="card">
      <h3>Expenditure Breakdown</h3>
      <div class="chart-container"><canvas id="chart-lobby-exp"></canvas></div>
    </div>
    <div class="card">
      <h3>Compensation Types</h3>
      <div class="chart-container"><canvas id="chart-lobby-comp"></canvas></div>
    </div>
  </div>
  <div class="grid-3" style="margin-top:16px;">
    <div class="card"><h3>Top Principals by Lobbyist Count</h3><div>${principalList}</div></div>
    <div class="card"><h3>Top Principals by Expenditure</h3><div>${expList}</div></div>
    <div class="card"><h3>Top Lobbyists by Client Count</h3><div>${lobbyistList}</div></div>
  </div>
  <div class="section-title" style="margin-top:24px;">Top 25 Principals by Lobbying Expenditure</div>
  <div class="card" style="margin-top:8px;">
    <div class="chart-container-wide"><canvas id="chart-lobby-bar"></canvas></div>
  </div>`;

  makeDoughnut('chart-lobby-exp',
    ['Entertainment', 'Gifts', 'Communications', 'Personal/Reimb.', 'Other'],
    [expCategories.entertainment, expCategories.gifts, expCategories.communications, expCategories.personal, expCategories.other],
    ['#4fc3f7', '#ff9800', '#4caf50', '#9c27b0', '#ef5350']);

  makeDoughnut('chart-lobby-comp',
    ['Retained', 'Employed', 'Not Compensated', 'Other'],
    [compTypes.retained, compTypes.employed, compTypes.not_compensated, compTypes.other],
    ['#4fc3f7', '#26c6da', '#66bb6a', '#9e9e9e']);

  makeHBar('chart-lobby-bar',
    topByExp.map(([n]) => n.length > 35 ? n.slice(0, 32) + '...' : n),
    topByExp.map(([, v]) => v),
    '#4fc3f7');
}

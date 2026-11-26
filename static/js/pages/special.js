import { makeHBar } from '../lib/charts.js';

let cache = null;

/* ── helpers ───────────────────────────────────────────── */

function esc(s) { return s == null ? '' : String(s).replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

function humanKey(k) {
  return k.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
    .replace(/Fy(\d)/g, 'FY$1').replace(/Fy /g, 'FY ')
    .replace(/ Fy/g, ' FY').replace(/Hud /g, 'HUD ')
    .replace(/Oaa /g, 'OAA ').replace(/Vacs /g, 'VACS ')
    .replace(/Faa /g, 'FAA ').replace(/Apa /g, 'APA ')
    .replace(/Csb /g, 'CSB ').replace(/Eda /g, 'EDA ')
    .replace(/Pdc /g, 'PDC ').replace(/Swcd /g, 'SWCD ')
    .replace(/Aaa /g, 'AAA ').replace(/Dbhds/g, 'DBHDS')
    .replace(/Dars/g, 'DARS').replace(/Dcr /g, 'DCR ')
    .replace(/Deq /g, 'DEQ ').replace(/Epa /g, 'EPA ')
    .replace(/Srf /g, 'SRF ').replace(/Wifia/g, 'WIFIA')
    .replace(/Mwaa/g, 'MWAA').replace(/Hrsd/g, 'HRSD')
    .replace(/Nvta/g, 'NVTA').replace(/Hrtac/g, 'HRTAC')
    .replace(/Wmata/g, 'WMATA').replace(/Vre /g, 'VRE ')
    .replace(/Lihtc/g, 'LIHTC').replace(/Vhda/g, 'VHDA')
    .replace(/Samhsa/g, 'SAMHSA').replace(/Crep/g, 'CREP')
    .replace(/Vcap/g, 'VCAP').replace(/Wqif/g, 'WQIF');
}

/** Render any JSON value into HTML description-list markup */
function renderValue(val, depth) {
  if (val == null) return '<span class="sd-muted">—</span>';
  if (typeof val === 'boolean') return val ? 'Yes' : 'No';
  if (typeof val === 'number') return String(val);
  if (typeof val === 'string') return esc(val);
  if (Array.isArray(val)) {
    return '<ul class="sd-list">' + val.map(v =>
      '<li>' + (typeof v === 'object' && v !== null ? renderObj(v, depth + 1) : renderValue(v, depth + 1)) + '</li>'
    ).join('') + '</ul>';
  }
  if (typeof val === 'object') return renderObj(val, depth + 1);
  return esc(String(val));
}

function renderObj(obj, depth) {
  if (!obj || typeof obj !== 'object') return renderValue(obj, depth);
  const keys = Object.keys(obj);
  if (!keys.length) return '<span class="sd-muted">—</span>';
  if (depth > 3) {
    // flatten deep nesting into a comma-separated string
    return keys.map(k => `<strong>${humanKey(k)}:</strong> ${esc(String(obj[k]))}`).join('; ');
  }
  return '<dl class="sd-dl sd-dl-' + Math.min(depth, 2) + '">' +
    keys.map(k => {
      const v = obj[k];
      return `<dt>${humanKey(k)}</dt><dd>${renderValue(v, depth)}</dd>`;
    }).join('') +
    '</dl>';
}

/* dual-office status → badge */
const dualLabels = {
  required:            ['Required', '#4caf50'],
  prohibited:          ['Prohibited', '#ef5350'],
  permitted_but_limited: ['Limited', '#ffa726'],
  permitted_and_expected: ['Expected', '#66bb6a'],
  explicitly_permitted:  ['Permitted', '#26c6da'],
  not_required_but_officials_by_nature: ['Officials by Nature', '#9ccc65'],
  permitted_for_general_but_prohibited_for_mwaa: ['Mixed', '#ffa726'],
};

function dualBadge(status) {
  const [label, bg] = dualLabels[status] || [humanKey(status || ''), '#878787'];
  return `<span class="sd-badge" style="background:${bg}">${label}</span>`;
}

function getLeader(e) {
  return e.executive_director || e.superintendent || e.executive_leader || e.board_chair || e.chair || e.authority_board_chair || '—';
}
function getLocalities(e) {
  const locs = e.member_localities || e.localities_served || e.counties_served || e.service_area || e.locality || '';
  if (Array.isArray(locs)) return locs.length + ' localities';
  if (typeof locs === 'object' && locs !== null) {
    const all = [].concat(locs.counties || [], locs.cities || []);
    return all.length ? all.length + ' localities' : locs.total ? locs.total + ' localities' : '—';
  }
  return locs || '—';
}
function getWebsite(e) {
  return e.website ? `<a href="${esc(e.website)}" target="_blank" rel="noopener" class="sd-link">${esc(e.website.replace(/^https?:\/\/(www\.)?/, ''))}</a>` : '—';
}

/* ── governance panel builder ──────────────────────────── */

function buildGovernancePanel(gov) {
  if (!gov) return '';
  const doh = gov.dual_office_holding || {};
  const term = gov.term_of_service || {};
  const comp = gov.compensation || {};
  const appt = gov.board_appointment || {};
  const exec = gov.executive_selection || {};
  const statute = gov.enabling_statute || '';
  const polSub = gov.political_subdivision;

  // quick facts row
  let facts = '';
  if (doh.status) facts += `<div class="stat-box"><div class="num">${dualBadge(doh.status)}</div><div class="label">Dual Office</div></div>`;
  if (term.length || term.elected_official_members || term.most_members) {
    const t = term.length || term.elected_official_members || term.most_members || '';
    facts += `<div class="stat-box"><div class="num sd-num-sm">${esc(t)}</div><div class="label">Term</div></div>`;
  }
  if (polSub != null) {
    facts += `<div class="stat-box"><div class="num">${polSub ? '<span style="color:#4caf50">Yes</span>' : '<span style="color:#ef5350">No</span>'}</div><div class="label">Political Subdivision</div></div>`;
  }

  let html = '';
  if (facts) html += `<div class="stat-row">${facts}</div>`;

  html += '<div class="sd-panels">';

  // statute
  if (statute) html += `<div class="sd-kv"><span class="sd-kv-label">Enabling Statute</span><span class="sd-kv-value">${esc(statute)}</span></div>`;

  // appointment
  if (Object.keys(appt).length) {
    html += `<div class="sd-section-label">Board Appointment</div>` + renderObj(appt, 0);
  }

  // terms
  if (Object.keys(term).length) {
    html += `<div class="sd-section-label">Term of Service</div>` + renderObj(term, 0);
  }

  // compensation
  if (Object.keys(comp).length) {
    html += `<div class="sd-section-label">Compensation</div>` + renderObj(comp, 0);
  }

  // dual office
  if (Object.keys(doh).length) {
    html += `<div class="sd-section-label">Dual Office Holding</div>` + renderObj(doh, 0);
  }

  // exec selection
  if (Object.keys(exec).length) {
    html += `<div class="sd-section-label">Executive Selection</div>` + renderObj(exec, 0);
  }

  // any remaining keys
  const shown = new Set(['enabling_statute','political_subdivision','political_subdivision_note','board_appointment','term_of_service','compensation','dual_office_holding','executive_selection']);
  Object.keys(gov).forEach(k => {
    if (shown.has(k)) return;
    html += `<div class="sd-section-label">${humanKey(k)}</div>` + renderValue(gov[k], 0);
  });

  html += '</div>';
  return html;
}

/* ── budget panel builder ──────────────────────────────── */

function buildBudgetPanel(bud) {
  if (!bud) return '';
  let html = '<div class="sd-panels">';
  Object.keys(bud).forEach(k => {
    html += `<div class="sd-section-label">${humanKey(k)}</div>` + renderValue(bud[k], 0);
  });
  html += '</div>';
  return html;
}

/* ── main render ───────────────────────────────────────── */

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

  let sections = '';
  catKeys.forEach((key, idx) => {
    const cat = catDict[key];
    const catName = cat.label || key.replace(/_/g, ' ');
    const catId = 'special-' + key;
    const entities = cat.entities || [];
    const count = cat.count || entities.length;
    const gov = cat.governance_detail || null;
    const bud = cat.budget_profile || null;

    // entity rows
    let rows = '';
    entities.forEach(e => {
      rows += `<tr><td>${esc(e.name || '')}</td><td>${esc(getLeader(e))}</td><td>${getLocalities(e)}</td><td>${getWebsite(e)}</td></tr>`;
    });

    // sub-tabs: Governance | Budget | Entities
    const tabGovId  = catId + '-gov';
    const tabBudId  = catId + '-bud';
    const tabEntId  = catId + '-ent';
    const tabPrefix = catId + '-tab';

    const govHtml = gov ? buildGovernancePanel(gov) : '<p class="sd-muted">No governance data available.</p>';
    const budHtml = bud ? buildBudgetPanel(bud)     : '<p class="sd-muted">No budget data available.</p>';

    sections += `
    <div class="collapsible-header" onclick="window._toggleCollapsible('${catId}', this)">
      <span style="display:flex;align-items:center;gap:8px;">
        <span class="sd-cat-dot" style="background:${colors[idx]}"></span>
        ${esc(catName)} <span class="sd-count-chip">${count}</span>
      </span>
      <span class="arrow">&#9654;</span>
    </div>
    <div class="collapsible-body" id="${catId}">
      <div class="sd-tab-bar" id="${tabPrefix}">
        <button class="sd-tab active" data-panel="${tabGovId}" onclick="window._sdTab('${tabPrefix}','${tabGovId}',this)">Governance</button>
        <button class="sd-tab" data-panel="${tabBudId}" onclick="window._sdTab('${tabPrefix}','${tabBudId}',this)">Budget</button>
        <button class="sd-tab" data-panel="${tabEntId}" onclick="window._sdTab('${tabPrefix}','${tabEntId}',this)">Entities (${count})</button>
      </div>
      <div class="sd-tab-panel active" id="${tabGovId}">${govHtml}</div>
      <div class="sd-tab-panel" id="${tabBudId}">${budHtml}</div>
      <div class="sd-tab-panel" id="${tabEntId}">
        <div class="table-wrap">
          <table><thead><tr><th>Entity</th><th>Leadership</th><th>Localities</th><th>Website</th></tr></thead>
          <tbody>${rows}</tbody></table>
        </div>
      </div>
    </div>`;
  });

  const totalEntities = counts.reduce((a, b) => a + b, 0);

  container.innerHTML = `
  <div class="section-title">Special Districts & Authorities</div>
  <p style="font-size:0.85rem;color:var(--text2);">${totalEntities} entities across ${catKeys.length} categories &mdash; schema ${esc(cache.schema || '')} &bull; generated ${esc(cache.generated || '')}</p>
  <div class="card" style="margin:16px 0;">
    <h3>Entities by Category</h3>
    <div class="chart-container-wide"><canvas id="chart-special-bar"></canvas></div>
  </div>
  ${sections}`;

  /* toggle collapsible categories */
  window._toggleCollapsible = function(id, header) {
    const body = document.getElementById(id);
    if (!body) return;
    body.classList.toggle('open');
    header.classList.toggle('open');
  };

  /* sub-tab switching */
  window._sdTab = function(barId, panelId, btn) {
    const bar = document.getElementById(barId);
    if (!bar) return;
    // deactivate siblings
    bar.querySelectorAll('.sd-tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    // show/hide panels
    const parent = bar.parentElement;
    parent.querySelectorAll(':scope > .sd-tab-panel').forEach(p => p.classList.remove('active'));
    const panel = document.getElementById(panelId);
    if (panel) panel.classList.add('active');
  };

  makeHBar('chart-special-bar', labels, counts, colors);
}

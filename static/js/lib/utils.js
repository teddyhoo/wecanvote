// Shared utility functions

const DEM = '#2166ac', REP = '#b2182b', IND = '#878787', NPC = '#35978f', NCC = '#bdbdbd';

export { DEM, REP, IND, NPC, NCC };

export function partyColor(party) {
  const map = { D: DEM, R: REP, I: IND, NP: NPC, NC: NCC };
  return map[party] || NCC;
}

export function partyClass(party) {
  if (party === 'D') return 'dem';
  if (party === 'R') return 'rep';
  return 'unk';
}

export function sessionLabel(code) {
  if (!code) return '';
  const yr = '20' + code.slice(0, 2);
  const suffix = code.length === 3 && code[2] === '2' ? ' (special)' : '';
  return yr + suffix;
}

export function lisUrl(sessionCode, billId) {
  if (!sessionCode || !billId) return '#';
  const lisSession = sessionCode.length === 3 ? '20' + sessionCode : sessionCode;
  return 'https://lis.virginia.gov/bill-details/' + lisSession + '/' + billId;
}

export function formatNumber(n) {
  if (typeof n !== 'number') return n;
  return n.toLocaleString();
}

export function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

export function debounce(fn, ms = 300) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

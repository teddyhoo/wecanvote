// Table sorting and filtering utilities

export function sortTable(tableId, colIdx) {
  const table = document.getElementById(tableId);
  if (!table) return;
  const tbody = table.querySelector('tbody');
  const rows = Array.from(tbody.querySelectorAll('tr:not(.bill-detail-row):not(.deviant-expand-row)'));
  const th = table.querySelectorAll('th')[colIdx];

  // Determine sort direction
  const currentDir = th.dataset.sortDir || 'asc';
  const newDir = currentDir === 'asc' ? 'desc' : 'asc';

  // Reset all headers
  table.querySelectorAll('th').forEach(h => { delete h.dataset.sortDir; });
  th.dataset.sortDir = newDir;

  rows.sort((a, b) => {
    let aVal = a.cells[colIdx]?.textContent.trim() || '';
    let bVal = b.cells[colIdx]?.textContent.trim() || '';

    // Try numeric
    const aNum = parseFloat(aVal.replace(/[,%$]/g, ''));
    const bNum = parseFloat(bVal.replace(/[,%$]/g, ''));
    if (!isNaN(aNum) && !isNaN(bNum)) {
      return newDir === 'asc' ? aNum - bNum : bNum - aNum;
    }
    // String compare
    return newDir === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
  });

  // Rebuild tbody — for each sorted row, also move its detail row if any
  rows.forEach(row => {
    tbody.appendChild(row);
    // Check for detail/expand row immediately after
    const next = row.nextElementSibling;
    if (next && (next.classList.contains('bill-detail-row') || next.classList.contains('deviant-expand-row'))) {
      tbody.appendChild(next);
    }
  });
}

export function filterTable(tableId, query) {
  const q = query.toLowerCase();
  const rows = document.getElementById(tableId)?.querySelectorAll('tbody tr');
  if (!rows) return;
  rows.forEach(r => {
    if (r.classList.contains('bill-detail-row') || r.classList.contains('deviant-expand-row')) return;
    r.style.display = r.textContent.toLowerCase().includes(q) ? '' : 'none';
  });
}

export function filterLocalities(listId, query) {
  const q = query.toLowerCase();
  const cards = document.getElementById(listId)?.querySelectorAll('.locality-card');
  if (!cards) return;
  cards.forEach(c => {
    const name = c.getAttribute('data-name') || '';
    c.style.display = name.includes(q) ? '' : 'none';
  });
}

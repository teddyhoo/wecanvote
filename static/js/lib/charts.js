// Chart.js wrapper functions

export function makeDoughnut(canvasId, labels, data, colors) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return null;
  return new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{ data: data, backgroundColor: colors, borderWidth: 0 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      cutout: '55%',
      plugins: {
        legend: { position: 'bottom', labels: { font: { size: 11 }, padding: 8, usePointStyle: true } },
        datalabels: {
          color: '#fff',
          font: { weight: 'bold', size: 13 },
          formatter: function(value) { return value; }
        }
      }
    }
  });
}

export function makeStackedBar(canvasId, labels, datasets, indexAxis) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return null;
  return new Chart(ctx, {
    type: 'bar',
    data: { labels: labels, datasets: datasets },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      indexAxis: indexAxis || 'x',
      scales: {
        x: { stacked: true, grid: { display: false } },
        y: { stacked: true, grid: { display: false } }
      },
      plugins: {
        legend: { position: 'bottom', labels: { font: { size: 11 }, padding: 8 } },
        datalabels: {
          color: '#fff',
          font: { weight: 'bold', size: 10 },
          formatter: function(value) { return value > 0 ? value : ''; }
        }
      }
    }
  });
}

export function makeHBar(canvasId, labels, data, color) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return null;
  const colors = Array.isArray(color) ? color : Array(labels.length).fill(color);
  return new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{ data: data, backgroundColor: colors, borderWidth: 0 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      indexAxis: 'y',
      scales: {
        x: { grid: { display: false }, beginAtZero: true },
        y: { grid: { display: false } }
      },
      plugins: {
        legend: { display: false },
        datalabels: {
          anchor: 'end',
          align: 'end',
          color: function(ctx) { return ctx.dataset.backgroundColor?.[ctx.dataIndex] || '#b0b0b0'; },
          font: { weight: 'bold', size: 11 },
          formatter: function(value) { return value > 0 ? value.toLocaleString() : ''; }
        }
      }
    }
  });
}

export function makeBarChart(canvasId, labels, data, backgroundColor, opts = {}) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return null;
  return new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{ data: data, backgroundColor: backgroundColor, borderWidth: 0 }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: { display: false },
        datalabels: {
          color: '#fff',
          font: { weight: 'bold', size: 11 },
          formatter: function(v) { return v > 0 ? v : ''; }
        }
      },
      scales: {
        x: { grid: { display: false }, title: opts.xTitle ? { display: true, text: opts.xTitle, color: '#b0b0b0' } : undefined },
        y: { grid: { display: false }, beginAtZero: true, title: opts.yTitle ? { display: true, text: opts.yTitle, color: '#b0b0b0' } : undefined }
      }
    }
  });
}

// Destroy all existing chart instances on canvas elements within a container
export function destroyCharts(container) {
  if (!container) return;
  const canvases = container.querySelectorAll('canvas');
  canvases.forEach(c => {
    const chartInstance = Chart.getChart(c);
    if (chartInstance) chartInstance.destroy();
  });
}

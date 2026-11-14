let mapInstance = null;
let localityGroup = null;
let localityLayers = {};
let overlayLayers = {};

export async function render(container) {
  container.innerHTML = `
  <div class="section-title">Interactive Map</div>
  <div class="map-container">
    <div class="map-sidebar">
      <div class="map-search-wrap">
        <input class="search-bar map-search" id="map-search" placeholder="Search locality..." oninput="window._mapSearch(this.value)">
        <div id="map-search-results" class="map-search-results"></div>
      </div>
      <div class="map-layers">
        <div class="map-layer-title">Layers</div>
        <label class="map-layer-opt"><input type="checkbox" id="layer-localities" checked onchange="window._toggleMapLayer('localities')"> Localities</label>
        <label class="map-layer-opt"><input type="checkbox" id="layer-circuits" onchange="window._toggleMapLayer('circuits')"> Judicial Circuits</label>
        <label class="map-layer-opt"><input type="checkbox" id="layer-districts" onchange="window._toggleMapLayer('districts')"> Judicial Districts</label>
      </div>
      <div class="map-legend">
        <div class="map-layer-title">Party Colors</div>
        <div class="map-legend-item"><span class="map-legend-swatch" style="background:#2166ac;"></span> Democrat</div>
        <div class="map-legend-item"><span class="map-legend-swatch" style="background:#b2182b;"></span> Republican</div>
        <div class="map-legend-item"><span class="map-legend-swatch" style="background:#878787;"></span> Independent</div>
        <div class="map-legend-item"><span class="map-legend-swatch" style="background:#35978f;"></span> Nonpartisan</div>
        <div class="map-legend-item"><span class="map-legend-swatch" style="background:#bdbdbd;"></span> Not Confirmed</div>
      </div>
    </div>
    <div id="leaflet-map"></div>
  </div>`;

  // Load data
  const [geoResp, infoResp] = await Promise.all([
    fetch('/data/va-geo.json').then(r => r.ok ? r.json() : null),
    fetch('/data/map-info.json').then(r => r.ok ? r.json() : null),
  ]);

  const geoData = geoResp;
  const mapInfo = infoResp || {};

  const partyFills = {D:'#2166ac',R:'#b2182b',I:'#878787',NP:'#35978f',NC:'#bdbdbd'};
  const catPalette = ['#8dd3c7','#ffffb3','#bebada','#fb8072','#80b1d3','#fdb462','#b3de69','#fccde5','#d9d9d9','#bc80bd','#ccebc5','#ffed6f'];

  function lsadType(code) { return code === '25' ? 'city' : 'county'; }

  function dominantColor(partyStr) {
    if (!partyStr) return '#bdbdbd';
    const parts = partyStr.split(' ');
    let best = '', bestN = 0;
    parts.forEach(p => {
      const m = p.match(/^(\d+)(\w+)$/);
      if (m && parseInt(m[1]) > bestN) { bestN = parseInt(m[1]); best = m[2]; }
    });
    return partyFills[best] || '#bdbdbd';
  }

  // Destroy previous map
  if (mapInstance) { mapInstance.remove(); mapInstance = null; }
  localityGroup = null;
  localityLayers = {};
  overlayLayers = {};

  // Init map after a tick to ensure DOM is ready
  await new Promise(r => setTimeout(r, 100));

  const mapDiv = document.getElementById('leaflet-map');
  if (!mapDiv) return;

  mapInstance = L.map('leaflet-map', { zoomSnap: 0.5 });
  mapInstance.attributionControl.addAttribution('Census Bureau TIGER/Line');

  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
  const tileUrl = isDark
    ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
    : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';
  const tileLayer = L.tileLayer(tileUrl, {
    attribution: '&copy; CARTO &copy; OSM',
    subdomains: 'abcd', maxZoom: 19
  }).addTo(mapInstance);

  if (geoData && geoData.features) {
    localityGroup = L.geoJSON(geoData, {
      style: function(feature) {
        const p = feature.properties;
        const key = p.BASENAME + '|' + lsadType(p.LSADC);
        const info = mapInfo[key];
        const fill = info ? dominantColor(info.p) : '#bdbdbd';
        return { fillColor: fill, fillOpacity: 0.35, weight: 1, color: '#ffffff', opacity: 0.8 };
      },
      onEachFeature: function(feature, layer) {
        const p = feature.properties;
        const key = p.BASENAME + '|' + lsadType(p.LSADC);
        localityLayers[key] = layer;

        layer.on('click', function() {
          const info = mapInfo[key];
          const name = p.BASENAME;
          const typeLabel = lsadType(p.LSADC) === 'city' ? 'City' : 'County';
          if (!info) { layer.bindPopup('<b>' + name + ' ' + typeLabel + '</b><br>No data').openPopup(); return; }

          let h = '<div style="font-size:13px;line-height:1.4;">';
          h += '<b style="font-size:15px;">' + name + ' ' + typeLabel + '</b><br>';
          if (info.b) {
            h += info.b + ' &middot; ' + info.s + ' seats &middot; ' + (info.p || '') + '<br>';
            if (info.m) {
              info.m.forEach(m => { h += m[0] + ' (' + m[1] + ')<br>'; });
              if (info.mt) h += '<i>+ ' + (info.mt - info.m.length) + ' more</i><br>';
            }
          }
          if (info.o && info.o.length) {
            h += '<hr style="border:0;border-top:1px solid #555;margin:4px 0;">';
            info.o.forEach(o => { h += o[0] + ': ' + o[1] + ' (' + o[2] + ')<br>'; });
          }
          if (info.sc) {
            h += '<hr style="border:0;border-top:1px solid #555;margin:4px 0;">';
            h += 'School Board: ' + info.sc.method + ', ' + info.sc.seats + ' seats<br>';
          }
          h += '</div>';
          layer.bindPopup(h, { maxWidth: 350 }).openPopup();
        });

        layer.on('mouseover', function() { layer.setStyle({ weight: 3, color: '#4fc3f7' }); });
        layer.on('mouseout', function() { localityGroup.resetStyle(layer); });
      }
    }).addTo(mapInstance);
    mapInstance.fitBounds(localityGroup.getBounds(), { padding: [20, 20] });
  } else {
    mapInstance.setView([37.5, -79.0], 7);
  }

  // Theme observer for tile swap
  const observer = new MutationObserver(mutations => {
    mutations.forEach(m => {
      if (m.attributeName === 'data-theme' && mapInstance && tileLayer) {
        const nowDark = document.documentElement.getAttribute('data-theme') === 'dark';
        tileLayer.setUrl(nowDark
          ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
          : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png');
      }
    });
  });
  observer.observe(document.documentElement, { attributes: true });

  // Search
  window._mapSearch = function(query) {
    const resultsEl = document.getElementById('map-search-results');
    if (!query || query.length < 2) { resultsEl.innerHTML = ''; resultsEl.style.display = 'none'; return; }
    const q = query.toLowerCase();
    const matches = Object.keys(mapInfo).filter(k => k.toLowerCase().includes(q)).slice(0, 8);
    if (!matches.length) { resultsEl.innerHTML = '<div class="map-sr-item">No results</div>'; resultsEl.style.display = 'block'; return; }
    resultsEl.innerHTML = matches.map(key => {
      const parts = key.split('|');
      const label = parts[0] + ' ' + (parts[1] === 'city' ? 'City' : 'County');
      return '<div class="map-sr-item" onclick="window._mapZoom(\'' + key + '\')">' + label + '</div>';
    }).join('');
    resultsEl.style.display = 'block';
  };

  window._mapZoom = function(key) {
    const layer = localityLayers[key];
    if (layer && mapInstance) {
      mapInstance.flyToBounds(layer.getBounds(), { padding: [30, 30], maxZoom: 11 });
      layer.fire('click');
    }
    document.getElementById('map-search-results').style.display = 'none';
    document.getElementById('map-search').value = '';
  };

  // Layer toggle
  window._toggleMapLayer = function(type) {
    if (!mapInstance) return;
    const cb = document.getElementById('layer-' + type);
    if (!cb) return;
    if (type === 'localities') {
      if (cb.checked) mapInstance.addLayer(localityGroup);
      else mapInstance.removeLayer(localityGroup);
      return;
    }
    if (!cb.checked) {
      if (overlayLayers[type]) { mapInstance.removeLayer(overlayLayers[type]); delete overlayLayers[type]; }
      return;
    }
    if (type === 'circuits' || type === 'districts') {
      const layerGrp = L.layerGroup();
      const numField = type === 'circuits' ? 'ci' : 'di';
      geoData.features.forEach(feat => {
        const fp = feat.properties;
        const fkey = fp.BASENAME + '|' + lsadType(fp.LSADC);
        const finfo = mapInfo[fkey];
        if (!finfo || !finfo[numField]) return;
        const num = finfo[numField];
        const color = catPalette[(num - 1) % catPalette.length];
        const ov = L.geoJSON(feat, { style: { fillColor: color, fillOpacity: 0.25, weight: 2, color: color, opacity: 0.7 } });
        ov.bindTooltip((type === 'circuits' ? 'Circuit ' : 'District ') + num, { sticky: true });
        layerGrp.addLayer(ov);
      });
      layerGrp.addTo(mapInstance);
      overlayLayers[type] = layerGrp;
    }
  };
}

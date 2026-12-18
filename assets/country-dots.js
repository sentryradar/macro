(function () {
  const canvas = document.getElementById("hero-country-dots") || document.getElementById("hero-globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");

  const SAMPLE_W = 420;
  const SAMPLE_H = 300;
  const offCanvas = document.createElement("canvas");
  offCanvas.width = SAMPLE_W;
  offCanvas.height = SAMPLE_H;
  const offCtx = offCanvas.getContext("2d", { willReadFrequently: true });

  const WORLD_POLYS = [
    [[71,-156],[70,-140],[69,-124],[68,-100],[64,-84],[61,-78],[58,-64],[53,-56],[47,-53],[45,-61],[44,-66],[41,-70],[40,-74],[37,-76],[35,-75.5],[32,-80.8],[26,-80.1],[25,-81],[29,-83],[30,-88],[29,-95],[26,-97],[21,-97],[19,-96],[21,-90],[21,-87],[18,-88],[15,-84],[11,-83.5],[9,-80],[8,-78],[8,-83],[11,-86],[14,-92],[16,-95],[18,-103],[22,-106],[28,-111],[31,-114],[24,-110],[29,-115],[33,-118],[38,-123],[43,-124.5],[48,-124.5],[52,-128],[57,-135],[60,-146],[59,-152],[55,-162],[59,-165],[64,-166],[66,-162],[69,-163]],
    [[82,-32],[81,-18],[76,-19],[70,-22],[65,-39],[60,-44],[64,-52],[70,-54],[76,-68],[81,-56]],
    [[12,-72],[11,-63],[9,-60],[5,-52],[1,-49],[-4,-38],[-8,-35],[-14,-39],[-22,-41],[-24,-46],[-32,-52],[-38,-57],[-43,-65],[-51,-69],[-55,-67],[-54,-73],[-46,-75],[-38,-73.5],[-30,-71.5],[-20,-70],[-14,-76],[-5,-81],[2,-79],[9,-77]],
    [[36,-9],[38,-9.5],[43,-9],[43.5,-2],[47,-3],[48.5,-4.5],[50,2],[53,5],[54,9],[57,9],[55,13],[59,5],[63,7],[69,16],[71,26],[69,32],[67,42],[68,60],[60,60],[54,58],[47,48],[44,40],[42,42],[41,29],[38,24],[37,22],[40,19],[45,13],[42,16],[38,16],[39,12],[44,9],[43,4],[41,2],[37,-2],[36,-5.5]],
    [[58.6,-5],[58.5,-3],[57,-2],[55,-1.5],[52.8,1.7],[51.2,1.4],[50.1,-5.5],[52,-5],[54.5,-3.5],[56.5,-6]],
    [[36,-6],[37,10],[33,12],[31,20],[31.5,32],[26,34.5],[16,40],[11,51],[4,47],[-4,40],[-14,41],[-26,33],[-34.5,20],[-33,18],[-23,14.5],[-12,13.5],[-2,9.5],[4,9],[5,2],[5,-8],[12,-17],[21,-17],[28,-13],[34,-7]],
    [[41,29],[42,41],[44,40],[47,48],[54,58],[68,60],[72,72],[75,100],[73,128],[70,155],[68,178],[65,178],[60,166],[52,156],[56,160],[60,150],[58,140],[54,137],[52,141],[46,138],[42.5,130.7],[40.1,124.4],[38.9,121.6],[40,119.5],[38.5,117.7],[37.5,122.4],[35.5,119.8],[32,121.8],[30,121.5],[26,119.8],[22.4,114.2],[20.5,110.2],[21.5,108],[17,107.2],[11,109.2],[9,105],[13.5,100.5],[7,101.5],[1.4,103.8],[7,98.5],[16.5,97],[22,91.8],[20,86.5],[13,80.3],[8.1,77.5],[15,74],[21,72.5],[24.8,67],[25.5,57],[26.5,56],[24,54],[22.5,59.8],[13,45],[15,41],[28,34.5],[31.5,32.5],[36,36],[36.5,27],[40,26]],
    [[42.9,129.9],[42.3,130.7],[41.7,129.8],[40.0,127.9],[39.1,127.4],[37.8,128.9],[36.1,129.5],[35.1,129.1],[34.3,126.5],[36.7,126.2],[37.7,126.5],[38.1,124.9],[40.1,124.4],[41.5,126.7],[42.0,128.1]],
    [[45.4,141.9],[44.1,145.2],[42.8,144.4],[41.5,141.0],[42.5,139.9],[44.2,141.5]],
    [[41.4,141.3],[39.7,142.0],[38.2,141.5],[36.5,140.7],[35.6,140.8],[35.2,139.7],[34.6,138.2],[33.5,135.8],[34.5,135.3],[34.0,133.5],[34.0,131.0],[35.4,132.5],[35.6,135.2],[36.8,136.8],[37.9,139.0],[39.8,139.9],[41.2,140.4]],
    [[-11,142.3],[-15.5,145.3],[-24.5,152.5],[-33.8,151.3],[-37.8,149.8],[-38.5,144.8],[-35.2,138.5],[-32.0,133.5],[-33.8,122.0],[-34.2,115.1],[-28.0,114.1],[-21.8,114.1],[-17.8,122.2],[-12.4,130.8],[-12.2,136.8],[-15.5,136.2],[-17.5,140.8],[-12.0,141.8]]
  ];

  const SHAPES_DEF = {
    ALL: {
      centerLat: 16.0,
      centerLon: 12.0,
      yScale: 1.48,
      capital: null,
      fixedDots: [],
      polys: WORLD_POLYS
    },
    KR: {
      centerLat: 38.05,
      centerLon: 127.85,
      yScale: 1.0,
      capital: { lat: 37.57, lon: 126.98 },
      fixedDots: [
        { lat: 37.50, lon: 130.86 },
        { lat: 37.24, lon: 131.86 }
      ],
      polys: [
        [
          [34.30,126.48],[34.58,126.18],[34.88,126.38],[35.28,126.42],[35.62,126.48],
          [35.98,126.62],[36.38,126.48],[36.74,126.14],[36.96,126.42],[37.24,126.62],
          [37.54,126.64],[37.76,126.44],[37.94,125.52],[38.12,124.92],[38.48,125.06],
          [38.74,125.18],[39.12,125.14],[39.50,124.76],[39.84,124.38],[40.06,124.42],
          [40.48,125.18],[40.82,125.86],[41.45,126.68],[41.78,126.94],[41.45,127.60],
          [42.02,128.08],[42.45,128.98],[42.96,129.92],[42.58,130.52],[42.28,130.68],
          [41.76,129.82],[41.22,129.68],[40.70,129.20],[40.18,128.48],[39.96,127.85],
          [39.52,127.52],[39.15,127.45],[38.82,127.95],[38.62,128.35],[38.18,128.62],
          [37.75,128.92],[37.38,129.24],[37.05,129.42],[36.48,129.44],[36.05,129.58],
          [35.80,129.50],[35.50,129.42],[35.12,129.12],[34.96,128.72],[34.82,128.55],
          [34.92,128.08],[34.72,127.72],[34.56,127.42],[34.48,127.15],[34.34,126.78]
        ],
        [
          [33.52,126.52],[33.50,126.82],[33.42,126.94],[33.25,126.82],[33.20,126.52],
          [33.24,126.24],[33.36,126.16],[33.46,126.28]
        ]
      ]
    },
    US: {
      centerLat: 39.0,
      centerLon: -96.5,
      yScale: 1.0,
      capital: { lat: 38.90, lon: -77.04 },
      fixedDots: [],
      polys: [
        [
          [48.4,-124.7],[48.2,-122.7],[47.5,-122.4],[48.9,-122.8],[49.0,-116.0],
          [49.0,-104.0],[49.0,-95.2],[49.3,-95.1],[48.6,-93.3],[48.0,-89.6],
          [46.8,-92.1],[46.8,-90.5],[47.4,-88.0],[46.5,-84.4],[45.8,-84.7],
          [45.1,-83.4],[43.0,-82.4],[42.3,-83.0],[41.7,-83.5],[41.5,-81.7],
          [42.9,-78.9],[43.3,-79.0],[44.1,-76.3],[45.0,-74.8],[45.0,-71.5],
          [47.3,-68.3],[46.9,-67.8],[44.9,-67.0],[43.7,-70.2],[42.4,-71.0],
          [41.7,-70.0],[41.5,-71.4],[41.0,-71.9],[40.5,-74.0],[38.9,-74.9],
          [38.8,-75.1],[37.0,-76.0],[35.2,-75.5],[33.9,-78.0],[32.8,-79.9],
          [32.0,-80.8],[30.3,-81.4],[28.5,-80.6],[25.8,-80.1],[25.1,-81.1],
          [26.6,-82.2],[27.8,-82.7],[29.8,-83.6],[29.7,-85.0],[30.2,-88.0],
          [29.0,-89.2],[29.7,-93.8],[29.3,-94.8],[27.8,-97.1],[26.0,-97.1],
          [27.5,-99.5],[29.4,-101.0],[29.0,-103.1],[31.8,-106.5],[31.3,-111.0],
          [32.7,-114.7],[32.5,-117.1],[34.4,-120.5],[36.8,-121.8],[37.8,-122.5],
          [40.4,-124.4],[42.8,-124.6],[46.2,-124.1]
        ]
      ]
    },
    JP: {
      centerLat: 37.5,
      centerLon: 137.5,
      yScale: 1.0,
      capital: { lat: 35.68, lon: 139.69 },
      fixedDots: [],
      polys: [
        [
          [45.5,141.9],[44.3,143.4],[44.3,145.3],[43.3,145.8],[43.0,144.4],
          [41.9,143.2],[42.6,141.6],[42.3,141.0],[41.8,140.7],[41.4,140.1],
          [42.5,139.8],[43.3,140.5],[43.2,141.3],[43.9,141.6]
        ],
        [
          [41.5,140.9],[40.5,141.5],[39.6,142.0],[38.4,141.3],[38.2,141.0],
          [37.0,141.0],[35.7,140.9],[34.9,139.9],[35.5,139.8],[35.2,139.7],
          [34.6,138.9],[34.6,138.2],[34.6,137.0],[35.0,136.7],[33.4,135.8],
          [34.2,135.1],[34.7,135.4],[34.6,134.8],[34.5,133.9],[34.3,132.4],
          [33.9,130.9],[34.4,131.4],[35.5,133.0],[35.5,134.2],[35.5,135.3],
          [35.7,136.0],[36.6,136.6],[37.5,137.3],[36.8,137.2],[37.9,139.0],
          [38.9,139.8],[39.9,139.7],[41.2,140.3]
        ],
        [
          [34.2,134.6],[33.9,134.7],[33.2,134.2],[33.5,133.5],[32.7,133.0],
          [33.2,132.5],[33.3,132.0],[33.8,132.7],[34.1,133.0],[34.3,134.0]
        ],
        [
          [33.9,130.9],[33.2,131.6],[32.9,131.9],[31.9,131.4],[31.4,131.3],
          [31.4,131.1],[31.0,130.7],[31.6,130.6],[31.2,130.5],[32.4,130.2],
          [32.7,130.3],[32.7,129.8],[33.2,129.7],[33.4,129.5],[33.6,130.4]
        ]
      ]
    },
    CN: {
      centerLat: 35.5,
      centerLon: 104.0,
      yScale: 1.0,
      capital: { lat: 39.90, lon: 116.40 },
      fixedDots: [],
      polys: [
        [
          [53.5,122.0],[52.0,126.5],[50.2,127.5],[48.4,134.8],[45.0,133.2],
          [42.6,130.6],[41.5,129.0],[40.1,124.4],[38.8,121.2],[39.8,122.2],
          [40.6,120.8],[39.9,119.5],[38.5,117.7],[37.6,119.0],[37.5,122.6],
          [36.1,120.4],[35.5,119.6],[34.4,119.9],[32.0,121.9],[30.8,121.8],
          [30.0,121.6],[28.5,121.6],[26.1,119.8],[24.4,118.1],[22.4,114.2],
          [21.5,111.5],[20.3,110.4],[21.2,109.7],[21.5,108.0],[22.5,103.5],
          [21.4,100.2],[24.2,97.8],[28.0,96.5],[27.8,92.0],[28.0,88.0],
          [30.5,82.0],[32.5,79.0],[35.5,77.5],[36.8,75.0],[40.0,74.0],
          [42.2,78.5],[44.8,80.5],[46.8,83.0],[48.5,87.0],[46.5,91.0],
          [42.8,96.5],[41.8,103.0],[44.8,111.5],[47.5,115.5],[49.8,117.5]
        ],
        [
          [20.1,110.3],[19.6,111.0],[18.6,110.4],[18.2,109.5],[18.8,108.6],[19.7,109.1]
        ]
      ]
    },
    EU: {
      centerLat: 49.0,
      centerLon: 10.5,
      yScale: 1.0,
      capital: { lat: 50.85, lon: 4.35 },
      fixedDots: [],
      polys: [
        [
          [37.0,-9.0],[38.7,-9.5],[41.1,-8.7],[42.9,-9.3],[43.4,-8.4],
          [43.5,-3.8],[43.3,-1.8],[44.6,-1.2],[46.2,-1.2],[47.7,-3.5],
          [48.4,-4.8],[48.8,-3.0],[49.7,-1.9],[49.5,0.1],[51.0,1.8],
          [51.4,3.5],[53.0,4.7],[53.4,6.9],[53.9,8.7],[55.5,8.1],
          [57.7,10.6],[56.1,10.2],[54.8,9.8],[54.4,10.2],[54.5,13.7],
          [54.0,14.5],[54.4,16.5],[54.8,18.4],[54.4,19.6],[55.9,21.1],
          [57.7,21.8],[57.0,24.1],[59.4,24.7],[59.4,28.0],[57.5,27.5],
          [56.2,28.1],[54.4,23.5],[52.1,23.6],[50.0,23.0],[49.0,22.8],
          [48.4,22.2],[47.9,24.9],[48.2,26.8],[45.2,29.7],[42.0,28.0],
          [41.7,26.5],[40.9,26.0],[40.6,23.0],[39.2,23.4],[37.9,23.7],
          [36.4,22.5],[38.2,21.7],[39.7,20.0],[42.4,18.5],[44.1,15.2],
          [45.5,13.7],[45.4,12.3],[43.6,13.5],[41.1,16.9],[40.0,18.5],
          [39.8,16.5],[37.9,15.7],[38.9,16.2],[40.8,14.2],[41.9,12.2],
          [44.4,8.9],[43.7,7.3],[43.3,5.4],[42.4,3.2],[41.4,2.2],
          [39.5,-0.3],[37.6,-1.0],[36.7,-2.5],[36.0,-5.6],[36.5,-6.3]
        ],
        [
          [59.0,11.2],[61.5,12.2],[64.5,13.8],[67.5,16.5],[69.0,20.5],
          [70.1,27.9],[69.0,29.0],[65.0,30.0],[61.2,29.0],[60.5,27.8],
          [60.1,24.9],[59.8,22.9],[60.5,21.2],[63.1,21.5],[65.8,24.1],
          [63.8,20.3],[60.6,17.2],[59.3,18.1],[56.2,16.0],[55.4,13.8],
          [57.7,11.9]
        ],
        [
          [55.3,-7.4],[55.0,-6.0],[54.0,-6.2],[52.2,-6.3],[51.5,-9.8],
          [52.7,-9.6],[53.5,-10.2],[54.4,-8.4]
        ],
        [
          [38.2,15.6],[36.7,15.1],[37.6,12.4],[38.1,13.4]
        ],
        [
          [41.2,9.4],[39.1,9.5],[38.9,8.4],[40.9,8.2]
        ],
        [
          [43.0,9.4],[41.4,9.2],[41.6,8.8],[42.6,8.7]
        ],
        [
          [35.4,23.6],[35.5,25.2],[35.2,26.3],[35.0,24.8]
        ]
      ]
    }
  };

  function drawStar(c, cx, cy, outerR, innerR, rot) {
    c.beginPath();
    for (let i = 0; i < 10; i++) {
      const r = i % 2 === 0 ? outerR : innerR;
      const a = (rot || -Math.PI / 2) + (i * Math.PI) / 5;
      const px = cx + Math.cos(a) * r;
      const py = cy + Math.sin(a) * r;
      if (i === 0) c.moveTo(px, py);
      else c.lineTo(px, py);
    }
    c.closePath();
    c.fill();
  }

  function paintOfficialFlag(c, code, bx, by, bw, bh, isDark) {
    if (code === "ALL") {
      c.fillStyle = isDark ? "#5B92E5" : "#3B82F6";
      c.fillRect(0, 0, SAMPLE_W, SAMPLE_H);
      return;
    }
    if (code === "KR") {
      c.fillStyle = isDark ? "#f1f5f9" : "#cbd5e1";
      c.fillRect(0, 0, SAMPLE_W, SAMPLE_H);
      const tcx = bx + bw * 0.50;
      const tcy = by + bh * 0.48;
      const tr = Math.min(bw, bh) * 0.22;
      c.save();
      c.translate(tcx, tcy);
      c.rotate(-Math.PI / 6);
      c.fillStyle = "#cd2e3a";
      c.beginPath();
      c.arc(0, 0, tr, Math.PI, 0);
      c.arc(tr * 0.5, 0, tr * 0.5, 0, Math.PI);
      c.arc(-tr * 0.5, 0, tr * 0.5, 0, Math.PI, true);
      c.fill();
      c.fillStyle = "#0047a0";
      c.beginPath();
      c.arc(0, 0, tr, 0, Math.PI);
      c.arc(-tr * 0.5, 0, tr * 0.5, Math.PI, 0);
      c.arc(tr * 0.5, 0, tr * 0.5, Math.PI, 0, true);
      c.fill();
      c.restore();

      // 4 corner trigrams
      c.fillStyle = isDark ? "#1e293b" : "#0f172a";
      const bars = [[-1, -1], [1, -1], [-1, 1], [1, 1]];
      bars.forEach(function (pair) {
        c.save();
        c.translate(tcx + pair[0] * tr * 1.45, tcy + pair[1] * tr * 1.15);
        c.rotate(pair[0] * pair[1] * 0.65);
        for (let k = -1; k <= 1; k++) {
          c.fillRect(-tr * 0.42, k * tr * 0.22 - tr * 0.06, tr * 0.84, tr * 0.12);
        }
        c.restore();
      });
      return;
    }
    if (code === "US") {
      const sh = bh / 13;
      for (let i = 0; i < 13; i++) {
        c.fillStyle = i % 2 === 0 ? "#dc2626" : (isDark ? "#f1f5f9" : "#cbd5e1");
        c.fillRect(0, by + i * sh, SAMPLE_W, sh + 1);
      }
      c.fillStyle = "#1e3a8a";
      c.fillRect(0, 0, bx + bw * 0.42, by + bh * 0.54);
      c.fillStyle = "#ffffff";
      for (let r = 0; r < 4; r++) {
        for (let k = 0; k < 5; k++) {
          c.beginPath();
          c.arc(bx + bw * (0.06 + k * 0.075), by + bh * (0.08 + r * 0.12), 2.5, 0, Math.PI * 2);
          c.fill();
        }
      }
      return;
    }
    if (code === "JP") {
      c.fillStyle = isDark ? "#f1f5f9" : "#cbd5e1";
      c.fillRect(0, 0, SAMPLE_W, SAMPLE_H);
      c.fillStyle = "#bc002d";
      c.beginPath();
      c.arc(bx + bw * 0.52, by + bh * 0.50, Math.min(bw, bh) * 0.24, 0, Math.PI * 2);
      c.fill();
      return;
    }
    if (code === "CN") {
      c.fillStyle = "#de2910";
      c.fillRect(0, 0, SAMPLE_W, SAMPLE_H);
      c.fillStyle = "#ffde00";
      const sx = bx + bw * 0.24;
      const sy = by + bh * 0.30;
      const sr = Math.min(bw, bh) * 0.11;
      drawStar(c, sx, sy, sr, sr * 0.4, -Math.PI / 2);
      const smalls = [[0.38, 0.18], [0.43, 0.26], [0.43, 0.37], [0.38, 0.45]];
      smalls.forEach(function (pt, idx) {
        drawStar(c, bx + bw * pt[0], by + bh * pt[1], sr * 0.38, sr * 0.16, idx * 0.3);
      });
      return;
    }
    if (code === "EU") {
      c.fillStyle = "#003399";
      c.fillRect(0, 0, SAMPLE_W, SAMPLE_H);
      c.fillStyle = "#ffcc00";
      const ecx = bx + bw * 0.50;
      const ecy = by + bh * 0.50;
      const ringR = Math.min(bw, bh) * 0.28;
      const starR = Math.max(5, Math.min(bw, bh) * 0.045);
      for (let i = 0; i < 12; i++) {
        const a = (i * Math.PI * 2) / 12 - Math.PI / 2;
        drawStar(c, ecx + Math.cos(a) * ringR, ecy + Math.sin(a) * ringR, starR, starR * 0.42, -Math.PI / 2);
      }
      return;
    }
  }

  const PARTICLE_COUNT = 3600;

  function seededShuffle(arr) {
    let seed = 133742;
    for (let i = arr.length - 1; i > 0; i--) {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      const j = seed % (i + 1);
      const tmp = arr[i];
      arr[i] = arr[j];
      arr[j] = tmp;
    }
    return arr;
  }

  function buildShapeCloud(code, def, isDark) {
    const cosRef = Math.cos(def.centerLat * (Math.PI / 180));
    const yScale = def.yScale || 1.0;
    function toProj(lat, lon) {
      return {
        rx: (lon - def.centerLon) * cosRef,
        ry: -(lat - def.centerLat) * yScale
      };
    }

    let minRx = Infinity, maxRx = -Infinity, minRy = Infinity, maxRy = -Infinity;
    const projPolys = def.polys.map(function (poly) {
      return poly.map(function (ll) {
        const p = toProj(ll[0], ll[1]);
        if (p.rx < minRx) minRx = p.rx;
        if (p.rx > maxRx) maxRx = p.rx;
        if (p.ry < minRy) minRy = p.ry;
        if (p.ry > maxRy) maxRy = p.ry;
        return p;
      });
    });

    const spanX = Math.max(0.1, maxRx - minRx);
    const spanY = Math.max(0.1, maxRy - minRy);
    const pad = 20;
    const scale = Math.min((SAMPLE_W - pad * 2) / spanX, (SAMPLE_H - pad * 2) / spanY);
    const drawW = spanX * scale;
    const drawH = spanY * scale;
    const ox = (SAMPLE_W - drawW) * 0.5;
    const oy = (SAMPLE_H - drawH) * 0.5;

    offCtx.clearRect(0, 0, SAMPLE_W, SAMPLE_H);
    offCtx.save();
    offCtx.beginPath();
    projPolys.forEach(function (poly) {
      poly.forEach(function (pt, idx) {
        const sx = ox + (pt.rx - minRx) * scale;
        const sy = oy + (pt.ry - minRy) * scale;
        if (idx === 0) offCtx.moveTo(sx, sy);
        else offCtx.lineTo(sx, sy);
      });
      offCtx.closePath();
    });
    offCtx.clip();
    paintOfficialFlag(offCtx, code, ox, oy, drawW, drawH, isDark);
    offCtx.restore();

    if (!isDark) {
      offCtx.save();
      offCtx.beginPath();
      projPolys.forEach(function (poly) {
        poly.forEach(function (pt, idx) {
          const sx = ox + (pt.rx - minRx) * scale;
          const sy = oy + (pt.ry - minRy) * scale;
          if (idx === 0) offCtx.moveTo(sx, sy);
          else offCtx.lineTo(sx, sy);
        });
        offCtx.closePath();
      });
      offCtx.strokeStyle = "#475569";
      offCtx.lineWidth = 4.5;
      offCtx.lineJoin = "round";
      offCtx.stroke();
      offCtx.restore();
    }

    const img = offCtx.getImageData(0, 0, SAMPLE_W, SAMPLE_H).data;
    const raw = [];
    const step = 3;
    const maxDim = Math.max(SAMPLE_W - pad * 2, SAMPLE_H - pad * 2);
    for (let y = 2; y < SAMPLE_H - 2; y += step) {
      for (let x = 2; x < SAMPLE_W - 2; x += step) {
        const idx = (y * SAMPLE_W + x) * 4;
        if (img[idx + 3] > 128) {
          raw.push({
            nx: (x - SAMPLE_W * 0.5) / maxDim,
            ny: (y - SAMPLE_H * 0.5) / maxDim,
            r: img[idx],
            g: img[idx + 1],
            b: img[idx + 2]
          });
        }
      }
    }

    const fixedPts = def.fixedDots.map(function (fd) {
      const fp = toProj(fd.lat, fd.lon);
      const sx = ox + (fp.rx - minRx) * scale;
      const sy = oy + (fp.ry - minRy) * scale;
      return {
        nx: (sx - SAMPLE_W * 0.5) / maxDim,
        ny: (sy - SAMPLE_H * 0.5) / maxDim,
        r: isDark ? 226 : 51,
        g: isDark ? 232 : 65,
        b: isDark ? 240 : 85
      };
    });

    const bodyTarget = PARTICLE_COUNT - fixedPts.length;
    const sampled = new Array(PARTICLE_COUNT);
    if (!raw.length) raw.push({ nx: 0, ny: 0, r: 91, g: 146, b: 229 });
    seededShuffle(raw);
    for (let i = 0; i < bodyTarget; i++) {
      sampled[i] = raw[i % raw.length];
    }
    for (let f = 0; f < fixedPts.length; f++) {
      sampled[bodyTarget + f] = fixedPts[f];
    }

    let capNorm = null;
    if (def.capital) {
      const cp = toProj(def.capital.lat, def.capital.lon);
      const csx = ox + (cp.rx - minRx) * scale;
      const csy = oy + (cp.ry - minRy) * scale;
      capNorm = {
        nx: (csx - SAMPLE_W * 0.5) / maxDim,
        ny: (csy - SAMPLE_H * 0.5) / maxDim
      };
    }

    return { points: sampled, capital: capNorm };
  }

  let CLOUDS = {};
  function rebuildAllClouds() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    CLOUDS = {
      ALL: buildShapeCloud("ALL", SHAPES_DEF.ALL, isDark),
      KR: buildShapeCloud("KR", SHAPES_DEF.KR, isDark),
      US: buildShapeCloud("US", SHAPES_DEF.US, isDark),
      JP: buildShapeCloud("JP", SHAPES_DEF.JP, isDark),
      CN: buildShapeCloud("CN", SHAPES_DEF.CN, isDark),
      EU: buildShapeCloud("EU", SHAPES_DEF.EU, isDark)
    };
  }
  rebuildAllClouds();

  let targetCode = "ALL";
  const currentPts = CLOUDS.ALL.points.map(function (p) {
    return { nx: p.nx, ny: p.ny, r: p.r, g: p.g, b: p.b };
  });
  const currentCap = { nx: 0, ny: 0, alpha: 0 };

  let width = 0, height = 0, dpr = 1, pulsePhase = 0;
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = Math.max(1, rect.width);
    height = Math.max(1, rect.height);
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawFrame() {
    ctx.clearRect(0, 0, width, height);
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const stageRect = canvas.getBoundingClientRect();
    const textEl = document.querySelector(".hero-text-col--briefing");
    const textRect = textEl ? textEl.getBoundingClientRect() : null;
    const isStacked = width < 960;

    let boxSize, cx, cy;
    if (isStacked) {
      const gap = 18;
      const textBottom = textRect ? (textRect.bottom - stageRect.top) + gap : height * 0.42;
      const availH = Math.max(140, height - textBottom - gap);
      boxSize = Math.min(width * 0.80, availH * 0.94, 260);
      cx = width * 0.50;
      cy = textBottom + availH * 0.50;
    } else {
      const textRight = textRect ? (textRect.right - stageRect.left) + 28 : width * 0.58;
      const availW = Math.max(220, width - textRight - 16);
      boxSize = Math.min(availW * 0.94, height * 0.82, 330);
      cx = Math.max(textRight + boxSize * 0.5, width * 0.76);
      cy = Math.max(boxSize * 0.5 + 22, height * 0.54);
    }

    const alpha = targetCode === "ALL" ? (isDark ? 0.78 : 0.90) : (isDark ? 0.86 : 0.92);
    const dotR = targetCode === "ALL" ? 1.45 : 1.58;

    for (let i = 0; i < currentPts.length; i++) {
      const pt = currentPts[i];
      const sx = cx + pt.nx * boxSize;
      const sy = cy + pt.ny * boxSize;
      ctx.fillStyle = "rgba(" + Math.round(pt.r) + "," + Math.round(pt.g) + "," + Math.round(pt.b) + "," + alpha + ")";
      ctx.beginPath();
      ctx.arc(sx, sy, dotR, 0, Math.PI * 2);
      ctx.fill();
    }

    if (currentCap.alpha > 0.05) {
      const capX = cx + currentCap.nx * boxSize;
      const capY = cy + currentCap.ny * boxSize;
      const pinColor = isDark ? "56, 189, 248" : "29, 78, 216";

      ctx.save();
      ctx.globalAlpha = currentCap.alpha;
      const ringAlpha = Math.max(0, 0.78 * (1 - pulsePhase));
      ctx.strokeStyle = "rgba(" + pinColor + ", " + ringAlpha.toFixed(3) + ")";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(capX, capY, 5 + pulsePhase * 14, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = "rgba(" + pinColor + ", 0.28)";
      ctx.beginPath();
      ctx.arc(capX, capY, 6.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = isDark ? "#38bdf8" : "#1d4ed8";
      ctx.beginPath();
      ctx.arc(capX, capY, 3.6, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = isDark ? "#0b0e14" : "#ffffff";
      ctx.lineWidth = 1.3;
      ctx.stroke();
      ctx.restore();
    }
  }

  function tick() {
    const cloud = CLOUDS[targetCode] || CLOUDS.ALL;
    const ease = 0.12;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const t = cloud.points[i];
      currentPts[i].nx += (t.nx - currentPts[i].nx) * ease;
      currentPts[i].ny += (t.ny - currentPts[i].ny) * ease;
      currentPts[i].r += (t.r - currentPts[i].r) * ease;
      currentPts[i].g += (t.g - currentPts[i].g) * ease;
      currentPts[i].b += (t.b - currentPts[i].b) * ease;
    }
    if (cloud.capital) {
      currentCap.nx += (cloud.capital.nx - currentCap.nx) * ease;
      currentCap.ny += (cloud.capital.ny - currentCap.ny) * ease;
      currentCap.alpha += (1 - currentCap.alpha) * ease;
    } else {
      currentCap.alpha += (0 - currentCap.alpha) * ease;
    }
    pulsePhase = (pulsePhase + 0.018) % 1;
    drawFrame();
    window.requestAnimationFrame(tick);
  }

  window.SentryRadarCountryDots = {
    focusCountry: function (code) {
      targetCode = CLOUDS[code] ? code : "ALL";
      pulsePhase = 0;
      if (reducedMotion) {
        const cloud = CLOUDS[targetCode];
        for (let i = 0; i < PARTICLE_COUNT; i++) {
          currentPts[i] = Object.assign({}, cloud.points[i]);
        }
        if (cloud.capital) {
          currentCap.nx = cloud.capital.nx;
          currentCap.ny = cloud.capital.ny;
          currentCap.alpha = 1;
        } else {
          currentCap.alpha = 0;
        }
      }
      drawFrame();
    }
  };

  resize();
  drawFrame();
  if (!reducedMotion) window.requestAnimationFrame(tick);

  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(function () { resize(); drawFrame(); }).observe(canvas);
  } else {
    window.addEventListener("resize", function () { resize(); drawFrame(); });
  }

  if (typeof MutationObserver !== "undefined") {
    new MutationObserver(function () {
      rebuildAllClouds();
      const cloud = CLOUDS[targetCode] || CLOUDS.ALL;
      for (let i = 0; i < PARTICLE_COUNT; i++) {
        const t = cloud.points[i];
        currentPts[i].nx = t.nx;
        currentPts[i].ny = t.ny;
        currentPts[i].r = t.r;
        currentPts[i].g = t.g;
        currentPts[i].b = t.b;
      }
      if (cloud.capital) {
        currentCap.nx = cloud.capital.nx;
        currentCap.ny = cloud.capital.ny;
        currentCap.alpha = 1;
      } else {
        currentCap.alpha = 0;
      }
      drawFrame();
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
})();

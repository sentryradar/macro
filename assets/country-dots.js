(function () {
  const canvas = document.getElementById("hero-country-dots") || document.getElementById("hero-globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");

  function chaikinSmooth(poly, iterations) {
    if (!iterations || iterations <= 0) return poly.slice();
    let pts = poly.slice();
    for (let it = 0; it < iterations; it++) {
      const next = [];
      for (let i = 0; i < pts.length; i++) {
        const p0 = pts[i];
        const p1 = pts[(i + 1) % pts.length];
        next.push([0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]]);
        next.push([0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]]);
      }
      pts = next;
    }
    return pts;
  }

  function pointInPoly(lat, lon, poly) {
    let inside = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const yi = poly[i][0];
      const xi = poly[i][1];
      const yj = poly[j][0];
      const xj = poly[j][1];
      const intersect = (yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi;
      if (intersect) inside = !inside;
    }
    return inside;
  }

  const WORLD_POLYS = [
    [[71,-156],[70,-140],[69,-124],[68,-100],[64,-84],[61,-78],[58,-64],[53,-56],[47,-53],[45,-61],[44,-66],[41,-70],[40,-74],[37,-76],[35,-75.5],[32,-80.8],[26,-80.1],[25,-81],[29,-83],[30,-88],[29,-95],[26,-97],[21,-97],[19,-96],[21,-90],[21,-87],[18,-88],[15,-84],[11,-83.5],[9,-80],[8,-78],[8,-83],[11,-86],[14,-92],[16,-95],[18,-103],[22,-106],[28,-111],[31,-114],[24,-110],[29,-115],[33,-118],[38,-123],[43,-124.5],[48,-124.5],[52,-128],[57,-135],[60,-146],[59,-152],[55,-162],[59,-165],[64,-166],[66,-162],[69,-163]],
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
      centerLat: 18.0,
      centerLon: 12.0,
      capital: null,
      fixedDots: [],
      polys: WORLD_POLYS,
      isWorld: true
    },
    KR: {
      centerLat: 38.05,
      centerLon: 127.85,
      capital: { lat: 37.57, lon: 126.98 },
      fixedDots: [
        { lat: 37.50, lon: 130.86 }, // Ulleungdo
        { lat: 37.24, lon: 131.86 }  // Dokdo
      ],
      polys: [
        chaikinSmooth([
          [34.34,126.52],[34.72,126.35],[35.28,126.44],[35.98,126.58],[36.74,126.16],
          [37.24,126.62],[37.74,126.48],[38.12,124.94],[38.74,125.18],[39.48,124.78],
          [40.06,124.42],[40.66,125.55],[41.45,126.68],[41.78,126.94],[41.45,127.60],
          [42.02,128.08],[42.45,128.98],[42.92,129.90],[42.28,130.66],[41.76,129.82],
          [40.70,129.20],[40.00,127.95],[39.15,127.45],[38.62,128.35],[37.75,128.92],
          [37.05,129.42],[36.05,129.55],[35.50,129.42],[35.08,129.06],[34.82,128.55],
          [34.72,127.72],[34.48,127.15]
        ], 0),
        chaikinSmooth([
          [33.52,126.52],[33.46,126.92],[33.24,126.82],[33.20,126.48],[33.28,126.18],[33.42,126.25]
        ], 0)
      ]
    },
    US: {
      centerLat: 39.0,
      centerLon: -96.5,
      capital: { lat: 38.90, lon: -77.04 },
      fixedDots: [],
      polys: [
        chaikinSmooth([
          [48.9,-124.7],[49.0,-95.2],[47.2,-92.1],[46.5,-84.3],[43.0,-82.4],
          [42.2,-79.0],[44.0,-76.0],[45.0,-71.5],[47.3,-68.0],[44.8,-67.0],
          [41.7,-70.0],[40.6,-74.0],[37.0,-76.0],[35.2,-75.5],[32.0,-80.9],
          [25.2,-80.4],[25.8,-81.6],[29.8,-84.0],[30.3,-89.5],[29.2,-94.8],
          [26.0,-97.2],[29.5,-101.0],[31.8,-106.5],[31.3,-111.0],[32.6,-117.1],
          [34.5,-120.5],[38.0,-123.0],[42.0,-124.3],[46.2,-124.1]
        ], 0)
      ]
    },
    EU: {
      centerLat: 47.5,
      centerLon: 10.5,
      capital: { lat: 50.11, lon: 8.68 },
      fixedDots: [],
      polys: [
        chaikinSmooth([
          [36.0,-9.0],[38.5,-9.5],[43.0,-9.0],[43.5,-2.0],[47.0,-3.0],[48.5,-4.5],
          [50.0,2.0],[53.0,5.0],[54.5,9.0],[55.5,13.5],[58.5,18.0],[65.0,22.0],
          [69.0,28.0],[61.0,29.0],[57.0,27.0],[54.0,23.5],[50.0,23.0],[47.5,22.0],
          [44.0,28.0],[41.5,26.0],[38.0,24.0],[37.0,22.0],[40.0,19.0],[45.0,13.5],
          [42.0,16.0],[38.0,16.0],[39.0,12.0],[44.0,9.0],[43.0,4.0],[41.0,2.0],
          [37.0,-2.0],[36.0,-5.5]
        ], 0),
        chaikinSmooth([
          [55.3,-7.5],[54.8,-5.6],[52.2,-6.3],[51.5,-9.8],[53.5,-10.0]
        ], 0)
      ]
    },
    JP: {
      centerLat: 37.8,
      centerLon: 137.5,
      capital: { lat: 35.68, lon: 139.69 },
      fixedDots: [],
      polys: [
        chaikinSmooth([[45.4,141.9],[44.1,145.2],[42.8,144.4],[41.5,141.0],[42.5,139.9],[44.2,141.5]], 0),
        chaikinSmooth([[41.4,141.3],[39.7,142.0],[38.2,141.5],[36.5,140.7],[35.6,140.8],[35.2,139.7],[34.6,138.2],[33.5,135.8],[34.5,135.3],[34.0,133.5],[34.0,131.0],[35.4,132.5],[35.6,135.2],[36.8,136.8],[37.9,139.0],[39.8,139.9],[41.2,140.4]], 0),
        chaikinSmooth([[33.9,130.8],[32.9,131.9],[31.2,130.8],[32.1,129.9],[33.4,129.7]], 0)
      ]
    },
    CN: {
      centerLat: 35.5,
      centerLon: 104.0,
      capital: { lat: 39.90, lon: 116.40 },
      fixedDots: [],
      polys: [
        chaikinSmooth([
          [53.3,121.0],[50.2,127.0],[48.3,134.5],[45.0,133.0],[42.6,130.6],
          [40.1,124.4],[38.9,121.6],[40.0,119.5],[38.5,117.7],[37.5,122.4],
          [35.5,119.8],[32.0,121.8],[30.0,121.5],[26.0,119.8],[22.4,114.2],
          [20.5,110.2],[21.5,108.0],[22.5,103.5],[21.4,100.2],[24.2,97.8],
          [28.0,96.5],[28.0,88.0],[31.5,79.0],[36.0,75.5],[40.0,74.0],
          [44.8,80.5],[48.5,87.0],[46.5,91.0],[42.8,96.5],[44.8,111.5],[49.5,117.5]
        ], 0),
        chaikinSmooth([[20.1,110.3],[19.5,110.9],[18.3,109.5],[19.2,108.6]], 0)
      ]
    }
  };

  function flagRgbForDot(code, u, v, isDark) {
    // u, v in [0, 1] left->right, top->bottom
    if (code === "ALL") {
      return isDark ? [91, 146, 229] : [65, 128, 219]; // UN Sky Blue
    }
    if (code === "KR") {
      const dx = u - 0.50;
      const dy = v - 0.48;
      const dist = Math.hypot(dx, dy);
      if (dist < 0.17) {
        return dy < 0 ? [205, 46, 58] : [0, 71, 160]; // Taegeuk red/blue
      }
      if ((Math.abs(dx) > 0.25 && Math.abs(dy) > 0.25)) {
        return isDark ? [148, 163, 184] : [30, 41, 59]; // Trigram corner accent
      }
      return isDark ? [226, 232, 240] : [71, 85, 105];
    }
    if (code === "US") {
      if (u < 0.42 && v < 0.50) {
        return [30, 64, 175]; // Blue canton
      }
      const stripe = Math.floor(v * 11) % 2;
      return stripe === 0 ? [220, 38, 38] : (isDark ? [226, 232, 240] : [100, 116, 139]);
    }
    if (code === "EU") {
      const dist = Math.hypot(u - 0.5, v - 0.5);
      if (dist > 0.20 && dist < 0.34) {
        return [250, 204, 21]; // EU gold stars ring
      }
      return [29, 78, 216]; // EU deep blue
    }
    if (code === "JP") {
      const dist = Math.hypot(u - 0.50, v - 0.50);
      if (dist < 0.22) {
        return [188, 0, 45]; // Hinomaru crimson disc
      }
      return isDark ? [226, 232, 240] : [71, 85, 105];
    }
    if (code === "CN") {
      const dist = Math.hypot(u - 0.24, v - 0.26);
      if (dist < 0.16) {
        return [250, 204, 21]; // Gold stars
      }
      return [222, 41, 16]; // Crimson
    }
    return isDark ? [148, 163, 184] : [71, 85, 105];
  }

  const PARTICLE_COUNT = 1900;

  function buildShapeCloud(code, def) {
    const cosRef = Math.cos(def.centerLat * (Math.PI / 180));
    function toProj(lat, lon) {
      return {
        rx: (lon - def.centerLon) * cosRef,
        ry: -(lat - def.centerLat)
      };
    }

    let minLat = 90;
    let maxLat = -90;
    let minLon = 180;
    let maxLon = -180;
    for (let p = 0; p < def.polys.length; p++) {
      const poly = def.polys[p];
      for (let i = 0; i < poly.length; i++) {
        if (poly[i][0] < minLat) minLat = poly[i][0];
        if (poly[i][0] > maxLat) maxLat = poly[i][0];
        if (poly[i][1] < minLon) minLon = poly[i][1];
        if (poly[i][1] > maxLon) maxLon = poly[i][1];
      }
    }

    const raw = [];
    const steps = def.isWorld ? 72 : 66;
    const dLat = (maxLat - minLat) / steps;
    const dLon = (maxLon - minLon) / steps;
    for (let r = 0; r <= steps; r++) {
      const lat = minLat + r * dLat;
      const offset = r % 2 === 1 ? dLon * 0.5 : 0;
      for (let c = 0; c <= steps; c++) {
        const lon = minLon + c * dLon + offset;
        let inside = false;
        for (let p = 0; p < def.polys.length; p++) {
          if (pointInPoly(lat, lon, def.polys[p])) {
            inside = true;
            break;
          }
        }
        if (inside) {
          raw.push(toProj(lat, lon));
        }
      }
    }

    for (let f = 0; f < def.fixedDots.length; f++) {
      raw.push(toProj(def.fixedDots[f].lat, def.fixedDots[f].lon));
    }

    let minRx = Infinity;
    let maxRx = -Infinity;
    let minRy = Infinity;
    let maxRy = -Infinity;
    for (let i = 0; i < raw.length; i++) {
      if (raw[i].rx < minRx) minRx = raw[i].rx;
      if (raw[i].rx > maxRx) maxRx = raw[i].rx;
      if (raw[i].ry < minRy) minRy = raw[i].ry;
      if (raw[i].ry > maxRy) maxRy = raw[i].ry;
    }
    const spanX = Math.max(0.1, maxRx - minRx);
    const spanY = Math.max(0.1, maxRy - minRy);
    const span = Math.max(spanX, spanY);
    const midRx = (minRx + maxRx) * 0.5;
    const midRy = (minRy + maxRy) * 0.5;

    const normalized = raw.map(function (pt) {
      return {
        nx: (pt.rx - midRx) / span,
        ny: (pt.ry - midRy) / span,
        u: (pt.rx - minRx) / spanX,
        v: (pt.ry - minRy) / spanY
      };
    });

    normalized.sort(function (a, b) {
      return (a.ny - b.ny) || (a.nx - b.nx);
    });

    const fixedCount = def.fixedDots.length;
    const bodyTarget = PARTICLE_COUNT - fixedCount;
    const sampled = new Array(PARTICLE_COUNT);
    for (let i = 0; i < bodyTarget; i++) {
      const idx = Math.min(normalized.length - 1, Math.floor((i / bodyTarget) * normalized.length));
      sampled[i] = normalized[idx] || { nx: 0, ny: 0, u: 0.5, v: 0.5 };
    }
    for (let f = 0; f < fixedCount; f++) {
      const fp = toProj(def.fixedDots[f].lat, def.fixedDots[f].lon);
      sampled[bodyTarget + f] = {
        nx: (fp.rx - midRx) / span,
        ny: (fp.ry - midRy) / span,
        u: (fp.rx - minRx) / spanX,
        v: (fp.ry - minRy) / spanY
      };
    }

    let capNorm = null;
    if (def.capital) {
      const cp = toProj(def.capital.lat, def.capital.lon);
      capNorm = {
        nx: (cp.rx - midRx) / span,
        ny: (cp.ry - midRy) / span
      };
    }

    return { points: sampled, capital: capNorm };
  }

  const CLOUDS = {
    ALL: buildShapeCloud("ALL", SHAPES_DEF.ALL),
    KR: buildShapeCloud("KR", SHAPES_DEF.KR),
    US: buildShapeCloud("US", SHAPES_DEF.US),
    EU: buildShapeCloud("EU", SHAPES_DEF.EU),
    JP: buildShapeCloud("JP", SHAPES_DEF.JP),
    CN: buildShapeCloud("CN", SHAPES_DEF.CN)
  };

  let targetCode = "ALL";
  const currentPts = CLOUDS.ALL.points.map(function (p) {
    return { nx: p.nx, ny: p.ny, u: p.u, v: p.v };
  });
  const currentCap = { nx: 0, ny: 0, alpha: 0 };

  let width = 0;
  let height = 0;
  let dpr = 1;
  let pulsePhase = 0;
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

    const isMobile = width < 860;
    const boxSize = isMobile
      ? Math.min(250, width * 0.72, Math.max(160, height * 0.48))
      : Math.min(315, width * 0.40, Math.max(220, height - 16));
    const cx = isMobile ? width * 0.50 : Math.min(width - boxSize * 0.5 - 24, width * 0.76);
    const cy = isMobile
      ? Math.max(boxSize * 0.5 + 12, height - boxSize * 0.5 - 10)
      : Math.max(boxSize * 0.5 + 10, Math.min(height - boxSize * 0.5 - 10, height * 0.52));

    const maxSafeGlow = Math.max(24, Math.min(cx, width - cx, cy, height - cy) * 0.92);
    const glowR = Math.min(138, maxSafeGlow);
    const bgGlow = ctx.createRadialGradient(cx, cy, glowR * 0.08, cx, cy, glowR);
    if (targetCode === "ALL") {
      bgGlow.addColorStop(0, isDark ? "rgba(91, 146, 229, 0.16)" : "rgba(91, 146, 229, 0.11)");
      bgGlow.addColorStop(1, "rgba(0, 0, 0, 0)");
    } else {
      bgGlow.addColorStop(0, isDark ? "rgba(56, 189, 248, 0.13)" : "rgba(37, 99, 235, 0.08)");
      bgGlow.addColorStop(1, "rgba(0, 0, 0, 0)");
    }
    ctx.fillStyle = bgGlow;
    ctx.beginPath();
    ctx.arc(cx, cy, glowR, 0, Math.PI * 2);
    ctx.fill();

    for (let i = 0; i < currentPts.length; i++) {
      const pt = currentPts[i];
      const sx = cx + pt.nx * boxSize;
      const sy = cy + pt.ny * boxSize;
      const rgb = flagRgbForDot(targetCode, pt.u, pt.v, isDark);
      const alpha = targetCode === "ALL" ? (isDark ? 0.72 : 0.68) : (isDark ? 0.76 : 0.64);
      ctx.fillStyle = "rgba(" + rgb[0] + "," + rgb[1] + "," + rgb[2] + "," + alpha.toFixed(2) + ")";
      ctx.beginPath();
      ctx.arc(sx, sy, targetCode === "ALL" ? 1.25 : 1.35, 0, Math.PI * 2);
      ctx.fill();
    }

    if (currentCap.alpha > 0.05) {
      const capX = cx + currentCap.nx * boxSize;
      const capY = cy + currentCap.ny * boxSize;
      const pinColor = isDark ? "56, 189, 248" : "29, 78, 216";

      ctx.save();
      ctx.globalAlpha = currentCap.alpha;
      const ringAlpha = Math.max(0, 0.78 * (1 - pulsePhase));
      const ringRadius = 5 + pulsePhase * 14;
      ctx.strokeStyle = "rgba(" + pinColor + ", " + ringAlpha.toFixed(3) + ")";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(capX, capY, ringRadius, 0, Math.PI * 2);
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
    const ease = 0.11;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      currentPts[i].nx += (cloud.points[i].nx - currentPts[i].nx) * ease;
      currentPts[i].ny += (cloud.points[i].ny - currentPts[i].ny) * ease;
      currentPts[i].u += (cloud.points[i].u - currentPts[i].u) * ease;
      currentPts[i].v += (cloud.points[i].v - currentPts[i].v) * ease;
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
          currentPts[i].nx = cloud.points[i].nx;
          currentPts[i].ny = cloud.points[i].ny;
          currentPts[i].u = cloud.points[i].u;
          currentPts[i].v = cloud.points[i].v;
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

  if (!reducedMotion) {
    window.requestAnimationFrame(tick);
  }

  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(function () {
      resize();
      drawFrame();
    });
    ro.observe(canvas);
  } else {
    window.addEventListener("resize", function () {
      resize();
      drawFrame();
    });
  }

  if (typeof MutationObserver !== "undefined") {
    const mo = new MutationObserver(function () {
      drawFrame();
    });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
})();

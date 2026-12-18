(function () {
  const canvas = document.getElementById("hero-country-dots") || document.getElementById("hero-globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");

  function chaikinSmooth(poly, iterations) {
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

  const SHAPES_DEF = {
    KR: {
      centerLat: 38.05,
      centerLon: 127.55,
      rotDeg: 42,
      capital: { lat: 37.57, lon: 126.98 },
      polys: [
        chaikinSmooth([
          [34.34, 126.52], [34.72, 126.35], [35.28, 126.44], [35.98, 126.58], [36.74, 126.16],
          [37.24, 126.62], [37.74, 126.48], [38.12, 124.94], [38.74, 125.18], [39.48, 124.78],
          [40.06, 124.42], [40.66, 125.55], [41.45, 126.68], [41.78, 126.94], [41.45, 127.60],
          [42.02, 128.08], [42.45, 128.98], [42.92, 129.90], [42.28, 130.66], [41.76, 129.82],
          [40.70, 129.20], [40.00, 127.95], [39.15, 127.45], [38.62, 128.35], [37.75, 128.92],
          [37.05, 129.42], [36.05, 129.55], [35.50, 129.42], [35.08, 129.06], [34.82, 128.55],
          [34.72, 127.72], [34.48, 127.15]
        ], 2),
        chaikinSmooth([
          [33.52, 126.52], [33.46, 126.92], [33.24, 126.82], [33.20, 126.48], [33.28, 126.18], [33.42, 126.25]
        ], 2)
      ]
    },
    US: {
      centerLat: 39.0,
      centerLon: -96.5,
      rotDeg: 0,
      capital: { lat: 38.90, lon: -77.04 },
      polys: [
        chaikinSmooth([
          [48.9, -124.7], [49.0, -95.2], [47.2, -92.1], [46.5, -84.3], [43.0, -82.4],
          [42.2, -79.0], [44.0, -76.0], [45.0, -71.5], [47.3, -68.0], [44.8, -67.0],
          [41.7, -70.0], [40.6, -74.0], [37.0, -76.0], [35.2, -75.5], [32.0, -80.9],
          [25.2, -80.4], [25.8, -81.6], [29.8, -84.0], [30.3, -89.5], [29.2, -94.8],
          [26.0, -97.2], [29.5, -101.0], [31.8, -106.5], [31.3, -111.0], [32.6, -117.1],
          [34.5, -120.5], [38.0, -123.0], [42.0, -124.3], [46.2, -124.1]
        ], 2)
      ]
    },
    JP: {
      centerLat: 37.8,
      centerLon: 137.5,
      rotDeg: 0,
      capital: { lat: 35.68, lon: 139.69 },
      polys: [
        chaikinSmooth([
          [45.4, 141.9], [44.1, 145.2], [42.8, 144.4], [41.5, 141.0], [42.5, 139.9], [44.2, 141.5]
        ], 2),
        chaikinSmooth([
          [41.4, 141.3], [39.7, 142.0], [38.2, 141.5], [36.5, 140.7], [35.6, 140.8],
          [35.2, 139.7], [34.6, 138.2], [33.5, 135.8], [34.5, 135.3], [34.0, 133.5],
          [34.0, 131.0], [35.4, 132.5], [35.6, 135.2], [36.8, 136.8], [37.9, 139.0],
          [39.8, 139.9], [41.2, 140.4]
        ], 2),
        chaikinSmooth([
          [33.9, 130.8], [32.9, 131.9], [31.2, 130.8], [32.1, 129.9], [33.4, 129.7]
        ], 2)
      ]
    },
    CN: {
      centerLat: 35.5,
      centerLon: 104.0,
      rotDeg: 0,
      capital: { lat: 39.90, lon: 116.40 },
      polys: [
        chaikinSmooth([
          [53.3, 121.0], [50.2, 127.0], [48.3, 134.5], [45.0, 133.0], [42.6, 130.6],
          [40.1, 124.4], [38.9, 121.6], [40.0, 119.5], [38.5, 117.7], [37.5, 122.4],
          [35.5, 119.8], [32.0, 121.8], [30.0, 121.5], [26.0, 119.8], [22.4, 114.2],
          [20.5, 110.2], [21.5, 108.0], [22.5, 103.5], [21.4, 100.2], [24.2, 97.8],
          [28.0, 96.5], [28.0, 88.0], [31.5, 79.0], [36.0, 75.5], [40.0, 74.0],
          [44.8, 80.5], [48.5, 87.0], [46.5, 91.0], [42.8, 96.5], [44.8, 111.5],
          [49.5, 117.5]
        ], 2),
        chaikinSmooth([
          [20.1, 110.3], [19.5, 110.9], [18.3, 109.5], [19.2, 108.6]
        ], 2)
      ]
    }
  };

  const PARTICLE_COUNT = 520;

  function buildShapeCloud(def) {
    const cosRef = Math.cos(def.centerLat * (Math.PI / 180));
    const rotRad = def.rotDeg * (Math.PI / 180);
    const cosR = Math.cos(rotRad);
    const sinR = Math.sin(rotRad);

    function toRot(lat, lon) {
      const gx = (lon - def.centerLon) * cosRef;
      const gy = -(lat - def.centerLat);
      return {
        rx: gx * cosR - gy * sinR,
        ry: gx * sinR + gy * cosR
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
    const steps = 38;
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
          const rot = toRot(lat, lon);
          const elev = 0.25 + 0.65 * Math.abs(Math.sin(lat * 0.45 + lon * 0.32));
          raw.push({ rx: rot.rx, ry: rot.ry, elev: elev });
        }
      }
    }

    const cap = toRot(def.capital.lat, def.capital.lon);
    let minRx = cap.rx;
    let maxRx = cap.rx;
    let minRy = cap.ry;
    let maxRy = cap.ry;
    for (let i = 0; i < raw.length; i++) {
      if (raw[i].rx < minRx) minRx = raw[i].rx;
      if (raw[i].rx > maxRx) maxRx = raw[i].rx;
      if (raw[i].ry < minRy) minRy = raw[i].ry;
      if (raw[i].ry > maxRy) maxRy = raw[i].ry;
    }
    const span = Math.max(0.1, maxRx - minRx, maxRy - minRy);
    const midRx = (minRx + maxRx) * 0.5;
    const midRy = (minRy + maxRy) * 0.5;

    const normalized = raw.map(function (pt) {
      return {
        nx: (pt.rx - midRx) / span,
        ny: (pt.ry - midRy) / span,
        elev: pt.elev
      };
    });

    normalized.sort(function (a, b) {
      return (a.ny - b.ny) || (a.nx - b.nx);
    });

    const sampled = new Array(PARTICLE_COUNT);
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const idx = Math.min(normalized.length - 1, Math.floor((i / PARTICLE_COUNT) * normalized.length));
      sampled[i] = normalized[idx] || { nx: 0, ny: 0, elev: 0.4 };
    }

    return {
      points: sampled,
      capital: {
        nx: (cap.rx - midRx) / span,
        ny: (cap.ry - midRy) / span
      }
    };
  }

  const CLOUDS = {
    KR: buildShapeCloud(SHAPES_DEF.KR),
    US: buildShapeCloud(SHAPES_DEF.US),
    JP: buildShapeCloud(SHAPES_DEF.JP),
    CN: buildShapeCloud(SHAPES_DEF.CN)
  };

  let targetCode = "KR";
  const currentPts = CLOUDS.KR.points.map(function (p) {
    return { nx: p.nx, ny: p.ny, elev: p.elev };
  });
  const currentCap = { nx: CLOUDS.KR.capital.nx, ny: CLOUDS.KR.capital.ny };

  let width = 0;
  let height = 0;
  let dpr = 1;
  let wavePhase = 0;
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

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function drawFrame() {
    ctx.clearRect(0, 0, width, height);
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";

    const boxSize = Math.min(230, width * 0.72, Math.max(140, height - 24));
    const cx = Math.min(width - boxSize * 0.5 - 22, Math.max(boxSize * 0.5 + 18, width - 168));
    const cy = Math.max(boxSize * 0.5 + 12, Math.min(height - boxSize * 0.5 - 12, height * 0.50));

    const maxSafeGlow = Math.max(24, Math.min(cx, width - cx, cy, height - cy) * 0.92);
    const glowR = Math.min(126, maxSafeGlow);
    const bgGlow = ctx.createRadialGradient(cx, cy, glowR * 0.08, cx, cy, glowR);
    if (isDark) {
      bgGlow.addColorStop(0, "rgba(56, 189, 248, 0.13)");
      bgGlow.addColorStop(0.55, "rgba(37, 99, 235, 0.045)");
      bgGlow.addColorStop(1, "rgba(0, 0, 0, 0)");
    } else {
      bgGlow.addColorStop(0, "rgba(37, 99, 235, 0.08)");
      bgGlow.addColorStop(0.55, "rgba(14, 165, 233, 0.025)");
      bgGlow.addColorStop(1, "rgba(255, 255, 255, 0)");
    }
    ctx.fillStyle = bgGlow;
    ctx.beginPath();
    ctx.arc(cx, cy, glowR, 0, Math.PI * 2);
    ctx.fill();

    for (let i = 0; i < currentPts.length; i++) {
      const pt = currentPts[i];
      const sx = cx + pt.nx * boxSize;
      const sy = cy + pt.ny * boxSize - pt.elev * 4;
      const diagGrad = 0.5 + 0.5 * Math.sin(((pt.nx + 0.5) * 0.8 + (0.5 - pt.ny) * 0.8) * 4.0 - wavePhase);
      const t = Math.min(1, pt.elev * 0.68 + diagGrad * 0.34);

      let rCol;
      let gCol;
      let bCol;
      let alpha;
      if (isDark) {
        rCol = Math.round(lerp(115, 56, t));
        gCol = Math.round(lerp(136, 206, t));
        bCol = Math.round(lerp(168, 252, t));
        alpha = 0.36 + pt.elev * 0.42 + diagGrad * 0.16;
      } else {
        rCol = Math.round(lerp(100, 29, t));
        gCol = Math.round(lerp(116, 78, t));
        bCol = Math.round(lerp(139, 216, t));
        alpha = 0.34 + pt.elev * 0.36 + diagGrad * 0.14;
      }
      ctx.fillStyle = "rgba(" + rCol + "," + gCol + "," + bCol + "," + alpha.toFixed(3) + ")";
      ctx.beginPath();
      ctx.arc(sx, sy, 1.3 + pt.elev * 0.85, 0, Math.PI * 2);
      ctx.fill();
    }

    const capX = cx + currentCap.nx * boxSize;
    const capY = cy + currentCap.ny * boxSize - 4;
    const pinColor = isDark ? "56, 189, 248" : "29, 78, 216";

    ctx.save();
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

  function tick() {
    const cloud = CLOUDS[targetCode] || CLOUDS.KR;
    const ease = 0.10;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      currentPts[i].nx += (cloud.points[i].nx - currentPts[i].nx) * ease;
      currentPts[i].ny += (cloud.points[i].ny - currentPts[i].ny) * ease;
      currentPts[i].elev += (cloud.points[i].elev - currentPts[i].elev) * ease;
    }
    currentCap.nx += (cloud.capital.nx - currentCap.nx) * ease;
    currentCap.ny += (cloud.capital.ny - currentCap.ny) * ease;

    wavePhase = (wavePhase + 0.025) % (Math.PI * 2);
    pulsePhase = (pulsePhase + 0.018) % 1;
    drawFrame();
    window.requestAnimationFrame(tick);
  }

  window.SentryRadarCountryDots = {
    focusCountry: function (code) {
      targetCode = CLOUDS[code] ? code : "KR";
      pulsePhase = 0;
      if (reducedMotion) {
        const cloud = CLOUDS[targetCode];
        for (let i = 0; i < PARTICLE_COUNT; i++) {
          currentPts[i].nx = cloud.points[i].nx;
          currentPts[i].ny = cloud.points[i].ny;
          currentPts[i].elev = cloud.points[i].elev;
        }
        currentCap.nx = cloud.capital.nx;
        currentCap.ny = cloud.capital.ny;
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

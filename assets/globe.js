(function () {
  const canvas = document.getElementById("hero-globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");

  // Accurate [lat, lon] coastal polygons for major landmasses and islands
  const LAND_POLYGONS = [
    // North America & Central America
    [
      [71, -156], [70, -140], [69, -124], [68, -100], [64, -84], [61, -78], [58, -64],
      [53, -56], [47, -53], [45, -61], [44, -66], [41, -70], [40, -74], [37, -76],
      [35, -75.5], [32, -80.8], [26, -80.1], [25, -81], [29, -83], [30, -88],
      [29, -95], [26, -97], [21, -97], [19, -96], [21, -90], [21, -87], [18, -88],
      [15, -84], [11, -83.5], [9, -80], [8, -78], [8, -83], [11, -86], [14, -92],
      [16, -95], [18, -103], [22, -106], [28, -111], [31, -114], [24, -110],
      [29, -115], [33, -118], [38, -123], [43, -124.5], [48, -124.5], [52, -128],
      [57, -135], [60, -146], [59, -152], [55, -162], [59, -165], [64, -166],
      [66, -162], [69, -163]
    ],
    // Greenland
    [
      [82, -32], [81, -18], [76, -19], [70, -22], [65, -39], [60, -44],
      [64, -52], [70, -54], [76, -68], [81, -56]
    ],
    // Cuba / Caribbean
    [[23, -84], [23, -79], [21, -75], [20, -77], [22, -82]],
    // South America
    [
      [12, -72], [11, -63], [9, -60], [5, -52], [1, -49], [-4, -38], [-8, -35],
      [-14, -39], [-22, -41], [-24, -46], [-32, -52], [-38, -57], [-43, -65],
      [-51, -69], [-55, -67], [-54, -73], [-46, -75], [-38, -73.5], [-30, -71.5],
      [-20, -70], [-14, -76], [-5, -81], [2, -79], [9, -77]
    ],
    // Europe (Continental + Scandinavia + Iberia + Italy + Balkans)
    [
      [36, -9], [38, -9.5], [43, -9], [43.5, -2], [47, -3], [48.5, -4.5],
      [50, 2], [53, 5], [54, 9], [57, 9], [55, 13], [59, 5], [63, 7], [69, 16],
      [71, 26], [69, 32], [67, 42], [68, 60], [60, 60], [54, 58], [47, 48],
      [44, 40], [42, 42], [41, 29], [38, 24], [37, 22], [40, 19], [45, 13],
      [42, 16], [38, 16], [39, 12], [44, 9], [43, 4], [41, 2], [37, -2], [36, -5.5]
    ],
    // Great Britain & Ireland
    [
      [58.6, -5], [58.5, -3], [57, -2], [55, -1.5], [52.8, 1.7], [51.2, 1.4],
      [50.1, -5.5], [52, -5], [54.5, -3.5], [56.5, -6]
    ],
    [[55.2, -7.5], [54.8, -5.6], [52.2, -6.3], [51.5, -9.8], [53.5, -10]],
    // Africa
    [
      [36, -6], [37, 10], [33, 12], [31, 20], [31.5, 32], [26, 34.5], [16, 40],
      [11, 51], [4, 47], [-4, 40], [-14, 41], [-26, 33], [-34.5, 20], [-33, 18],
      [-23, 14.5], [-12, 13.5], [-2, 9.5], [4, 9], [5, 2], [5, -8], [12, -17],
      [21, -17], [28, -13], [34, -7]
    ],
    // Madagascar
    [[-12, 49.5], [-16, 50], [-25, 47], [-25, 44], [-17, 44]],
    // Asia (Arabia, India, SE Asia, China coast, Siberia)
    [
      [41, 29], [42, 41], [44, 40], [47, 48], [54, 58], [68, 60], [72, 72],
      [75, 100], [73, 128], [70, 155], [68, 178], [65, 178], [60, 166],
      [52, 156], [56, 160], [60, 150], [58, 140], [54, 137], [52, 141],
      [46, 138], [42.5, 130.7], [40.1, 124.4], [38.9, 121.6], [40, 119.5],
      [38.5, 117.7], [37.5, 122.4], [35.5, 119.8], [32, 121.8], [30, 121.5],
      [26, 119.8], [22.4, 114.2], [20.5, 110.2], [21.5, 108], [17, 107.2],
      [11, 109.2], [9, 105], [13.5, 100.5], [7, 101.5], [1.4, 103.8],
      [7, 98.5], [16.5, 97], [22, 91.8], [20, 86.5], [13, 80.3], [8.1, 77.5],
      [15, 74], [21, 72.5], [24.8, 67], [25.5, 57], [26.5, 56], [24, 54],
      [22.5, 59.8], [13, 45], [15, 41], [28, 34.5], [31.5, 32.5], [36, 36],
      [36.5, 27], [40, 26]
    ],
    // Korean Peninsula
    [
      [42.9, 129.9], [42.3, 130.7], [41.7, 129.8], [40.0, 127.9], [39.1, 127.4],
      [37.8, 128.9], [36.1, 129.5], [35.1, 129.1], [34.3, 126.5], [36.7, 126.2],
      [37.7, 126.5], [38.1, 124.9], [40.1, 124.4], [41.5, 126.7], [42.0, 128.1]
    ],
    // Jeju Island
    [[33.52, 126.52], [33.44, 126.92], [33.22, 126.80], [33.22, 126.22], [33.42, 126.24]],
    // Japan (Hokkaido, Honshu/Shikoku, Kyushu)
    [[45.4, 141.9], [44.1, 145.2], [42.8, 144.4], [41.5, 141.0], [42.5, 139.9], [44.2, 141.5]],
    [
      [41.4, 141.3], [39.7, 142.0], [38.2, 141.5], [36.5, 140.7], [35.6, 140.8],
      [35.2, 139.7], [34.6, 138.2], [33.5, 135.8], [34.5, 135.3], [34.0, 133.5],
      [34.0, 131.0], [35.4, 132.5], [35.6, 135.2], [36.8, 136.8], [37.9, 139.0],
      [39.8, 139.9], [41.2, 140.4]
    ],
    [[33.9, 130.8], [32.9, 131.9], [31.2, 130.8], [32.1, 129.9], [33.4, 129.7]],
    // Taiwan & Philippines
    [[25.2, 121.6], [23.8, 121.6], [22.0, 120.8], [23.6, 120.1]],
    [[18.5, 121.5], [14.5, 122.2], [7.0, 126.2], [6.5, 122.0], [14.2, 120.0]],
    // Indonesia / Borneo / New Guinea
    [[5.5, 95.5], [-1.0, 104.2], [-6.0, 105.8], [-3.5, 101.5], [2.5, 97.5]],
    [[-6.0, 106.0], [-6.8, 114.2], [-8.5, 114.5], [-7.8, 106.5]],
    [[6.8, 117.0], [1.2, 118.5], [-3.8, 115.8], [-3.2, 110.2], [1.8, 109.5], [5.0, 115.0]],
    [[-1.0, 131.0], [-5.5, 141.5], [-10.2, 150.2], [-6.0, 147.0], [-2.5, 138.0]],
    // Australia & New Zealand
    [
      [-11.0, 142.3], [-15.5, 145.3], [-24.5, 152.5], [-33.8, 151.3], [-37.8, 149.8],
      [-38.5, 144.8], [-35.2, 138.5], [-32.0, 133.5], [-33.8, 122.0], [-34.2, 115.1],
      [-28.0, 114.1], [-21.8, 114.1], [-17.8, 122.2], [-12.4, 130.8], [-12.2, 136.8],
      [-15.5, 136.2], [-17.5, 140.8], [-12.0, 141.8]
    ],
    [[-34.5, 173.0], [-38.0, 178.4], [-41.4, 175.2], [-46.5, 168.5], [-43.0, 170.5], [-37.0, 174.5]]
  ];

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

  function isLand(latDeg, lonDeg) {
    for (let i = 0; i < LAND_POLYGONS.length; i++) {
      if (pointInPoly(latDeg, lonDeg, LAND_POLYGONS[i])) return true;
    }
    return false;
  }

  // Fibonacci sphere dot sampling with geographic accuracy
  const POINTS = [];
  const TOTAL = 5200;
  const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < TOTAL; i++) {
    const y = 1 - (i / (TOTAL - 1)) * 2; // sin(lat)
    const r = Math.sqrt(Math.max(0, 1 - y * y)); // cos(lat)
    const theta = GOLDEN_ANGLE * i;
    const latDeg = Math.asin(y) * (180 / Math.PI);
    let lonDeg = (theta * (180 / Math.PI)) % 360;
    if (lonDeg > 180) lonDeg -= 360;
    if (lonDeg < -180) lonDeg += 360;

    const land = isLand(latDeg, lonDeg);
    if (land || i % 16 === 0) {
      POINTS.push({
        latRad: latDeg * (Math.PI / 180),
        lonRad: lonDeg * (Math.PI / 180),
        cosLat: r,
        sinLat: y,
        land: land,
        accent: land && i % 23 === 0
      });
    }
  }

  const COUNTRY_COORDS = {
    US: { lat: 38.90, lon: -77.04, label: "US" },
    KR: { lat: 37.57, lon: 126.98, label: "KR" },
    JP: { lat: 35.68, lon: 139.69, label: "JP" },
    CN: { lat: 39.90, lon: 116.40, label: "CN" }
  };

  const DEFAULT_LAT_RAD = 24 * (Math.PI / 180);
  let centerLat = DEFAULT_LAT_RAD;
  let targetCenterLat = DEFAULT_LAT_RAD;
  let centerLon = 127 * (Math.PI / 180); // Start facing East Asia cleanly
  let targetCenterLon = null;
  let lockedCountry = null;
  let pulsePhase = 0;

  let width = 0;
  let height = 0;
  let dpr = 1;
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

  // Right-handed geographic projection: East = +X (right), North = -Y (up), Viewer = +Z
  function projectGeo(latRad, lonRad, cosCLat, sinCLat, cLon, cx, cy, radius, fov) {
    const cosLat = Math.cos(latRad);
    const sinLat = Math.sin(latRad);
    return projectPrecomputed(cosLat, sinLat, lonRad, cosCLat, sinCLat, cLon, cx, cy, radius, fov);
  }

  function projectPrecomputed(cosLat, sinLat, lonRad, cosCLat, sinCLat, cLon, cx, cy, radius, fov) {
    const dLon = lonRad - cLon;
    const rx = cosLat * Math.sin(dLon);
    const y0 = -sinLat;
    const z0 = cosLat * Math.cos(dLon);

    const ry = y0 * cosCLat + z0 * sinCLat;
    const rz = -y0 * sinCLat + z0 * cosCLat;
    const scale = fov / (fov - rz * radius);
    return {
      sx: cx + rx * radius * scale,
      sy: cy + ry * radius * scale,
      rz: rz,
      scale: scale
    };
  }

  function drawGraticule(cx, cy, radius, fov, cosCLat, sinCLat, cLon, isDark) {
    ctx.save();
    ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.18)" : "rgba(15, 23, 42, 0.13)";
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 1.01, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.09)" : "rgba(15, 23, 42, 0.07)";
    ctx.lineWidth = 0.8;

    const latLines = [0, 30, -30, 60, -60];
    for (let l = 0; l < latLines.length; l++) {
      const phi = latLines[l] * (Math.PI / 180);
      const cosP = Math.cos(phi);
      const sinP = Math.sin(phi);
      let drawing = false;
      ctx.beginPath();
      for (let s = 0; s <= 72; s++) {
        const lam = (s / 72) * Math.PI * 2 - Math.PI;
        const pt = projectPrecomputed(cosP, sinP, lam, cosCLat, sinCLat, cLon, cx, cy, radius, fov);
        if (pt.rz > -0.02) {
          if (!drawing) {
            ctx.moveTo(pt.sx, pt.sy);
            drawing = true;
          } else {
            ctx.lineTo(pt.sx, pt.sy);
          }
        } else {
          drawing = false;
        }
      }
      ctx.stroke();
    }

    for (let m = 0; m < 8; m++) {
      const lam = (m / 8) * Math.PI * 2 - Math.PI;
      let drawing = false;
      ctx.beginPath();
      for (let s = 0; s <= 48; s++) {
        const phi = -Math.PI / 2 + (s / 48) * Math.PI;
        const pt = projectGeo(phi, lam, cosCLat, sinCLat, cLon, cx, cy, radius, fov);
        if (pt.rz > -0.02) {
          if (!drawing) {
            ctx.moveTo(pt.sx, pt.sy);
            drawing = true;
          } else {
            ctx.lineTo(pt.sx, pt.sy);
          }
        } else {
          drawing = false;
        }
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawFrame() {
    ctx.clearRect(0, 0, width, height);
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";

    // Unified right-side anchor & boundary-clamped radial halo so it never clips
    const radius = Math.min(104, Math.max(76, Math.min(width, height) * 0.36));
    const cx = Math.min(width - radius - 22, Math.max(radius + 18, width - 168));
    const cy = Math.max(radius + 14, Math.min(height - radius - 14, height * 0.50));
    const fov = radius * 3.4;

    const cosCLat = Math.cos(centerLat);
    const sinCLat = Math.sin(centerLat);

    const maxSafeHalo = Math.max(24, Math.min(cx, width - cx, cy, height - cy) * 0.92);
    const haloR = Math.min(radius * 1.15, maxSafeHalo);
    const halo = ctx.createRadialGradient(cx, cy, haloR * 0.1, cx, cy, haloR);
    if (isDark) {
      halo.addColorStop(0, "rgba(56, 189, 248, 0.10)");
      halo.addColorStop(0.55, "rgba(15, 23, 42, 0.03)");
      halo.addColorStop(1, "rgba(0, 0, 0, 0)");
    } else {
      halo.addColorStop(0, "rgba(15, 23, 42, 0.06)");
      halo.addColorStop(0.55, "rgba(148, 163, 184, 0.025)");
      halo.addColorStop(1, "rgba(255, 255, 255, 0)");
    }
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
    ctx.fill();

    drawGraticule(cx, cy, radius, fov, cosCLat, sinCLat, centerLon, isDark);

    const projected = new Array(POINTS.length);
    for (let i = 0; i < POINTS.length; i++) {
      const p = POINTS[i];
      const pt = projectPrecomputed(p.cosLat, p.sinLat, p.lonRad, cosCLat, sinCLat, centerLon, cx, cy, radius, fov);
      pt.land = p.land;
      pt.accent = p.accent;
      projected[i] = pt;
    }

    projected.sort(function (a, b) {
      return a.rz - b.rz;
    });

    for (let i = 0; i < projected.length; i++) {
      const pt = projected[i];
      const depth = (pt.rz + 1) * 0.5;
      const baseSize = pt.land ? (0.85 + depth * 1.25) : (0.45 + depth * 0.45);
      const r = baseSize * pt.scale;

      let alpha;
      if (pt.land) {
        alpha = pt.rz > 0 ? (0.34 + depth * 0.58) : (0.04 + depth * 0.12);
      } else {
        alpha = pt.rz > 0 ? (0.05 + depth * 0.08) : 0.02;
      }

      if (isDark) {
        ctx.fillStyle = "rgba(226, 232, 240, " + alpha.toFixed(3) + ")";
      } else {
        ctx.fillStyle = "rgba(15, 23, 42, " + alpha.toFixed(3) + ")";
      }

      ctx.beginPath();
      ctx.arc(pt.sx, pt.sy, r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Always render blue dots exclusively for the 4 tagged countries (US, KR, JP, CN)
    const countryCodes = Object.keys(COUNTRY_COORDS);
    for (let c = 0; c < countryCodes.length; c++) {
      const code = countryCodes[c];
      const target = COUNTRY_COORDS[code];
      const cPt = projectGeo(
        target.lat * (Math.PI / 180),
        target.lon * (Math.PI / 180),
        cosCLat,
        sinCLat,
        centerLon,
        cx,
        cy,
        radius,
        fov
      );
      if (cPt.rz <= 0.05) continue;

      const isLocked = lockedCountry === code;
      const pinColor = isDark ? "56, 189, 248" : "29, 78, 216";
      ctx.save();
      if (isLocked) {
        const ringAlpha = Math.max(0, 0.78 * (1 - pulsePhase));
        const ringRadius = (5 + pulsePhase * 16) * cPt.scale;
        ctx.strokeStyle = "rgba(" + pinColor + ", " + ringAlpha.toFixed(3) + ")";
        ctx.lineWidth = 1.7;
        ctx.beginPath();
        ctx.arc(cPt.sx, cPt.sy, ringRadius, 0, Math.PI * 2);
        ctx.stroke();

        ctx.fillStyle = "rgba(" + pinColor + ", 0.28)";
        ctx.beginPath();
        ctx.arc(cPt.sx, cPt.sy, 7 * cPt.scale, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.fillStyle = isDark ? "#38bdf8" : "#1d4ed8";
      ctx.beginPath();
      ctx.arc(cPt.sx, cPt.sy, (isLocked ? 3.8 : 2.9) * cPt.scale, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = isDark ? "#0b0e14" : "#ffffff";
      ctx.lineWidth = isLocked ? 1.4 : 1.0;
      ctx.stroke();

      if (isLocked) {
        ctx.font = "700 11px ui-monospace, SFMono-Regular, Menlo, monospace";
        const labelX = cPt.sx + 10;
        const labelY = cPt.sy + 4;
        ctx.fillStyle = isDark ? "rgba(15, 23, 42, 0.84)" : "rgba(255, 255, 255, 0.92)";
        const textW = ctx.measureText(target.label).width;
        ctx.fillRect(labelX - 4, labelY - 11, textW + 8, 15);
        ctx.fillStyle = isDark ? "#e2e8f0" : "#0f172a";
        ctx.fillText(target.label, labelX, labelY);
      }
      ctx.restore();
    }
  }

  function shortestAngleDelta(fromAngle, toAngle) {
    let diff = (toAngle - fromAngle) % (Math.PI * 2);
    if (diff > Math.PI) diff -= Math.PI * 2;
    if (diff < -Math.PI) diff += Math.PI * 2;
    return diff;
  }

  function tick() {
    centerLat += (targetCenterLat - centerLat) * 0.11;
    if (lockedCountry && targetCenterLon !== null) {
      const diff = shortestAngleDelta(centerLon, targetCenterLon);
      centerLon += diff * 0.11;
      pulsePhase = (pulsePhase + 0.018) % 1;
    } else {
      centerLon += 0.0022;
    }
    drawFrame();
    window.requestAnimationFrame(tick);
  }

  window.SentryRadarGlobe = {
    focusCountry: function (code) {
      if (!code || !COUNTRY_COORDS[code]) {
        lockedCountry = null;
        targetCenterLon = null;
        targetCenterLat = DEFAULT_LAT_RAD;
        drawFrame();
        return;
      }
      lockedCountry = code;
      targetCenterLat = COUNTRY_COORDS[code].lat * (Math.PI / 180);
      targetCenterLon = COUNTRY_COORDS[code].lon * (Math.PI / 180);
      pulsePhase = 0;
      if (reducedMotion) {
        centerLat = targetCenterLat;
        centerLon = targetCenterLon;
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

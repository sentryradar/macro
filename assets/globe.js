(function () {
  const canvas = document.getElementById("hero-globe");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");

  // Detailed landmass clusters [latCenter, lonCenter, latRadius, lonRadius]
  const LAND_BLOBS = [
    // North America
    [62, -148, 8, 16],
    [62, -114, 12, 26],
    [50, -104, 13, 24],
    [40, -98, 12, 22],
    [34, -84, 8, 12],
    [24, -102, 10, 9],
    [14, -86, 6, 7],
    // Greenland & Iceland
    [73, -40, 9, 15],
    [65, -18, 3, 5],
    // South America
    [4, -68, 9, 12],
    [-8, -56, 13, 16],
    [-20, -56, 12, 12],
    [-38, -66, 14, 7],
    // Europe & UK
    [54, -2, 5, 5],
    [48, 10, 8, 14],
    [54, 24, 9, 16],
    [62, 17, 8, 12],
    [41, -3, 4, 6],
    [42, 14, 5, 5],
    // Africa & Madagascar
    [24, 6, 12, 20],
    [14, 24, 12, 18],
    [4, 22, 11, 14],
    [-12, 25, 13, 11],
    [-26, 24, 9, 8],
    [-19, 47, 6, 3],
    // Middle East
    [26, 46, 10, 12],
    [34, 42, 7, 12],
    // Eurasia / Russia / Central Asia
    [60, 62, 12, 34],
    [62, 112, 12, 38],
    [65, 155, 8, 22],
    [46, 68, 9, 18],
    // India & South Asia
    [22, 78, 12, 10],
    [18, 98, 9, 8],
    // East Asia (China, Korea, Japan)
    [36, 106, 13, 19],
    [42, 124, 8, 9],
    [36.5, 127.8, 3.8, 2.8],
    [36, 138, 6.5, 5],
    // SE Asia & Maritime Archipelago
    [12, 105, 7, 7],
    [-2, 112, 6, 12],
    [-6, 136, 4, 10],
    [12, 122, 5, 4],
    // Australia & New Zealand
    [-24, 134, 11, 16],
    [-33, 147, 6, 7],
    [-42, 172, 5, 4]
  ];

  function isLand(latDeg, lonDeg) {
    for (let i = 0; i < LAND_BLOBS.length; i++) {
      const b = LAND_BLOBS[i];
      const dLat = (latDeg - b[0]) / b[2];
      let dLon = lonDeg - b[1];
      if (dLon > 180) dLon -= 360;
      if (dLon < -180) dLon += 360;
      dLon = dLon / b[3];
      if (dLat * dLat + dLon * dLon <= 1.0) return true;
    }
    return false;
  }

  // High-density Fibonacci sphere: crisp continents + light ocean reference dots
  const POINTS = [];
  const TOTAL = 3400;
  const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));

  for (let i = 0; i < TOTAL; i++) {
    const y = 1 - (i / (TOTAL - 1)) * 2;
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = GOLDEN_ANGLE * i;
    const x = Math.cos(theta) * r;
    const z = Math.sin(theta) * r;

    const lat = Math.asin(y) * (180 / Math.PI);
    const lon = Math.atan2(z, x) * (180 / Math.PI);
    const land = isLand(lat, lon);

    if (land || i % 11 === 0) {
      POINTS.push({
        x: x,
        y: -y,
        z: z,
        land: land,
        accent: land && i % 29 === 0
      });
    }
  }

  let width = 0;
  let height = 0;
  let dpr = 1;
  let angle = 2.2; // Starts facing East Asia / Pacific / Americas edge cleanly
  let pulsePhase = 0;
  let lockedCountry = null;
  let targetAngle = null;
  const COUNTRY_COORDS = {
    US: { lat: 38.9, lon: -77.0, label: "US" },
    KR: { lat: 37.57, lon: 126.98, label: "KR" },
    JP: { lat: 35.68, lon: 139.69, label: "JP" },
    CN: { lat: 39.9, lon: 116.4, label: "CN" }
  };
  const DEFAULT_TILT = 21.5 * (Math.PI / 180);
  let currentTilt = DEFAULT_TILT;
  let targetTilt = DEFAULT_TILT;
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

  function projectPoint(px, py, pz, cosA, sinA, cosT, sinT, cx, cy, radius, fov) {
    const rx = px * cosA - pz * sinA;
    const rz0 = px * sinA + pz * cosA;
    const ry = py * cosT - rz0 * sinT;
    const rz = py * sinT + rz0 * cosT;
    const scale = fov / (fov - rz * radius);
    return {
      sx: cx + rx * radius * scale,
      sy: cy + ry * radius * scale,
      rz: rz,
      scale: scale
    };
  }

  function drawGraticule(cx, cy, radius, fov, cosA, sinA, cosT, sinT, isDark) {
    ctx.save();
    // Subtle outer sphere rim so the Earth silhouette reads unmistakably
    ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.16)" : "rgba(15, 23, 42, 0.11)";
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 1.015, 0, Math.PI * 2);
    ctx.stroke();

    // Faint latitude lines (equator & tropics)
    ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.08)" : "rgba(15, 23, 42, 0.06)";
    ctx.lineWidth = 0.8;
    const latLines = [0, 23.5, -23.5, 48, -48];
    for (let l = 0; l < latLines.length; l++) {
      const phi = latLines[l] * (Math.PI / 180);
      const py = -Math.sin(phi);
      const pr = Math.cos(phi);
      let drawing = false;
      ctx.beginPath();
      for (let s = 0; s <= 72; s++) {
        const lam = (s / 72) * Math.PI * 2;
        const pt = projectPoint(Math.cos(lam) * pr, py, Math.sin(lam) * pr, cosA, sinA, cosT, sinT, cx, cy, radius, fov);
        if (pt.rz > -0.05) {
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

    // Faint longitude meridians
    for (let m = 0; m < 6; m++) {
      const lam = (m / 6) * Math.PI * 2;
      const cosL = Math.cos(lam);
      const sinL = Math.sin(lam);
      let drawing = false;
      ctx.beginPath();
      for (let s = 0; s <= 48; s++) {
        const phi = -Math.PI / 2 + (s / 48) * Math.PI;
        const pr = Math.cos(phi);
        const pt = projectPoint(cosL * pr, -Math.sin(phi), sinL * pr, cosA, sinA, cosT, sinT, cx, cy, radius, fov);
        if (pt.rz > -0.05) {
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

    const isSubHero = !!(canvas.parentElement && canvas.parentElement.classList.contains("hero-stage--sub"));
    const cx = width >= 760 ? width * 0.74 : width * 0.62;
    const cy = isSubHero ? height * 0.52 : height * 0.5;
    const radius = Math.min(width, height) * (isSubHero ? 0.41 : 0.44);
    const fov = radius * 3.2;

    const cosA = Math.cos(angle);
    const sinA = Math.sin(angle);
    const cosT = Math.cos(currentTilt);
    const sinT = Math.sin(currentTilt);

    const halo = ctx.createRadialGradient(cx, cy, radius * 0.2, cx, cy, radius * 1.12);
    if (isDark) {
      halo.addColorStop(0, "rgba(56, 189, 248, 0.08)");
      halo.addColorStop(0.65, "rgba(15, 23, 42, 0.04)");
      halo.addColorStop(1, "rgba(0, 0, 0, 0)");
    } else {
      halo.addColorStop(0, "rgba(15, 23, 42, 0.055)");
      halo.addColorStop(0.65, "rgba(148, 163, 184, 0.03)");
      halo.addColorStop(1, "rgba(255, 255, 255, 0)");
    }
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 1.12, 0, Math.PI * 2);
    ctx.fill();

    drawGraticule(cx, cy, radius, fov, cosA, sinA, cosT, sinT, isDark);

    const projected = [];
    for (let i = 0; i < POINTS.length; i++) {
      const p = POINTS[i];
      const pt = projectPoint(p.x, p.y, p.z, cosA, sinA, cosT, sinT, cx, cy, radius, fov);
      pt.land = p.land;
      pt.accent = p.accent;
      projected.push(pt);
    }

    projected.sort(function (a, b) {
      return a.rz - b.rz;
    });

    for (let i = 0; i < projected.length; i++) {
      const pt = projected[i];
      const depth = (pt.rz + 1) * 0.5;
      const baseSize = pt.land ? (0.85 + depth * 1.5) : (0.5 + depth * 0.55);
      const r = baseSize * pt.scale;

      let alpha;
      if (pt.land) {
        alpha = pt.rz > 0 ? (0.28 + depth * 0.58) : (0.04 + depth * 0.14);
      } else {
        alpha = pt.rz > 0 ? (0.05 + depth * 0.09) : 0.02;
      }

      if (isDark) {
        if (pt.accent && pt.rz > 0.15) {
          ctx.fillStyle = "rgba(56, 189, 248, " + Math.min(0.88, alpha + 0.12).toFixed(3) + ")";
        } else {
          ctx.fillStyle = "rgba(226, 232, 240, " + alpha.toFixed(3) + ")";
        }
      } else {
        if (pt.accent && pt.rz > 0.15) {
          ctx.fillStyle = "rgba(29, 78, 216, " + Math.min(0.78, alpha + 0.1).toFixed(3) + ")";
        } else {
          ctx.fillStyle = "rgba(15, 23, 42, " + alpha.toFixed(3) + ")";
        }
      }

      ctx.beginPath();
      ctx.arc(pt.sx, pt.sy, r, 0, Math.PI * 2);
      ctx.fill();
    }

    if (lockedCountry && COUNTRY_COORDS[lockedCountry]) {
      const target = COUNTRY_COORDS[lockedCountry];
      const phi = target.lat * (Math.PI / 180);
      const lam = target.lon * (Math.PI / 180);
      const pinPt = projectPoint(
        Math.cos(lam) * Math.cos(phi),
        -Math.sin(phi),
        Math.sin(lam) * Math.cos(phi),
        cosA,
        sinA,
        cosT,
        sinT,
        cx,
        cy,
        radius,
        fov
      );

      if (pinPt.rz > -0.1) {
        const ringAlpha = Math.max(0, 0.72 * (1 - pulsePhase));
        const ringRadius = (5 + pulsePhase * 15) * pinPt.scale;
        const pinColor = isDark ? "56, 189, 248" : "29, 78, 216";

        ctx.save();
        ctx.strokeStyle = "rgba(" + pinColor + ", " + ringAlpha.toFixed(3) + ")";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.arc(pinPt.sx, pinPt.sy, ringRadius, 0, Math.PI * 2);
        ctx.stroke();

        ctx.fillStyle = "rgba(" + pinColor + ", 0.24)";
        ctx.beginPath();
        ctx.arc(pinPt.sx, pinPt.sy, 6.5 * pinPt.scale, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = isDark ? "#7dd3fc" : "#1d4ed8";
        ctx.beginPath();
        ctx.arc(pinPt.sx, pinPt.sy, 3.4 * pinPt.scale, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = isDark ? "#0b0e14" : "#ffffff";
        ctx.lineWidth = 1.25;
        ctx.stroke();

        ctx.font = "600 11px ui-monospace, SFMono-Regular, Menlo, monospace";
        const labelX = pinPt.sx + 9;
        const labelY = pinPt.sy + 4;
        ctx.fillStyle = isDark ? "rgba(15, 23, 42, 0.78)" : "rgba(255, 255, 255, 0.88)";
        const textW = ctx.measureText(target.label).width;
        ctx.fillRect(labelX - 4, labelY - 11, textW + 8, 15);
        ctx.fillStyle = isDark ? "#e2e8f0" : "#0f172a";
        ctx.fillText(target.label, labelX, labelY);
        ctx.restore();
      }
    }
  }

  function shortestAngleDelta(fromAngle, toAngle) {
    let diff = (toAngle - fromAngle) % (Math.PI * 2);
    if (diff > Math.PI) diff -= Math.PI * 2;
    if (diff < -Math.PI) diff += Math.PI * 2;
    return diff;
  }

  function tick() {
    currentTilt += (targetTilt - currentTilt) * 0.1;
    if (lockedCountry && targetAngle !== null) {
      const diff = shortestAngleDelta(angle, targetAngle);
      angle += diff * 0.1;
      pulsePhase = (pulsePhase + 0.018) % 1;
    } else {
      angle += 0.0018;
    }
    drawFrame();
    window.requestAnimationFrame(tick);
  }

  window.SentryRadarGlobe = {
    focusCountry: function (code) {
      if (!code || !COUNTRY_COORDS[code]) {
        lockedCountry = null;
        targetAngle = null;
        targetTilt = DEFAULT_TILT;
        drawFrame();
        return;
      }
      lockedCountry = code;
      const phi = COUNTRY_COORDS[code].lat * (Math.PI / 180);
      const lam = COUNTRY_COORDS[code].lon * (Math.PI / 180);
      targetAngle = Math.PI / 2 - lam;
      targetTilt = -phi;
      pulsePhase = 0;
      if (reducedMotion) {
        angle = targetAngle;
        currentTilt = targetTilt;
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
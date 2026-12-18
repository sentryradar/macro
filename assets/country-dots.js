(function () {
  const stage = document.getElementById("hero-country-svg") || document.getElementById("hero-globe");
  if (!stage) return;

  const VIEW_W = 420;
  const VIEW_H = 300;
  const SVG_NS = "http://www.w3.org/2000/svg";

  const WORLD_POLYS = [
    [[71,-156],[70,-140],[69,-124],[68,-100],[64,-84],[61,-78],[58,-64],[53,-56],[47,-53],[45,-61],[44,-66],[41,-70],[40,-74],[37,-76],[35,-75.5],[32,-80.8],[26,-80.1],[25,-81],[29,-83],[30,-88],[29,-95],[26,-97],[21,-97],[19,-96],[21,-90],[21,-87],[18,-88],[15,-84],[11,-83.5],[9,-80],[8,-78],[8,-83],[11,-86],[14,-92],[16,-95],[18,-103],[22,-106],[28,-111],[31,-114],[24,-110],[29,-115],[33,-118],[38,-123],[43,-124.5],[48,-124.5],[52,-128],[57,-135],[60,-146],[59,-152],[55,-162],[59,-165],[64,-166],[66,-162],[69,-163]],
    [[82,-32],[81,-18],[76,-19],[70,-22],[65,-39],[60,-44],[64,-52],[70,-54],[76,-68],[81,-56]],
    [[12,-72],[11,-63],[9,-60],[5,-52],[1,-49],[-4,-38],[-8,-35],[-14,-39],[-22,-41],[-24,-46],[-32,-52],[-38,-57],[-43,-65],[-51,-69],[-55,-67],[-54,-73],[-46,-75],[-38,-73.5],[-30,-71.5],[-20,-70],[-14,-76],[-5,-81],[2,-79],[9,-77]],
    [[36.2,-9.0],[38.5,-9.5],[43.0,-9.0],[43.5,-2.0],[47.0,-3.0],[48.5,-4.5],[50,2],[53,5],[54,9],[57,9],[55,13],[59,5],[63,7],[69,16],[71,26],[69,32],[67,42],[68,60],[72,72],[75,100],[73,128],[70,155],[68,178],[65,178],[60,166],[52,156],[56,160],[60,150],[58,140],[54,137],[52,141],[46,138],[42.5,130.7],[40.1,124.4],[38.9,121.6],[40,119.5],[38.5,117.7],[37.5,122.4],[35.5,119.8],[32,121.8],[30,121.5],[26,119.8],[22.4,114.2],[20.5,110.2],[21.5,108],[17,107.2],[11,109.2],[9,105],[13.5,100.5],[7,101.5],[1.4,103.8],[7,98.5],[16.5,97],[22,91.8],[20,86.5],[13,80.3],[8.1,77.5],[15,74],[21,72.5],[24.8,67],[25.5,57],[26.5,56],[24,54],[22.5,59.8],[13,45],[15,43],[28,34.8],[31.2,34.2],[36,36],[36.5,27],[40,26],[41,28],[38,24],[37,22],[40,19],[45,13],[42,16],[38,16],[39,12],[44,9],[43,4],[41,2],[37,-2],[36.2,-5.5]],
    [[58.6,-5],[58.5,-3],[57,-2],[55,-1.5],[52.8,1.7],[51.2,1.4],[50.1,-5.5],[52,-5],[54.5,-3.5],[56.5,-6]],
    [[35.2,-5.8],[37,10],[33,12],[31,20],[31.0,31.6],[29.5,32.2],[26,34.2],[16,39.5],[11,51],[4,47],[-4,40],[-14,41],[-26,33],[-34.5,20],[-33,18],[-23,14.5],[-12,13.5],[-2,9.5],[4,9],[5,2],[5,-8],[12,-17],[21,-17],[28,-13],[34,-7]],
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

  function el(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        node.setAttribute(k, String(attrs[k]));
      });
    }
    return node;
  }

  function starPoints(cx, cy, outerR, innerR, rot) {
    const pts = [];
    for (let i = 0; i < 10; i++) {
      const r = i % 2 === 0 ? outerR : innerR;
      const a = (rot || -Math.PI / 2) + (i * Math.PI) / 5;
      pts.push((cx + Math.cos(a) * r).toFixed(2) + "," + (cy + Math.sin(a) * r).toFixed(2));
    }
    return pts.join(" ");
  }

  function buildFlagGroup(clipId, code, bx, by, bw, bh, isDark) {
    const g = el("g", { "clip-path": "url(#" + clipId + ")" });

    if (code === "ALL") {
      g.appendChild(el("rect", {
        x: 0, y: 0, width: VIEW_W, height: VIEW_H,
        fill: isDark ? "#5B92E5" : "#3B82F6"
      }));
      return g;
    }

    if (code === "KR") {
      g.appendChild(el("rect", {
        x: 0, y: 0, width: VIEW_W, height: VIEW_H,
        fill: isDark ? "#f1f5f9" : "#dbe4ee"
      }));
      const tcx = bx + bw * 0.50;
      const tcy = by + bh * 0.48;
      const tr = Math.min(bw, bh) * 0.22;

      const taegeuk = el("g", {
        transform: "translate(" + tcx.toFixed(2) + "," + tcy.toFixed(2) + ") rotate(-30)"
      });
      const rHalf = (tr * 0.5).toFixed(2);
      const rFull = tr.toFixed(2);
      // Red upper half + swirl
      taegeuk.appendChild(el("path", {
        d: "M " + (-tr).toFixed(2) + " 0 " +
           "A " + rFull + " " + rFull + " 0 0 1 " + rFull + " 0 " +
           "A " + rHalf + " " + rHalf + " 0 0 1 0 0 " +
           "A " + rHalf + " " + rHalf + " 0 0 0 " + (-tr).toFixed(2) + " 0 Z",
        fill: "#cd2e3a"
      }));
      // Blue lower half + swirl
      taegeuk.appendChild(el("path", {
        d: "M " + rFull + " 0 " +
           "A " + rFull + " " + rFull + " 0 0 1 " + (-tr).toFixed(2) + " 0 " +
           "A " + rHalf + " " + rHalf + " 0 0 1 0 0 " +
           "A " + rHalf + " " + rHalf + " 0 0 0 " + rFull + " 0 Z",
        fill: "#0047a0"
      }));
      g.appendChild(taegeuk);

      // 4 corner trigrams
      const triColor = isDark ? "#1e293b" : "#0f172a";
      const bars = [[-1, -1], [1, -1], [-1, 1], [1, 1]];
      bars.forEach(function (pair) {
        const tx = (tcx + pair[0] * tr * 1.45).toFixed(2);
        const ty = (tcy + pair[1] * tr * 1.15).toFixed(2);
        const deg = (pair[0] * pair[1] * 37).toFixed(1);
        const tg = el("g", { transform: "translate(" + tx + "," + ty + ") rotate(" + deg + ")" });
        for (let k = -1; k <= 1; k++) {
          tg.appendChild(el("rect", {
            x: (-tr * 0.42).toFixed(2),
            y: (k * tr * 0.22 - tr * 0.06).toFixed(2),
            width: (tr * 0.84).toFixed(2),
            height: (tr * 0.12).toFixed(2),
            fill: triColor
          }));
        }
        g.appendChild(tg);
      });
      return g;
    }

    if (code === "US") {
      const sh = bh / 13;
      const whiteCol = isDark ? "#ffffff" : "#f1f5f9";
      for (let i = 0; i < 13; i++) {
        g.appendChild(el("rect", {
          x: 0,
          y: (by + i * sh).toFixed(2),
          width: VIEW_W,
          height: (sh + 0.8).toFixed(2),
          fill: i % 2 === 0 ? "#B22234" : whiteCol
        }));
      }
      const cw = bw * 0.40;
      const ch = sh * 7;
      g.appendChild(el("rect", {
        x: bx.toFixed(2),
        y: by.toFixed(2),
        width: cw.toFixed(2),
        height: ch.toFixed(2),
        fill: "#0A3161"
      }));
      const starOuter = Math.max(2.2, Math.min(cw / 16.5, ch / 13.5));
      const starInner = starOuter * 0.39;
      for (let r = 0; r < 9; r++) {
        const count = r % 2 === 0 ? 6 : 5;
        const sy = by + ch * ((r + 1) / 10);
        for (let k = 0; k < count; k++) {
          const sx = r % 2 === 0
            ? bx + cw * ((k * 2 + 1) / 12)
            : bx + cw * ((k * 2 + 2) / 12);
          g.appendChild(el("polygon", {
            points: starPoints(sx, sy, starOuter, starInner, -Math.PI / 2),
            fill: "#ffffff"
          }));
        }
      }
      return g;
    }

    if (code === "JP") {
      g.appendChild(el("rect", {
        x: 0, y: 0, width: VIEW_W, height: VIEW_H,
        fill: isDark ? "#f1f5f9" : "#dbe4ee"
      }));
      g.appendChild(el("circle", {
        cx: (bx + bw * 0.52).toFixed(2),
        cy: (by + bh * 0.50).toFixed(2),
        r: (Math.min(bw, bh) * 0.24).toFixed(2),
        fill: "#bc002d"
      }));
      return g;
    }

    if (code === "CN") {
      g.appendChild(el("rect", {
        x: 0, y: 0, width: VIEW_W, height: VIEW_H,
        fill: "#de2910"
      }));
      const sx = bx + bw * 0.24;
      const sy = by + bh * 0.30;
      const sr = Math.min(bw, bh) * 0.11;
      g.appendChild(el("polygon", {
        points: starPoints(sx, sy, sr, sr * 0.4, -Math.PI / 2),
        fill: "#ffde00"
      }));
      const smalls = [[0.38, 0.18], [0.43, 0.26], [0.43, 0.37], [0.38, 0.45]];
      smalls.forEach(function (pt, idx) {
        g.appendChild(el("polygon", {
          points: starPoints(bx + bw * pt[0], by + bh * pt[1], sr * 0.38, sr * 0.16, idx * 0.3),
          fill: "#ffde00"
        }));
      });
      return g;
    }

    if (code === "EU") {
      g.appendChild(el("rect", {
        x: 0, y: 0, width: VIEW_W, height: VIEW_H,
        fill: "#003399"
      }));
      const ecx = bx + bw * 0.50;
      const ecy = by + bh * 0.50;
      const ringR = Math.min(bw, bh) * 0.28;
      const starR = Math.max(5.5, Math.min(bw, bh) * 0.048);
      for (let i = 0; i < 12; i++) {
        const a = (i * Math.PI * 2) / 12 - Math.PI / 2;
        g.appendChild(el("polygon", {
          points: starPoints(ecx + Math.cos(a) * ringR, ecy + Math.sin(a) * ringR, starR, starR * 0.42, -Math.PI / 2),
          fill: "#ffcc00"
        }));
      }
      return g;
    }

    return g;
  }

  function buildCountrySvg(code, def, isDark) {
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
    const scale = Math.min((VIEW_W - pad * 2) / spanX, (VIEW_H - pad * 2) / spanY);
    const drawW = spanX * scale;
    const drawH = spanY * scale;
    const ox = (VIEW_W - drawW) * 0.5;
    const oy = (VIEW_H - drawH) * 0.5;

    let pathD = "";
    projPolys.forEach(function (poly) {
      poly.forEach(function (pt, idx) {
        const sx = (ox + (pt.rx - minRx) * scale).toFixed(2);
        const sy = (oy + (pt.ry - minRy) * scale).toFixed(2);
        pathD += (idx === 0 ? "M " : "L ") + sx + " " + sy + " ";
      });
      pathD += "Z ";
    });

    const svg = el("svg", {
      class: "hero-country-svg",
      viewBox: "0 0 " + VIEW_W + " " + VIEW_H,
      "aria-hidden": "true"
    });

    const clipId = "macro-clip-" + code.toLowerCase();
    const defs = el("defs");
    const clipPath = el("clipPath", { id: clipId });
    clipPath.appendChild(el("path", { d: pathD }));
    defs.appendChild(clipPath);
    svg.appendChild(defs);

    svg.appendChild(buildFlagGroup(clipId, code, ox, oy, drawW, drawH, isDark));

    svg.appendChild(el("path", {
      d: pathD,
      fill: "none",
      stroke: isDark ? "rgba(148, 163, 184, 0.52)" : "#475569",
      "stroke-width": isDark ? "1.6" : "2.3",
      "stroke-linejoin": "round",
      "stroke-linecap": "round"
    }));

    if (def.fixedDots && def.fixedDots.length) {
      def.fixedDots.forEach(function (fd) {
        const fp = toProj(fd.lat, fd.lon);
        const sx = (ox + (fp.rx - minRx) * scale).toFixed(2);
        const sy = (oy + (fp.ry - minRy) * scale).toFixed(2);
        svg.appendChild(el("circle", {
          cx: sx,
          cy: sy,
          r: "3.2",
          fill: isDark ? "#e2e8f0" : "#475569",
          stroke: isDark ? "#0b0e14" : "#ffffff",
          "stroke-width": "1"
        }));
      });
    }

    if (def.capital) {
      const cp = toProj(def.capital.lat, def.capital.lon);
      const csx = (ox + (cp.rx - minRx) * scale).toFixed(2);
      const csy = (oy + (cp.ry - minRy) * scale).toFixed(2);
      const pinStroke = isDark ? "#38bdf8" : "#1d4ed8";
      const pinHalo = isDark ? "rgba(56, 189, 248, 0.28)" : "rgba(29, 78, 216, 0.25)";

      svg.appendChild(el("circle", {
        class: "macro-cap-pulse",
        cx: csx,
        cy: csy,
        r: "5",
        fill: "none",
        stroke: pinStroke,
        "stroke-width": "1.8"
      }));
      svg.appendChild(el("circle", {
        cx: csx,
        cy: csy,
        r: "7.5",
        fill: pinHalo
      }));
      svg.appendChild(el("circle", {
        cx: csx,
        cy: csy,
        r: "4.2",
        fill: pinStroke,
        stroke: isDark ? "#0b0e14" : "#ffffff",
        "stroke-width": "1.5"
      }));
    }

    return svg;
  }

  let targetCode = "ALL";
  let currentSvg = null;

  function layoutSvg() {
    if (!currentSvg) return;
    const stageRect = stage.getBoundingClientRect();
    const width = Math.max(1, stageRect.width);
    const height = Math.max(1, stageRect.height);
    const textEl = document.querySelector(".hero-text-col--briefing");
    const textRect = textEl ? textEl.getBoundingClientRect() : null;
    const isStacked = width < 960;

    let boxSize, cx, cy;
    if (isStacked) {
      const gap = 14;
      const textBottom = textRect ? (textRect.bottom - stageRect.top) + gap : height * 0.42;
      const availH = Math.max(140, height - textBottom - gap);
      boxSize = Math.min(width * 0.84, availH * 0.96, 270);
      cx = width * 0.50;
      cy = textBottom + availH * 0.50;
    } else {
      const textRight = textRect ? (textRect.right - stageRect.left) + 28 : width * 0.58;
      const availW = Math.max(220, width - textRight - 16);
      boxSize = Math.min(availW * 0.96, height * 0.86, 350);
      cx = Math.max(textRight + boxSize * 0.5, width * 0.76);
      cy = Math.max(boxSize * 0.5 + 16, height * 0.52);
    }

    const aspect = VIEW_W / VIEW_H;
    const svgW = boxSize * 1.12;
    const svgH = svgW / aspect;
    currentSvg.style.width = Math.round(svgW) + "px";
    currentSvg.style.height = Math.round(svgH) + "px";
    currentSvg.style.left = Math.round(cx - svgW * 0.5) + "px";
    currentSvg.style.top = Math.round(cy - svgH * 0.5) + "px";
  }

  function renderCountry(animateSwitch) {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const def = SHAPES_DEF[targetCode] || SHAPES_DEF.ALL;
    const nextSvg = buildCountrySvg(targetCode, def, isDark);

    if (animateSwitch) {
      nextSvg.classList.add("is-switching");
    }

    stage.innerHTML = "";
    stage.appendChild(nextSvg);
    currentSvg = nextSvg;
    layoutSvg();

    if (animateSwitch) {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(function () {
          if (currentSvg === nextSvg) {
            nextSvg.classList.remove("is-switching");
          }
        });
      });
    }
  }

  window.SentryRadarCountryDots = {
    focusCountry: function (code) {
      const next = SHAPES_DEF[code] ? code : "ALL";
      const changed = next !== targetCode;
      targetCode = next;
      const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      renderCountry(changed && !reducedMotion);
    }
  };

  renderCountry(false);

  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(layoutSvg).observe(stage);
  } else {
    window.addEventListener("resize", layoutSvg);
  }

  if (typeof MutationObserver !== "undefined") {
    new MutationObserver(function () {
      renderCountry(false);
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
})();

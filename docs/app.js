import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const ACC = "#f28c28", GRAY = "#5ba4e6", MUTED = "#a0a0a0", LINE = "#2a2a2a";
const $ = (id) => document.getElementById(id);
const getJSON = (u) => fetch(u).then((r) => r.json());

function tabs(el, items, onSelect, first = 0) {
  el.innerHTML = "";
  const buttons = items.map(([key, label], i) => {
    const b = document.createElement("button");
    b.textContent = label; b.setAttribute("role", "tab");
    b.onclick = () => { buttons.forEach((x) => x.setAttribute("aria-selected", x === b)); onSelect(key); };
    el.appendChild(b);
    return b;
  });
  buttons[first].click();
}
const whenChart = () => new Promise((res) => {
  const t = () => (window.Chart ? res(window.Chart) : setTimeout(t, 50)); t();
});

// ---------------------------------------------------------------- training
async function initTraining() {
  const data = await getJSON("data/training.json");
  const Chart = await whenChart();
  Chart.defaults.color = MUTED; Chart.defaults.borderColor = LINE;
  let run = null, timer = null;
  const chart = new Chart($("curve"), {
    type: "line",
    data: { datasets: [] },
    options: {
      animation: false, maintainAspectRatio: false, parsing: false,
      scales: { x: { type: "linear", title: { display: true, text: "iteration" } },
        y: { min: 0, max: 100, title: { display: true, text: "% pixels, exact column" } } },
      plugins: { legend: { labels: { boxWidth: 12 } } },
    },
    plugins: [{ id: "marker", afterDatasetsDraw(c) {
      const it = c.$markerIt; if (it == null) return;
      const x = c.scales.x.getPixelForValue(it), { top, bottom } = c.chartArea, g = c.ctx;
      g.save(); g.strokeStyle = "#fff"; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(x, top); g.lineTo(x, bottom); g.stroke(); g.restore();
    } }],
  });
  const slider = $("frame-slider");
  const show = (i) => {
    const r = data[run];
    $("train-frame").src = `img/train/${run}/${String(i).padStart(3, "0")}.jpg`;
    const it = r.full_it[Math.min(i, r.full_it.length - 1)];
    $("frame-label").textContent = `iteration ${it} · ${r.full_exact[Math.min(i, r.full_exact.length - 1)]}%`;
    chart.$markerIt = it; chart.draw();
  };
  slider.oninput = () => show(+slider.value);
  $("play").onclick = () => {
    if (timer) { clearInterval(timer); timer = null; $("play").textContent = "▶"; return; }
    $("play").textContent = "❚❚";
    timer = setInterval(() => {
      slider.value = (+slider.value + 1) % (+slider.max + 1); show(+slider.value);
    }, 250);
  };
  tabs($("run-tabs"), Object.keys(data).map((k) => [k, k]), (k) => {
    run = k; const r = data[k];
    $("run-desc").textContent = r.description;
    chart.data.datasets = [
      { label: "mini-batch (noisy)", data: r.it.map((x, i) => ({ x, y: r.exact[i] })), borderColor: "#555",
        borderWidth: 1, pointRadius: 0 },
      { label: "full frame", data: r.full_it.map((x, i) => ({ x, y: r.full_exact[i] })), borderColor: ACC,
        borderWidth: 2.5, pointRadius: 0 },
    ];
    chart.update();
    slider.max = r.frames - 1; slider.value = 0; show(0);
    $("evolution").src = `img/train/${k}/evolution.jpg`;
  }, Object.keys(data).indexOf("exp2"));
}

// ---------------------------------------------------------------- comparison
const colorFor = (key) => (key.startsWith("exp") ? ACC : key.startsWith("gray") ? GRAY : "#6b6b6b");

async function initComparison(scenes) {
  const Chart = await whenChart();
  const bars = new Chart($("bars"), {
    type: "bar",
    data: { labels: [], datasets: [{ data: [], backgroundColor: [] }] },
    options: {
      indexAxis: "y", animation: { duration: 300 }, maintainAspectRatio: false,
      scales: { x: { min: 0, max: 100, title: { display: true, text: "% of object pixels within 1 column" } },
        y: { ticks: { color: "#ddd" } } },
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => ` ${c.raw}%` } } },
    },
  });
  tabs($("scene-tabs"), scenes.map((s) => [s.id, s.title]), (id) => {
    const s = scenes.find((x) => x.id === id);
    $("scene-photo").src = `img/${id}/photo.jpg`;
    $("scene-desc").textContent = s.description;
    const ms = s.methods.filter((m) => m.within1 != null).sort((a, b) => b.within1 - a.within1);
    bars.data.labels = ms.map((m) => `${m.label} (${m.images})`);
    bars.data.datasets[0].data = ms.map((m) => m.within1);
    bars.data.datasets[0].backgroundColor = ms.map((m) => colorFor(m.key));
    bars.update();
    $("depthcmp-fig").hidden = !s.has_depth_comparison;
    if (s.has_depth_comparison) $("depthcmp").src = `img/${id}/depth_comparison.jpg`;
  });
}

// ---------------------------------------------------------------- 3D viewer
function turbo(t) {   // Google's Turbo colormap, polynomial approximation
  t = Math.min(1, Math.max(0, t));
  const r = 0.13572138 + t * (4.6153926 + t * (-42.66032258 + t * (132.13108234 + t * (-152.94239396 + t * 59.28637943))));
  const g = 0.09140261 + t * (2.19418839 + t * (4.84296658 + t * (-14.18503333 + t * (4.27729857 + t * 2.82956604))));
  const b = 0.1066733 + t * (12.64194608 + t * (-60.58204836 + t * (110.36276771 + t * (-89.90310912 + t * 27.34824973))));
  return [r, g, b].map((v) => Math.min(1, Math.max(0, v)));
}

async function initViewer(scenes) {
  const make = (canvas) => {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    const scene = new THREE.Scene(); scene.background = new THREE.Color(0x000000);
    const geom = new THREE.BufferGeometry();
    const mat = new THREE.PointsMaterial({ size: 2, sizeAttenuation: false, vertexColors: true });
    scene.add(new THREE.Points(geom, mat));
    return { renderer, scene, geom, mat, canvas };
  };
  const L = make($("v-left")), R = make($("v-right"));
  const camera = new THREE.PerspectiveCamera(35, 4 / 3, 1, 5000);
  const controls = new OrbitControls(camera, $("v-left"));
  const controls2 = new OrbitControls(camera, $("v-right"));
  [controls, controls2].forEach((c) => { c.enableDamping = true; c.autoRotateSpeed = 1.2; });
  controls2.addEventListener("change", () => controls.target.copy(controls2.target));
  controls.addEventListener("change", () => controls2.target.copy(controls.target));

  const cache = new Map();
  const load = async (sceneId, key) => {
    const u = `data/${sceneId}/${key}.bin`;
    if (!cache.has(u)) cache.set(u, fetch(u).then((r) => r.arrayBuffer()).then((b) => key === "intensity" ? new Uint8Array(b) : new Int16Array(b)));
    return cache.get(u);
  };
  let cur = scenes[0];
  const fill = async (view, key) => {
    const [I, D] = await Promise.all([load(cur.id, "intensity"), load(cur.id, key)]);
    const w = cur.width, h = cur.height, zs = +$("v-depth").value * 0.5, byDepth = $("v-color").value === "depth";
    const pos = [], col = [];
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const k = j * w + i, d = D[k];
      if (d === -32768) continue;
      const z = d / cur.depth_scale;
      pos.push(i - w / 2, h / 2 - j, z * zs);
      if (byDepth) { const c = turbo((z + 10) / 140); const s = 0.35 + 0.65 * I[k] / 255; col.push(c[0] * s, c[1] * s, c[2] * s); }
      else { const v = Math.pow(I[k] / 255, 0.8); col.push(v, v, v); }
    }
    view.geom.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    view.geom.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    view.geom.computeBoundingSphere();
    return pos.length / 3;
  };
  const methodSel = $("v-method"), sceneSel = $("v-scene");
  scenes.forEach((s) => sceneSel.add(new Option(s.title, s.id)));
  const fillMethods = () => {
    const prev = methodSel.value || "exp2";
    methodSel.innerHTML = "";
    cur.methods.filter((m) => m.key !== "gt").forEach((m) => methodSel.add(new Option(`${m.label} (${m.images} images)`, m.key)));
    methodSel.value = cur.methods.some((m) => m.key === prev) ? prev : "exp2";
  };
  const refresh = async () => {
    const m = cur.methods.find((x) => x.key === methodSel.value);
    $("v-right-label").textContent = `${m.label} · ${m.images} images`;
    $("v-left-label").textContent = "Ground truth · 40 patterns";
    await Promise.all([fill(L, "gt"), fill(R, methodSel.value)]);
    $("v-note").textContent = (m.within1 != null ? `${m.label}: ${m.within1}% of object pixels within 1 column. ` : "") +
      "Points more than 40 columns behind or 160 in front of the board are gross decoding errors and are not drawn.";
  };
  const resetCam = () => {
    controls.target.set(0, -20, 40); controls2.target.copy(controls.target);
    camera.position.set(-260, 90, 500); controls.update();
  };
  sceneSel.onchange = () => { cur = scenes.find((s) => s.id === sceneSel.value); fillMethods(); refresh(); };
  methodSel.onchange = refresh;
  $("v-color").onchange = refresh; $("v-depth").oninput = refresh;
  $("v-size").oninput = () => { L.mat.size = R.mat.size = +$("v-size").value; };
  sceneSel.value = "scene2_cups"; cur = scenes.find((s) => s.id === "scene2_cups"); fillMethods(); resetCam(); refresh();

  let visible = false;
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; }).observe($("viewer"));
  const resize = (v) => {
    const { clientWidth: w, clientHeight: h } = v.canvas;
    if (v.canvas.width !== Math.floor(w * v.renderer.getPixelRatio())) v.renderer.setSize(w, h, false);
  };
  const t0 = performance.now();
  (function loop() {
    requestAnimationFrame(loop);
    if (!visible) return;
    if ($("v-rotate").checked) {   // gentle swing instead of a full turn, so the scene stays readable
      const t = (performance.now() - t0) / 1000;
      const r = Math.hypot(camera.position.x - controls.target.x, camera.position.z - controls.target.z);
      const a = -0.25 + 0.6 * Math.sin(t * 0.45);
      camera.position.x = controls.target.x + r * Math.sin(a);
      camera.position.z = controls.target.z + r * Math.cos(a);
      camera.lookAt(controls.target);
    } else { controls.update(); }
    [L, R].forEach((v) => { resize(v); camera.aspect = v.canvas.clientWidth / v.canvas.clientHeight; camera.updateProjectionMatrix(); v.renderer.render(v.scene, camera); });
  })();
}

const { scenes } = await getJSON("data/scenes.json");
initTraining();
initComparison(scenes);
initViewer(scenes);

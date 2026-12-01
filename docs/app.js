let TABLES = null;
let REGISTRY = null;
let SHARED_MAP = new Map();

const state = {
  stepCounter: 0,
  stopperIndex: 0,
  currentNode: 0,
};

const STOPPERS = [
  { name: "N_male_V", angle: 0, x: 180, y: 14 },
  { name: "W_female_45", angle: 90, x: 346, y: 180 },
  { name: "S_female_V", angle: 180, x: 180, y: 346 },
  { name: "E_male_ball", angle: 270, x: 14, y: 180 },
];

// --- ЗАГРУЗКА JSON-ТАБЛИЦ И РЕЕСТРА ---
async function initApp() {
  const codecBadge = document.getElementById("status-codec");
  const regBadge = document.getElementById("status-registry");

  try {
    const res = await fetch("./codec_tables.json");
    if (!res.ok) throw new Error(res.statusText);
    TABLES = await res.json();
    codecBadge.textContent = "codec_tables.json: ОК";
    codecBadge.classList.add("ok");
  } catch (e) {
    codecBadge.textContent = "codec_tables.json: ошибка загрузки";
    codecBadge.classList.add("err");
    return;
  }

  try {
    const resReg = await fetch("../valves_registry.json");
    if (!resReg.ok) throw new Error(resReg.statusText);
    REGISTRY = await resReg.json();
    (REGISTRY.shared_valve_ids_between_basins_and_zodiac || []).forEach((item) => {
      SHARED_MAP.set(item.node_id, item);
    });
    regBadge.textContent = `valves_registry.json: ${SHARED_MAP.size} общих узлов`;
    regBadge.classList.add("ok");
  } catch (e) {
    regBadge.textContent = "valves_registry.json: не найден (локальный режим)";
  }

  renderStoppersSVG();
  renderNodesGrid();
  updateTelemetry();
  bindEvents();
  synthesizeWord();
}

// --- ЛОГИКА КОДЕКА (1:1 С PYTHON) ---
function resetFull() {
  state.stepCounter = 0;
  state.stopperIndex = 0;
  updateTelemetry();
}

function shiftSoft() {
  const period = TABLES.STOPPER_PERIOD || 17;
  state.stopperIndex = (state.stopperIndex + 1) % 4;
  state.stepCounter = (Math.floor(state.stepCounter / period) + 1) * period;
  updateTelemetry();
}

function lineReset() {
  const period = TABLES.STOPPER_PERIOD || 17;
  if (state.stepCounter % period !== 0) {
    state.stepCounter = (Math.floor(state.stepCounter / period) + 1) * period;
    state.stopperIndex = (state.stopperIndex + 1) % 4;
  }
  updateTelemetry();
}

function sortedKeys(obj) {
  return Object.keys(obj).filter(Boolean).sort((a, b) => b.length - a.length);
}

function rosettePermute(word) {
  let w = word.toLowerCase().trim();
  let r2 = 0;
  for (const r of sortedKeys(TABLES.RING_2_BUS)) {
    if (w.startsWith(r)) {
      r2 = TABLES.RING_2_BUS[r];
      w = w.slice(r.length);
      break;
    }
  }

  let r4 = 0;
  for (const u of sortedKeys(TABLES.RING_4_INDEX)) {
    if (w.endsWith(u)) {
      r4 = TABLES.RING_4_INDEX[u];
      w = w.slice(0, w.length - u.length);
      break;
    }
  }

  let r3 = 2;
  if (Object.prototype.hasOwnProperty.call(TABLES.RING_3_ZONE, w)) {
    r3 = TABLES.RING_3_ZONE[w];
  } else if (w === "") {
    r3 = TABLES.RING_3_ZONE[""] ?? 2;
  } else {
    throw new Error(`Неизвестная зона '${w}'`);
  }

  const baseNodeId = (r2 * 24 + r3 * 8 + r4) % 216;
  return { r2, r3, r4, baseNodeId };
}

function decodeWord(rawToken, isNewEntry = false) {
  let raw = rawToken.toLowerCase().trim();
  let wasReset = false;
  let hadLineM = false;

  const gallows = TABLES.SHORT_GALLOWS || [];
  const pfxList = ["", "o", "qo", "q", "d", "y"];
  const startsWithGallows = gallows.some(
    (g) => raw.startsWith(g) || pfxList.some((p) => p && raw.startsWith(p + g))
  );

  if (isNewEntry && startsWithGallows && raw.length > 3) {
    resetFull();
    wasReset = true;
  }

  if (raw === "m") {
    lineReset();
    return { isControl: true, label: "[m]" };
  }

  let payload = raw;
  if (payload.endsWith("m") && payload.length > 1) {
    payload = payload.slice(0, -1);
    hadLineM = true;
  }

  let w = payload;
  let prefix = "";
  for (const p of sortedKeys(TABLES.RING_1_ENTRY)) {
    if (w.startsWith(p) && w.length > p.length) {
      prefix = p;
      w = w.slice(p.length);
      break;
    }
  }

  const rosette = rosettePermute(w);
  const r1 = prefix ? TABLES.RING_1_ENTRY[prefix] ?? 0 : 0;
  const stopper = STOPPERS[state.stopperIndex];
  const shift = (r1 + state.stopperIndex) % 8;
  const nodeId = (rosette.baseNodeId + shift * 27) % 216;

  const period = TABLES.STOPPER_PERIOD || 17;
  state.stepCounter += 1;
  if (state.stepCounter % period === 0) {
    state.stopperIndex = (state.stopperIndex + 1) % 4;
  }

  if (hadLineM) lineReset();

  state.currentNode = nodeId;
  updateTelemetry(shift);
  highlightGridNode(nodeId);

  const pad = String(nodeId).padStart(3, "0");
  return {
    word: raw,
    payload,
    nodeId,
    code: `${r1}.${rosette.r2}.${rosette.r3}.${rosette.r4}`,
    label: r1 <= 1 ? `VALVA_${pad}` : `VALVA_${pad}[M${r1}]`,
    stopper: stopper.name,
    wasReset,
    hadLineM,
  };
}

// --- ОБРАТНЫЙ СИНТЕЗАТОР ---
function synthesizeWord() {
  if (!TABLES) return;
  const targetId = Math.max(0, Math.min(215, parseInt(document.getElementById("synth-node").value, 10) || 0));
  const r1 = parseInt(document.getElementById("synth-prefix").value, 10) || 0;
  const stopperIdx = parseInt(document.getElementById("synth-stopper").value, 10) || 0;

  const shift = (r1 + stopperIdx) % 8;
  const baseNodeId = (((targetId - shift * 27) % 216) + 216) % 216;

  const r2 = Math.floor(baseNodeId / 24) % 9;
  const rem = baseNodeId % 24;
  const r3 = Math.floor(rem / 8);
  const r4 = rem % 8;

  const word = `${TABLES.REV_R1[r1] || ""}${TABLES.REV_R2[r2] || ""}${TABLES.REV_R3[r3] || ""}${TABLES.REV_R4[r4] || ""}`;
  const pad = String(targetId).padStart(3, "0");
  const sharedInfo = SHARED_MAP.get(targetId);

  const box = document.getElementById("synth-result");
  box.innerHTML = `
    <div>Каноническое слово EVA: <strong style="color:var(--accent);font-size:1.2rem">${word}</strong></div>
    <div style="margin-top:6px;color:var(--muted)">
      Узел: <strong>VALVA_${pad}</strong> • Базовый адрес Розетки: <strong>${baseNodeId}</strong> (шина R2=${r2}, зона R3=${r3}, сектор R4=${r4}) • Сдвиг вольвеллы: +${shift}×27
    </div>
    ${
      sharedInfo
        ? `<div style="margin-top:6px;color:var(--shared)">★ Сквозной клапан: встречается в Бассейнах (${sharedInfo.count_in_basins}×) и Зодиаке (${sharedInfo.count_in_zodiac}×)</div>`
        : ""
    }
  `;

  state.currentNode = targetId;
  highlightGridNode(targetId);
  inspectNode(targetId);
}

// --- ВИЗУАЛИЗАЦИЯ И СОБЫТИЯ ---
function renderStoppersSVG() {
  const layer = document.getElementById("stoppers-layer");
  layer.innerHTML = STOPPERS.map(
    (s, i) => `
    <circle id="stp-dot-${i}" cx="${s.x}" cy="${s.y}" r="8" class="stopper-node ${i === 0 ? "active" : ""}" />
  `
  ).join("");
}

function updateTelemetry(lastShift = 0) {
  const stp = STOPPERS[state.stopperIndex];
  const period = TABLES ? TABLES.STOPPER_PERIOD : 17;
  document.getElementById("tel-stopper").textContent = `${stp.name} (${stp.angle}°)`;
  document.getElementById("tel-step").textContent = `${state.stepCounter % period} / ${period} (всего: ${state.stepCounter})`;
  document.getElementById("tel-shift").textContent = `+${lastShift} (×27)`;

  STOPPERS.forEach((_, i) => {
    const el = document.getElementById(`stp-dot-${i}`);
    if (el) el.classList.toggle("active", i === state.stopperIndex);
  });

  const angle = (state.currentNode / 216) * 360;
  const needle = document.getElementById("rotor-needle");
  if (needle) needle.style.transform = `rotate(${angle}deg)`;
  const hub = document.getElementById("hub-node-text");
  if (hub) hub.textContent = String(state.currentNode).padStart(3, "0");
}

function renderNodesGrid() {
  const grid = document.getElementById("nodes-grid");
  let html = "";
  for (let i = 0; i < 216; i++) {
    const isShared = SHARED_MAP.has(i);
    html += `<div class="node-cell ${isShared ? "shared" : ""}" data-id="${i}" title="VALVA_${String(i).padStart(3, "0")}">${i}</div>`;
  }
  grid.innerHTML = html;
}

function highlightGridNode(nodeId) {
  document.querySelectorAll(".node-cell.current").forEach((el) => el.classList.remove("current"));
  const cell = document.querySelector(`.node-cell[data-id="${nodeId}"]`);
  if (cell) cell.classList.add("current");
}

function inspectNode(nodeId) {
  const r2 = Math.floor(nodeId / 24) % 9;
  const rem = nodeId % 24;
  const r3 = Math.floor(rem / 8);
  const r4 = rem % 8;
  const pad = String(nodeId).padStart(3, "0");
  const shared = SHARED_MAP.get(nodeId);

  document.getElementById("node-inspector").innerHTML = `
    <strong>VALVA_${pad}</strong> (ID=${nodeId}) → Шина R2: <strong>${r2}</strong> (${TABLES.REV_R2[r2]}), Зона R3: <strong>${r3}</strong>, Сектор R4: <strong>${r4}</strong>
    ${
      shared
        ? ` | <span style="color:var(--shared)">Сквозной узел: Бассейны=${shared.count_in_basins}, Зодиак=${shared.count_in_zodiac}, эталон="${shared.canonical_word}"</span>`
        : " | Локальный узел коллектора"
    }
  `;
}

function bindEvents() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab, .tab-panel").forEach((el) => el.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  document.getElementById("btn-reset-full").addEventListener("click", resetFull);
  document.getElementById("btn-shift-soft").addEventListener("click", shiftSoft);
  document.getElementById("btn-line-reset").addEventListener("click", lineReset);

  document.getElementById("btn-decode").addEventListener("click", () => {
    const raw = document.getElementById("eva-input").value;
    const out = document.getElementById("decode-output");
    const isPara = raw.includes("<%>");
    const hasEnd = raw.includes("<$>");

    const cleaned = raw
      .replace(/\{[^}]*\}/g, "")
      .replace(/<[^>]*>/g, "")
      .replace(/\[([^:\]]+):[^\]]+\]/g, "$1")
      .replace(/[.,]+/g, " ");

    const words = cleaned.match(/[a-zA-Z]+/g) || [];
    words.forEach((w, idx) => {
      try {
        const res = decodeWord(w, isPara && idx === 0);
        const chip = document.createElement("div");
        if (res.isControl) {
          chip.className = "token-chip ctrl";
          chip.textContent = "[m]";
        } else {
          const isShared = SHARED_MAP.has(res.nodeId);
          chip.className = `token-chip ${isShared ? "shared-hit" : ""}`;
          chip.innerHTML = `<strong>${res.payload}</strong> → ${res.label}<small>${res.code} • ${res.stopper}</small>`;
        }
        out.appendChild(chip);
      } catch (err) {
        const chip = document.createElement("div");
        chip.className = "token-chip ctrl";
        chip.textContent = `${w} (?)`;
        out.appendChild(chip);
      }
    });

    if (hasEnd) {
      shiftSoft();
      const chip = document.createElement("div");
      chip.className = "token-chip ctrl";
      chip.textContent = "[$]";
      out.appendChild(chip);
    }
  });

  document.getElementById("btn-clear-log").addEventListener("click", () => {
    document.getElementById("decode-output").innerHTML = "";
  });

  document.getElementById("btn-synth").addEventListener("click", synthesizeWord);

  document.getElementById("nodes-grid").addEventListener("click", (e) => {
    const cell = e.target.closest(".node-cell");
    if (!cell) return;
    const id = parseInt(cell.dataset.id, 10);
    document.getElementById("synth-node").value = id;
    synthesizeWord();
  });
}

initApp();

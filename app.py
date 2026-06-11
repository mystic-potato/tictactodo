from flask import Flask, request, jsonify, render_template_string, Response
import json, os, time

app = Flask(__name__)
DATA_FILE = "tasks.json"

def load_tasks():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return [None] * 9

def save_tasks(tasks):
    with open(DATA_FILE, "w") as f:
        json.dump(tasks, f)

MANIFEST = """{
  "name": "Tic-Tac-ToDo",
  "short_name": "TicTacToDo",
  "description": "A tic-tac-toe style productivity app",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#0d0d10",
  "theme_color": "#0d0d10",
  "orientation": "portrait",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable" }
  ]
}"""

SW = """
const CACHE = 'tictactodo-v1';
const ASSETS = ['/', '/manifest.json'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)));
  self.skipWaiting();
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
  ));
  self.clients.claim();
});
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(
    fetch(e.request).catch(() => caches.match(e.request))
  );
});
"""

# Minimal 192x192 purple icon as base64 PNG (generated inline)
import base64, struct, zlib

def make_png(size, color):
    def chunk(name, data):
        c = zlib.crc32(name + data) & 0xffffffff
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', c)
    r, g, b = color
    raw = b''
    for _ in range(size):
        row = b'\x00' + bytes([r, g, b, 255] * size)
        raw += row
    compressed = zlib.compress(raw, 9)
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', compressed)
    png += chunk(b'IEND', b'')
    return png

ICON_192 = make_png(192, (167, 139, 250))
ICON_512 = make_png(512, (167, 139, 250))

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<meta name="theme-color" content="#0d0d10"/>
<meta name="apple-mobile-web-app-capable" content="yes"/>
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/>
<meta name="apple-mobile-web-app-title" content="TicTacToDo"/>
<link rel="manifest" href="/manifest.json"/>
<title>Tic-Tac-ToDo</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #0d0d10;
    --surface: #16161a;
    --card: #1e1e24;
    --border: #2e2e38;
    --border-bright: #44445a;
    --accent: #a78bfa;
    --accent-dim: #2d2046;
    --accent-glow: rgba(167,139,250,0.15);
    --done-bg: #141a14;
    --done-border: #2a402a;
    --done-accent: #4ade80;
    --text: #e8e8f0;
    --muted: #60607a;
    --grid-line: #2a2a36;
    --radius: 12px;
    --cell-size: 180px;
  }
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Space Grotesk', sans-serif;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 48px 20px 80px;
    overflow-x: hidden;
  }
  header { text-align: center; margin-bottom: 40px; }
  .logo {
    font-family: 'Space Mono', monospace;
    font-size: 11px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 10px;
  }
  h1 { font-size: clamp(2rem, 5vw, 2.8rem); font-weight: 700; letter-spacing: -0.03em; line-height: 1; }
  h1 .x { color: var(--accent); }
  h1 .o { color: var(--done-accent); }
  .subtitle { margin-top: 10px; font-size: 14px; color: var(--muted); font-family: 'Space Mono', monospace; }
  .stats-row { display: flex; gap: 24px; justify-content: center; margin-bottom: 32px; }
  .stat { text-align: center; }
  .stat-num { font-family: 'Space Mono', monospace; font-size: 22px; font-weight: 700; color: var(--text); }
  .stat-num.done { color: var(--done-accent); }
  .stat-num.total { color: var(--accent); }
  .stat-label { font-size: 11px; color: var(--muted); letter-spacing: 0.08em; text-transform: uppercase; margin-top: 2px; }
  .stat-div { width: 1px; background: var(--border); align-self: stretch; margin: 4px 0; }
  .grid-wrapper { position: relative; margin-bottom: 36px; }
  .grid {
    display: grid;
    grid-template-columns: repeat(3, var(--cell-size));
    grid-template-rows: repeat(3, var(--cell-size));
    gap: 0;
    position: relative;
  }
  .grid::before, .grid::after {
    content: ''; position: absolute; background: var(--grid-line); z-index: 2; pointer-events: none;
  }
  .grid::before { top: 0; bottom: 0; left: calc(var(--cell-size)); width: 2px; box-shadow: calc(var(--cell-size)) 0 0 var(--grid-line); }
  .grid::after  { left: 0; right: 0; top: calc(var(--cell-size)); height: 2px; box-shadow: 0 calc(var(--cell-size)) 0 var(--grid-line); }
  .cell { position: relative; width: var(--cell-size); height: var(--cell-size); cursor: pointer; overflow: hidden; }
  .cell-inner {
    position: absolute; inset: 10px; border-radius: var(--radius);
    background: var(--card); border: 1.5px solid var(--border);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 14px 12px;
    transition: border-color 0.15s, background 0.2s, transform 0.12s;
    z-index: 1;
  }
  .cell:hover .cell-inner { border-color: var(--border-bright); transform: scale(1.04); }
  .cell.empty .cell-inner { background: var(--surface); border: 1.5px dashed var(--border); }
  .cell.empty:hover .cell-inner { border-color: var(--accent); border-style: dashed; background: var(--accent-glow); }
  .empty-hint { display: flex; flex-direction: column; align-items: center; gap: 6px; color: var(--muted); }
  .empty-plus { font-size: 22px; line-height: 1; color: var(--border-bright); transition: color 0.15s; }
  .cell.empty:hover .empty-plus { color: var(--accent); }
  .empty-label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; }
  .cell.active .cell-inner { background: var(--card); border-color: var(--border); }
  .cell.active:hover .cell-inner { border-color: var(--accent); background: var(--accent-glow); }
  .cell.done .cell-inner { background: var(--done-bg); border-color: var(--done-border); }
  .cell.done:hover .cell-inner { border-color: var(--done-accent); }

  /* WIN glow on cells */
  .cell.win-cell .cell-inner {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px var(--accent-dim);
    animation: winPulse 1.2s ease-in-out infinite alternate;
  }
  @keyframes winPulse {
    from { box-shadow: 0 0 0 2px var(--accent-dim); }
    to   { box-shadow: 0 0 16px 4px rgba(167,139,250,0.35); }
  }

  .cell-index { position: absolute; top: 16px; left: 16px; font-family: 'Space Mono', monospace; font-size: 10px; color: var(--muted); z-index: 3; }
  .task-text { font-size: 13px; line-height: 1.45; text-align: center; color: var(--text); word-break: break-word; max-height: 80px; overflow: hidden; }
  .cell.done .task-text { color: var(--muted); text-decoration: line-through; text-decoration-color: var(--done-border); }
  .done-mark { display: none; width: 28px; height: 28px; border-radius: 50%; background: var(--done-accent); align-items: center; justify-content: center; margin-bottom: 8px; flex-shrink: 0; }
  .cell.done .done-mark { display: flex; }
  .done-mark svg { width: 14px; height: 14px; stroke: #0d0d10; stroke-width: 2.5; fill: none; }

  /* CONFETTI CANVAS */
  #confetti-canvas {
    position: fixed; inset: 0; pointer-events: none; z-index: 999;
    width: 100%; height: 100%;
  }

  /* MODAL */
  .modal-overlay { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.7); z-index: 100; align-items: center; justify-content: center; }
  .modal-overlay.show { display: flex; }
  .modal { background: var(--card); border: 1.5px solid var(--border-bright); border-radius: 16px; padding: 28px; width: min(400px, 90vw); display: flex; flex-direction: column; gap: 16px; }
  .modal h2 { font-size: 16px; font-weight: 600; color: var(--text); }
  .modal p { font-size: 13px; color: var(--muted); margin-top: -8px; }
  .modal textarea { background: var(--surface); border: 1.5px solid var(--border); border-radius: 10px; color: var(--text); font-family: 'Space Grotesk', sans-serif; font-size: 14px; padding: 12px 14px; resize: none; height: 90px; outline: none; transition: border-color 0.15s; }
  .modal textarea::placeholder { color: var(--muted); }
  .modal textarea:focus { border-color: var(--accent); }
  .modal-actions { display: flex; gap: 10px; justify-content: flex-end; }
  .btn { border: none; border-radius: 8px; font-family: 'Space Grotesk', sans-serif; font-size: 13px; font-weight: 600; padding: 9px 18px; cursor: pointer; transition: opacity 0.15s, transform 0.1s; }
  .btn:active { transform: scale(0.97); }
  .btn-cancel { background: var(--surface); color: var(--muted); border: 1.5px solid var(--border); }
  .btn-cancel:hover { border-color: var(--border-bright); }
  .btn-primary { background: var(--accent); color: #0d0d10; }
  .btn-primary:hover { opacity: 0.85; }
  .btn-danger { background: #3a1a1a; color: #f87171; border: 1.5px solid #5a2a2a; margin-right: auto; }
  .btn-danger:hover { background: #4a2020; }
  .task-status-badge { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; padding: 4px 12px; border-radius: 99px; font-weight: 500; }
  .badge-active { background: var(--accent-dim); color: var(--accent); }
  .badge-done { background: var(--done-bg); color: var(--done-accent); border: 1px solid var(--done-border); }
  .celebrate { text-align: center; padding: 8px 0; }
  .celebrate-emoji { font-size: 32px; }
  .celebrate-text { font-size: 14px; color: var(--done-accent); font-weight: 600; margin-top: 8px; }

  /* PWA install banner */
  #install-banner {
    display: none;
    position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%);
    background: var(--card); border: 1.5px solid var(--accent);
    border-radius: 12px; padding: 14px 20px;
    display: none; align-items: center; gap: 14px;
    z-index: 200; box-shadow: 0 8px 32px rgba(0,0,0,0.4);
    width: min(360px, 90vw);
  }
  #install-banner.show { display: flex; }
  .install-text { flex: 1; font-size: 13px; color: var(--text); }
  .install-text strong { display: block; margin-bottom: 2px; }
  .install-text span { color: var(--muted); font-size: 12px; }
  .btn-install { background: var(--accent); color: #0d0d10; font-size: 13px; font-weight: 600; border: none; border-radius: 8px; padding: 8px 16px; cursor: pointer; white-space: nowrap; }
  .btn-dismiss { background: none; border: none; color: var(--muted); font-size: 18px; cursor: pointer; padding: 0 4px; line-height: 1; }
</style>
</head>
<body>

<canvas id="confetti-canvas"></canvas>

<header>
  <p class="logo">&#9744; Tic-Tac-ToDo</p>
  <h1><span class="x">Tic</span>&#8209;<span class="o">Tac</span>&#8209;ToDo</h1>
  <p class="subtitle">9 tasks. check them all off.</p>
</header>

<div class="stats-row">
  <div class="stat">
    <div class="stat-num total" id="stat-total">0</div>
    <div class="stat-label">added</div>
  </div>
  <div class="stat-div"></div>
  <div class="stat">
    <div class="stat-num done" id="stat-done">0</div>
    <div class="stat-label">done</div>
  </div>
  <div class="stat-div"></div>
  <div class="stat">
    <div class="stat-num" id="stat-left" style="color:var(--muted)">0</div>
    <div class="stat-label">left</div>
  </div>
</div>

<div class="grid-wrapper">
  <div class="grid" id="grid"></div>
</div>

<!-- ADD TASK MODAL -->
<div class="modal-overlay" id="add-modal">
  <div class="modal">
    <h2>Add a task</h2>
    <p id="add-modal-slot">Slot 1</p>
    <textarea id="task-input" placeholder="What needs doing?" maxlength="120"></textarea>
    <div class="modal-actions">
      <button class="btn btn-cancel" onclick="closeModal()">Cancel</button>
      <button class="btn btn-primary" onclick="saveTask()">Add task</button>
    </div>
  </div>
</div>

<!-- TASK DETAIL MODAL -->
<div class="modal-overlay" id="task-modal">
  <div class="modal">
    <div id="task-modal-badge"></div>
    <h2 id="task-modal-title" style="font-size:15px;line-height:1.5;"></h2>
    <div id="task-modal-celebrate" class="celebrate" style="display:none">
      <div class="celebrate-emoji">&#x2705;</div>
      <div class="celebrate-text">Task complete!</div>
    </div>
    <div class="modal-actions">
      <button class="btn btn-danger" onclick="deleteTask()">Delete</button>
      <button class="btn btn-cancel" onclick="closeTaskModal()">Close</button>
      <button class="btn btn-primary" id="toggle-btn" onclick="toggleTask()">Mark done</button>
    </div>
  </div>
</div>

<!-- PWA INSTALL BANNER -->
<div id="install-banner">
  <div class="install-text">
    <strong>Add to Home Screen</strong>
    <span>Install for quick access</span>
  </div>
  <button class="btn-install" onclick="installPWA()">Install</button>
  <button class="btn-dismiss" onclick="dismissInstall()" aria-label="Dismiss">&#xd7;</button>
</div>

<script>
let tasks = [];
let activeSlot = null;
const LABELS = ['A1','B1','C1','A2','B2','C2','A3','B3','C3'];

const WIN_LINES = [
  [0,1,2],[3,4,5],[6,7,8],   // rows
  [0,3,6],[1,4,7],[2,5,8],   // cols
  [0,4,8],[2,4,6]            // diagonals
];

// ── CONFETTI ENGINE ──────────────────────────────────────────────
const canvas = document.getElementById('confetti-canvas');
const ctx = canvas.getContext('2d');
let particles = [];
let confettiRAF = null;
const COLORS = ['#a78bfa','#4ade80','#f472b6','#facc15','#60a5fa','#fb923c'];

function spawnConfetti() {
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
  particles = [];
  for (let i = 0; i < 180; i++) {
    particles.push({
      x: Math.random() * canvas.width,
      y: -10 - Math.random() * 200,
      w: 6 + Math.random() * 8,
      h: 3 + Math.random() * 5,
      color: COLORS[Math.floor(Math.random() * COLORS.length)],
      rot: Math.random() * Math.PI * 2,
      spin: (Math.random() - 0.5) * 0.18,
      vx: (Math.random() - 0.5) * 3,
      vy: 2.5 + Math.random() * 3.5,
      alpha: 1
    });
  }
  if (confettiRAF) cancelAnimationFrame(confettiRAF);
  animateConfetti();
  setTimeout(stopConfetti, 4000);
}

function animateConfetti() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  let alive = false;
  for (const p of particles) {
    p.x += p.vx;
    p.y += p.vy;
    p.rot += p.spin;
    p.vy += 0.07;
    if (p.y < canvas.height + 20) alive = true;
    if (p.y > canvas.height - 120) p.alpha = Math.max(0, p.alpha - 0.025);
    ctx.save();
    ctx.translate(p.x, p.y);
    ctx.rotate(p.rot);
    ctx.globalAlpha = p.alpha;
    ctx.fillStyle = p.color;
    ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
    ctx.restore();
  }
  if (alive) confettiRAF = requestAnimationFrame(animateConfetti);
  else ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function stopConfetti() {
  if (confettiRAF) cancelAnimationFrame(confettiRAF);
  const fade = setInterval(() => {
    particles.forEach(p => p.alpha = Math.max(0, p.alpha - 0.04));
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    let any = false;
    for (const p of particles) {
      if (p.alpha > 0) {
        any = true;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.w/2, -p.h/2, p.w, p.h);
        ctx.restore();
      }
    }
    if (!any) clearInterval(fade);
  }, 30);
}

// ── WIN DETECTION ────────────────────────────────────────────────
let lastWinLines = [];

function checkWins() {
  const wins = WIN_LINES.filter(line =>
    line.every(i => tasks[i] && tasks[i].done)
  );

  // Highlight winning cells
  document.querySelectorAll('.cell').forEach(el => el.classList.remove('win-cell'));
  const winSlots = new Set(wins.flat());
  winSlots.forEach(i => {
    const el = document.getElementById('cell-' + i);
    if (el) el.classList.add('win-cell');
  });

  // Fire confetti only when a NEW win line appears
  const newWin = wins.some(line =>
    !lastWinLines.some(prev => prev.join() === line.join())
  );
  if (newWin && wins.length > 0) spawnConfetti();
  lastWinLines = wins;
}

// ── RENDER ───────────────────────────────────────────────────────
async function fetchTasks() {
  const res = await fetch('/tasks');
  tasks = await res.json();
  render();
}

function render() {
  const grid = document.getElementById('grid');
  const filled = tasks.filter(t => t !== null);
  const done = tasks.filter(t => t && t.done);
  document.getElementById('stat-total').textContent = filled.length;
  document.getElementById('stat-done').textContent = done.length;
  document.getElementById('stat-left').textContent = filled.length - done.length;

  grid.innerHTML = tasks.map((task, i) => {
    if (!task) {
      return `<div class="cell empty" id="cell-${i}" onclick="openAdd(${i})">
        <span class="cell-index">${LABELS[i]}</span>
        <div class="cell-inner">
          <div class="empty-hint">
            <div class="empty-plus">+</div>
            <div class="empty-label">Add task</div>
          </div>
        </div>
      </div>`;
    }
    const cls = task.done ? 'done' : 'active';
    return `<div class="cell ${cls}" id="cell-${i}" onclick="openTask(${i})">
      <span class="cell-index">${LABELS[i]}</span>
      <div class="cell-inner">
        <div class="done-mark">
          <svg viewBox="0 0 14 14"><polyline points="2,7 5.5,10.5 12,3"/></svg>
        </div>
        <div class="task-text">${escHtml(task.text)}</div>
      </div>
    </div>`;
  }).join('');

  checkWins();
}

function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ── MODAL ACTIONS ─────────────────────────────────────────────────
function openAdd(slot) {
  if (tasks[slot] !== null) return;
  activeSlot = slot;
  document.getElementById('add-modal-slot').textContent = 'Slot ' + LABELS[slot];
  document.getElementById('task-input').value = '';
  document.getElementById('add-modal').classList.add('show');
  setTimeout(() => document.getElementById('task-input').focus(), 50);
}

function closeModal() {
  document.getElementById('add-modal').classList.remove('show');
  activeSlot = null;
}

async function saveTask() {
  const text = document.getElementById('task-input').value.trim();
  if (!text) return;
  const slot = activeSlot;
  tasks[slot] = { id: slot, text, done: false };
  closeModal();
  render();
  fetch('/tasks', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ text, slot })
  });
}

function openTask(slot) {
  const task = tasks[slot];
  if (!task) return;
  activeSlot = slot;
  document.getElementById('task-modal-badge').innerHTML =
    task.done
      ? '<span class="task-status-badge badge-done">&#10003; Done</span>'
      : '<span class="task-status-badge badge-active">&#9679; Active</span>';
  document.getElementById('task-modal-title').textContent = task.text;
  document.getElementById('task-modal-celebrate').style.display = task.done ? 'block' : 'none';
  document.getElementById('toggle-btn').textContent = task.done ? 'Mark active' : 'Mark done';
  document.getElementById('task-modal').classList.add('show');
}

function closeTaskModal() {
  document.getElementById('task-modal').classList.remove('show');
  activeSlot = null;
}

async function toggleTask() {
  const slot = activeSlot;
  tasks[slot].done = !tasks[slot].done;
  closeTaskModal();
  render();
  fetch(`/tasks/${slot}/toggle`, { method: 'PATCH' });
}

async function deleteTask() {
  const slot = activeSlot;
  tasks[slot] = null;
  closeTaskModal();
  render();
  fetch(`/tasks/${slot}`, { method: 'DELETE' });
}

document.getElementById('task-input').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); saveTask(); }
  if (e.key === 'Escape') closeModal();
});
document.getElementById('add-modal').addEventListener('click', e => { if (e.target === e.currentTarget) closeModal(); });
document.getElementById('task-modal').addEventListener('click', e => { if (e.target === e.currentTarget) closeTaskModal(); });

// ── PWA ──────────────────────────────────────────────────────────
let deferredPrompt = null;

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}

window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  deferredPrompt = e;
  document.getElementById('install-banner').classList.add('show');
});

window.addEventListener('appinstalled', () => {
  document.getElementById('install-banner').classList.remove('show');
  deferredPrompt = null;
});

function installPWA() {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  deferredPrompt.userChoice.then(() => {
    deferredPrompt = null;
    document.getElementById('install-banner').classList.remove('show');
  });
}

function dismissInstall() {
  document.getElementById('install-banner').classList.remove('show');
}

fetchTasks();
</script>
</body>
</html>"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/manifest.json")
def manifest():
    return Response(MANIFEST, mimetype="application/manifest+json")

@app.route("/sw.js")
def service_worker():
    return Response(SW, mimetype="application/javascript")

@app.route("/icon-192.png")
def icon192():
    return Response(ICON_192, mimetype="image/png")

@app.route("/icon-512.png")
def icon512():
    return Response(ICON_512, mimetype="image/png")

@app.route("/tasks", methods=["GET"])
def get_tasks():
    return jsonify(load_tasks())

@app.route("/tasks", methods=["POST"])
def add_task():
    tasks = load_tasks()
    data = request.get_json()
    text = data.get("text", "").strip()
    slot = data.get("slot")
    if not text or slot is None or slot < 0 or slot > 8:
        return jsonify({"error": "Invalid"}), 400
    if tasks[slot] is not None:
        return jsonify({"error": "Slot occupied"}), 409
    tasks[slot] = {"id": slot, "text": text, "done": False, "created": time.strftime("%-d %b")}
    save_tasks(tasks)
    return jsonify(tasks[slot]), 201

@app.route("/tasks/<int:slot>/toggle", methods=["PATCH"])
def toggle_task(slot):
    tasks = load_tasks()
    if tasks[slot] is None:
        return jsonify({"error": "Empty"}), 404
    tasks[slot]["done"] = not tasks[slot]["done"]
    save_tasks(tasks)
    return jsonify(tasks[slot])

@app.route("/tasks/<int:slot>", methods=["DELETE"])
def delete_task(slot):
    tasks = load_tasks()
    tasks[slot] = None
    save_tasks(tasks)
    return jsonify({"ok": True})

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)

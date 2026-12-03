/* ---------- Copy-to-clipboard buttons ---------- */
const toast = document.getElementById("toast");
let toastTimer;

function showToast(message) {
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 1800);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback for older browsers or non-secure contexts
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "absolute";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  }
}

document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const target = document.getElementById(btn.dataset.copyTarget);
    if (!target) return;
    const ok = await copyText(target.textContent.trim());
    showToast(ok ? "Copied!" : "Couldn't copy — select it manually");
  });
});

const year = document.getElementById("year");
if (year) year.textContent = new Date().getFullYear();

/* ---------- Live server badge ---------- */
(function liveStatus() {
  const badge = document.getElementById("status");
  const label = document.getElementById("status-text");
  if (!badge || !label) return;
  const EVERY_MS = 30000;
  let timer;

  function show(state, text) {
    badge.dataset.state = state;
    // Only touch the text when it changes, so screen readers aren't spammed
    if (label.textContent !== text) label.textContent = text;
  }

  function onlineText({ players, max }) {
    if (players === null) return "Online";
    if (max === null) return `Online: ${players} ${players === 1 ? "player" : "players"}`;
    return `Online: ${players}/${max} players`;
  }

  async function refresh() {
    clearTimeout(timer);
    try {
      const res = await fetch("/api/status", { signal: AbortSignal.timeout(15000) });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const status = await res.json();
      if (status.state === "online") show("online", onlineText(status));
      else if (status.state === "offline") show("offline", "Offline");
      else show("unknown", "Status unknown");
    } catch {
      show("unknown", "Status unknown");
    }
    if (!document.hidden) timer = setTimeout(refresh, EVERY_MS);
  }

  // Stop checking while the tab is hidden, catch up when it's back
  document.addEventListener("visibilitychange", () => {
    clearTimeout(timer);
    if (!document.hidden) refresh();
  });
  refresh();
})();

/* ---------- Pixel snowfall ----------
   Every <canvas data-snow> gets its own snowfall:
     data-snow="fixed" -> covers the viewport
     data-snow="fill"  -> fills its parent element
     data-density      -> multiplier for how many flakes */
(function pixelSnow() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const PX = 2; // canvas is drawn at half resolution, then scaled up = chunky pixels
  const systems = [];

  function makeFlake(sys, anywhere) {
    const depth = Math.random(); // 0 = far, 1 = near
    return {
      x: Math.random() * sys.w,
      y: anywhere ? Math.random() * sys.h : -4,
      size: depth > 0.75 ? 2 : 1, // in canvas pixels (x2 on screen)
      speed: 8 + depth * 22,      // canvas px per second
      drift: (Math.random() - 0.5) * 6,
      sway: Math.random() * Math.PI * 2,
      swaySpeed: 0.5 + Math.random() * 0.9,
      alpha: 0.35 + depth * 0.6,
      cross: depth > 0.93,        // a few close flakes are little "+" crystals
    };
  }

  function resize(sys) {
    let cssW, cssH;
    if (sys.mode === "fixed") {
      cssW = window.innerWidth;
      cssH = window.innerHeight;
    } else {
      const r = sys.canvas.parentElement.getBoundingClientRect();
      cssW = r.width;
      cssH = r.height;
    }
    sys.w = Math.max(1, Math.ceil(cssW / PX));
    sys.h = Math.max(1, Math.ceil(cssH / PX));
    sys.canvas.width = sys.w;
    sys.canvas.height = sys.h;
    sys.ctx.imageSmoothingEnabled = false;
    const target = Math.min(160, Math.round(((cssW * cssH) / 9000) * sys.density));
    while (sys.flakes.length < target) sys.flakes.push(makeFlake(sys, true));
    sys.flakes.length = target;
  }

  document.querySelectorAll("canvas[data-snow]").forEach((canvas) => {
    const ctx = canvas.getContext && canvas.getContext("2d");
    if (!ctx) return;
    const sys = {
      canvas,
      ctx,
      mode: canvas.dataset.snow,
      density: parseFloat(canvas.dataset.density) || 1,
      flakes: [],
      visible: true,
      w: 0,
      h: 0,
    };
    resize(sys);
    if (sys.mode === "fill" && "ResizeObserver" in window) {
      new ResizeObserver(() => resize(sys)).observe(canvas.parentElement);
    }
    // Skip drawing snow that is scrolled off-screen
    if (sys.mode === "fill" && "IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => { sys.visible = entry.isIntersecting; })
        .observe(canvas);
    }
    systems.push(sys);
  });
  if (!systems.length) return;

  window.addEventListener("resize", () => {
    systems.filter((s) => s.mode === "fixed").forEach(resize);
  });

  function draw(sys, dt) {
    const { ctx, w, h } = sys;
    ctx.clearRect(0, 0, w, h);
    for (const f of sys.flakes) {
      f.sway += f.swaySpeed * dt;
      f.y += f.speed * dt;
      f.x += (f.drift + Math.sin(f.sway) * 5) * dt;
      if (f.y > h + 4) Object.assign(f, makeFlake(sys, false));
      if (f.x > w + 4) f.x = -4;
      else if (f.x < -4) f.x = w + 4;

      const x = Math.round(f.x);
      const y = Math.round(f.y);
      ctx.fillStyle = `rgba(240, 250, 255, ${f.alpha})`;
      if (f.cross) {
        ctx.fillRect(x - 1, y, 3, 1);
        ctx.fillRect(x, y - 1, 1, 3);
      } else {
        ctx.fillRect(x, y, f.size, f.size);
      }
    }
  }

  let running = !document.hidden;
  let last = performance.now();

  function frame(now) {
    if (!running) return;
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    for (const sys of systems) if (sys.visible) draw(sys, dt);
    requestAnimationFrame(frame);
  }

  // Pause when the tab is hidden to save battery
  document.addEventListener("visibilitychange", () => {
    const wasRunning = running;
    running = !document.hidden;
    if (running && !wasRunning) {
      last = performance.now();
      requestAnimationFrame(frame);
    }
  });

  requestAnimationFrame(frame);
})();

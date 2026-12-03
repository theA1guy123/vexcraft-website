"""Generate the pixel-art scene for the Vexcraft site (mountains, trees, sky,
aurora, icicles, snow piles, snowflake icon + favicon) and write it into
public/. Safe to re-run: it replaces whatever sits between the
<!--@NAME--> ... <!--@END--> (HTML) and /*@NAME*/ ... /*@END*/ (CSS) markers.

Usage (from the project folder):  python3 tools/gen_scene.py
Change SEED to get a different random mountain range / tree layout."""
import math
import random
import re
import urllib.parse
from pathlib import Path

SEED = 7
site = Path(__file__).resolve().parent.parent / "public"
rnd = random.Random(SEED)

# ---------- pixel snowflake (9x9) ----------
FLAKE = [
    "....X....",
    ".X..X..X.",
    "..X.X.X..",
    "...XXX...",
    "XXXX.XXXX",
    "...XXX...",
    "..X.X.X..",
    ".X..X..X.",
    "....X....",
]


def grid_path(grid, unit=1, ox=0, oy=0):
    parts = []
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == "X":
                parts.append(f"M{ox + x * unit} {oy + y * unit}h{unit}v{unit}h-{unit}z")
    return "".join(parts)


flake_path = grid_path(FLAKE)

# Favicon: 9x9 flake on an 11x11 frosted tile, scaled to 32px
favicon = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 11 11" shape-rendering="crispEdges">
  <path d="M1 0h9v1h1v9h-1v1H1v-1H0V1h1z" fill="#14245a"/>
  <path d="{grid_path(FLAKE, 1, 1, 1)}" fill="#bff0ff"/>
  <path d="M5 1h1v1H5zM1 5h1v1H1zM9 5h1v1H9zM5 9h1v1H5z" fill="#ffffff"/>
  <path d="M5 5h1v1H5z" fill="#62f0c8"/>
</svg>
"""

# ---------- mountains ----------
W, H, COL = 1600, 260, 8


def q(v, step=8):
    return int(round(v / step) * step)


def ridge(base, amp, f, phase):
    ys = []
    for i in range(W // COL + 1):
        x = i * COL
        # abs() of a sine gives pointed peaks instead of rounded plateaus
        n = (0.55 * (1 - 2 * abs(math.sin(x * f / 2 + phase)))
             + 0.30 * math.sin(x * f * 2.3 + phase * 1.7)
             + 0.15 * math.sin(x * f * 4.7 + phase * 0.6))
        h = base + amp * (n + 1) / 2
        ys.append(H - q(h))
    return ys


def ridge_path(ys):
    d = [f"M0 {H}"]
    for i, y in enumerate(ys[:-1]):
        x = i * COL
        d.append(f"L{x} {y}L{x + COL} {y}")
    d.append(f"L{W} {H}Z")
    return "".join(d)


def caps_path(ys, snowline, maxcap):
    d = []
    for i, y in enumerate(ys[:-1]):
        if y < snowline:
            depth = min(snowline - y, maxcap)
            depth = max(16, q(depth * (0.7 + rnd.random() * 0.6)))
            d.append(f"M{i * COL} {y}h{COL}v{depth}h-{COL}z")
    return "".join(d)


far = ridge(70, 170, 0.0061, 1.3)
mid = ridge(50, 120, 0.0083, 4.1)
near = ridge(34, 40, 0.0105, 2.2)

# Only the upper part of each range gets snow, so peaks read as separate caps
far_caps = caps_path(far, H - 70 - int(170 * 0.52), 56)
mid_caps = caps_path(mid, H - 50 - int(120 * 0.55), 40)

# Pine trees on the near ridge (4px pixel unit).
# Each tier = (top width, bottom width) in units.
TIERS = [(1, 3), (2, 4), (3, 5), (4, 6)]
U = 4


def tree(cx, ground_y, n_tiers):
    tiers = TIERS[:n_tiers]
    rows = [w for pair in tiers for w in pair]
    height = len(rows) * U + 2 * U
    top = ground_y - height + U
    body, snow = [], []
    for r, w in enumerate(rows):
        x = cx - (w * U) // 2
        y = top + r * U
        body.append(f"M{x} {y}h{w * U}v{U}h-{w * U}z")
        if r == 0:
            snow.append(f"M{x} {y}h{w * U}v{U}h-{w * U}z")
        elif r % 2 == 0 and w > 1:
            # Snow resting on the left of each tier top, leaving green showing
            sw = max(1, w - 1)
            snow.append(f"M{x} {y}h{sw * U}v{U}h-{sw * U}z")
    trunk_y = top + len(rows) * U
    body.append(f"M{cx - U // 2} {trunk_y}h{U}v{2 * U}h-{U}z")
    return "".join(body), "".join(snow)


tree_body, tree_snow = [], []
x = 24
while x < W - 24:
    col = min(len(near) - 1, x // COL)
    b, s = tree(q(x, 4), near[col] + 4, rnd.choice([2, 3, 3, 4]))
    tree_body.append(b)
    tree_snow.append(s)
    x += rnd.choice([20, 28, 36, 60, 90, 140])

mountains = f"""<svg class="mountains" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMax slice" shape-rendering="crispEdges" aria-hidden="true">
        <path d="{ridge_path(far)}" fill="var(--far)"/>
        <path d="{far_caps}" fill="var(--far-snow)"/>
        <path d="{ridge_path(mid)}" fill="var(--mid)"/>
        <path d="{mid_caps}" fill="var(--mid-snow)"/>
        <path d="{ridge_path(near)}" fill="var(--ground)"/>
        <path d="{''.join(tree_body)}" fill="var(--pine)"/>
        <path d="{''.join(tree_snow)}" fill="var(--pine-snow)"/>
      </svg>"""

# ---------- sky: stars + aurora ----------
SW, SH = 1600, 700
stars = []
for i in range(90):
    sx, sy = rnd.randrange(0, SW, 2), rnd.randrange(0, 460, 2)
    s = rnd.choice([2, 2, 2, 3, 4])
    cls = ' class="tw"' if i % 4 == 0 else ""
    delay = f' style="animation-delay:{rnd.random() * 4:.2f}s"' if cls else ""
    stars.append(f'<rect x="{sx}" y="{sy}" width="{s}" height="{s}"{cls}{delay}/>')


def aurora_band(y0, thick, f, phase, step=16):
    top, bot = [], []
    for i in range(SW // step + 1):
        x = i * step
        y = y0 + 46 * math.sin(x * f + phase) + 18 * math.sin(x * f * 3.1 + phase)
        t = thick * (0.55 + 0.45 * math.sin(x * f * 1.7 + phase * 2))
        top.append((x, q(y)))
        bot.append((x, q(y + t)))
    d = [f"M{top[0][0]} {top[0][1]}"]
    for (x, y) in top[1:]:
        d.append(f"H{x}V{y}")
    for (x, y) in reversed(bot):
        d.append(f"V{y}H{x}")
    d.append("Z")
    return "".join(d)


sky = f"""<svg class="sky" viewBox="0 0 {SW} {SH}" preserveAspectRatio="xMidYMin slice" shape-rendering="crispEdges" aria-hidden="true">
        <defs>
          <linearGradient id="aur" x1="0" x2="1" y1="0" y2="0">
            <stop offset="0" stop-color="#62f0c8" stop-opacity="0"/>
            <stop offset="0.2" stop-color="#62f0c8"/>
            <stop offset="0.55" stop-color="#8fe3ff"/>
            <stop offset="0.85" stop-color="#b48dff"/>
            <stop offset="1" stop-color="#b48dff" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <g class="stars" fill="#eaf6ff">{''.join(stars)}</g>
        <g class="aurora" fill="url(#aur)">
          <path d="{aurora_band(110, 70, 0.0042, 0.4)}" opacity="0.32"/>
          <path d="{aurora_band(170, 40, 0.0058, 2.6)}" opacity="0.22"/>
        </g>
      </svg>"""


# ---------- CSS tiles (data URIs) ----------
def data_uri(svg):
    # '#' must stay percent-encoded or the browser cuts the image off there
    return 'url("data:image/svg+xml,' + urllib.parse.quote(svg, safe=" =:/',.-") + '")'


# Icicles hanging from the nav bar: 96x24 tile, 4px units
ic = ['<rect x="0" y="0" width="96" height="4" fill="#d9f4ff"/>']
x = 0
while x < 96:
    length = rnd.choice([2, 3, 3, 4, 5])
    for r in range(length):
        w = 8 if r < length // 2 + 1 else 4
        ic.append(f'<rect x="{x + (0 if w == 8 else 2)}" y="{4 + r * 4}" width="{w}" height="4" fill="#bfe9ff"/>')
    ic.append(f'<rect x="{x}" y="4" width="2" height="{length * 4 - 4 or 4}" fill="#ffffff" opacity="0.7"/>')
    x += rnd.choice([12, 16, 20, 24])
icicles = ('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="24" shape-rendering="crispEdges">'
           + "".join(ic) + "</svg>")


def drift(width, height, color, shade):
    """Bumpy pixel snow pile, flat bottom."""
    parts = []
    col = 0
    h = 2
    while col < width:
        h = max(1, min(height // 4 - 1, h + rnd.choice([-1, -1, 0, 1, 1])))
        w = rnd.choice([4, 8, 8, 12])
        y = height - (h + 1) * 4
        parts.append(f'<rect x="{col}" y="{y}" width="{w}" height="{height - y}" fill="{color}"/>')
        col += w
    parts.append(f'<rect x="0" y="{height - 4}" width="{width}" height="4" fill="{shade}"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{1}" shape-rendering="crispEdges">'
            .format(width, height) + "".join(parts) + "</svg>")


snowcap = drift(96, 16, "#f4fbff", "#cfe6f6")
ground_drift = drift(128, 24, "#e3f1fb", "#e3f1fb")

# ---------- inject ----------
FLAKE_RE = re.compile(r'(<symbol id="flake" viewBox="0 0 9 9"><path d=")[^"]*')


def fill(text, name, value, css=False):
    o, c = ("/*@%s*/" % name, "/*@END*/") if css else ("<!--@%s-->" % name, "<!--@END-->")
    pat = re.compile(re.escape(o) + r".*?" + re.escape(c), re.S)
    if not pat.search(text):
        raise SystemExit(f"marker {o} not found")
    return pat.sub(lambda _: f"{o} {value} {c}" if css else f"{o}{value}{c}", text, count=1)


def fill_flake(text):
    if not FLAKE_RE.search(text):
        raise SystemExit("flake <symbol> not found")
    return FLAKE_RE.sub(lambda m: m.group(1) + flake_path, text)


p = site / "index.html"
t = fill(fill(p.read_text(), "SKY", sky), "MOUNTAINS", mountains)
p.write_text(fill_flake(t))

p = site / "404.html"
p.write_text(fill_flake(p.read_text()))

p = site / "styles.css"
t = p.read_text()
t = fill(t, "SNOWCAP", data_uri(snowcap), css=True)
t = fill(t, "ICICLES", data_uri(icicles), css=True)
t = fill(t, "DRIFT", data_uri(ground_drift), css=True)
p.write_text(t)

(site / "favicon.svg").write_text(favicon)
print("scene written to", site)

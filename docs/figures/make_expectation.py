"""Draw docs/figures/expectation.svg: the expected picture of Core A as a tree of proof walks.

Hand-made illustration (not data). Top: x = position in the proof, y = value v (chance that the proof can still be
completed); circles mark forks (area grows with entropy), tan circles the tokens where v jumps. Middle: the entropy
of the next-token distribution at every token of every walk (Entropy Trail's warm-gray ramp), with the jump
positions marked. Bottom: the next-token distribution at the three labelled forks, each bar coloured by where that
token leads. Dots and row cursors run in sync (SMIL animation). Style follows Entropy Trail and batmanvane.github.io.
Run: python3 docs/figures/make_expectation.py
"""
import math
import random
from pathlib import Path

W, H = 920, 800
X0, X1, Y0, Y1 = 110, 760, 70, 370  # value panel: x0..x1, y(v=1)..y(v=0)
PAPER, INK, INK2, GRID, WALK, ACCENT, TAN = "#f2f1ec", "#1a1a1a", "#6b6b6b", "#dcdad3", "#8a8780", "#1f4d3a", "#d4a574"
RAMP = ["#f7f6f2", "#e3e0d8", "#c4c1b8", "#9d9a92", "#77746d", "#4a4844"]  # Entropy Trail: certain -> open
H_MAX = 3.0
STEP = 4.0  # width of a jump in token units


def X(t):  # t in 0..100
    return X0 + (X1 - X0) * t / 100


def Y(v):
    return Y1 - (Y1 - Y0) * v


def entropy(ps):
    return -sum(p * math.log2(p) for p in ps if p > 0)


def ramp(h):
    x = max(0.0, min(1.0, h / H_MAX)) * (len(RAMP) - 1)
    i = min(int(x), len(RAMP) - 2)
    f = x - i
    c0, c1 = (tuple(int(c[k:k + 2], 16) for k in (1, 3, 5)) for c in (RAMP[i], RAMP[i + 1]))
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))


def v_at(points, t):
    """Value of a walk at token t (smoothstep over STEP after each knot where v changes)."""
    for (ta, va), (tb, vb) in zip(points, points[1:]):
        if ta <= t <= tb:
            if abs(vb - va) < 1e-9:
                return va
            u = min(1.0, (t - ta) / STEP)
            return va + (vb - va) * (3 * u * u - 2 * u * u * u)
    return points[-1][1]


def d_of(points):
    t0, v0 = points[0]
    d = f"M{X(t0):.1f},{Y(v0):.1f}"
    for (ta, va), (tb, vb) in zip(points, points[1:]):
        if abs(vb - va) < 1e-9:
            d += f" L{X(tb):.1f},{Y(vb):.1f}"
        else:  # jump right after ta, over STEP units, then flat to tb
            xm = X(ta + STEP / 2)
            d += f" C{xm:.1f},{Y(va):.1f} {xm:.1f},{Y(vb):.1f} {X(ta + STEP):.1f},{Y(vb):.1f}"
            d += f" L{X(tb):.1f},{Y(vb):.1f}"
    return d


# next-token distributions at the labelled forks: (probability, where the token leads: up / same / down)
DIST = {
    1: [(0.30, "same"), (0.25, "same"), (0.20, "same"), (0.15, "same"), (0.10, "same")],
    2: [(0.98, "up"), (0.02, "down")],
    3: [(0.35, "up"), (0.30, "down"), (0.20, "up"), (0.15, "same")],
}
H1, H2, H3 = (entropy([p for p, _ in DIST[k]]) for k in (1, 2, 3))

p0 = 0.31
o = 0.022  # visual offset so that equal-value strands stay distinguishable
# walks: (t, v) knots (a change in v is a jump right after the first knot), success, forks passed (t, H)
walks = [
    ([(0, p0), (10, p0 + o), (30, p0 + o), (58, 0.85), (92, 0.85), (100, 1.0)], True, [(10, H1), (30, H2), (58, 1.6)]),
    ([(0, p0), (10, p0 + o), (30, p0 + o), (58, 0.85 - o), (88, 0.85 - o), (100, 0.0)], False, [(10, H1), (30, H2), (58, 1.6)]),
    ([(0, p0), (10, p0 + o), (30, p0 + o), (70, 0.06), (100, 0.0)], False, [(10, H1), (30, H2)]),
    ([(0, p0), (10, p0), (50, p0), (86, 0.72), (100, 1.0)], True, [(10, H1), (50, H3)]),
    ([(0, p0), (10, p0), (50, p0), (92, 0.12), (100, 1.0)], True, [(10, H1), (50, H3)]),
    ([(0, p0), (10, p0 - o), (40, p0 - o), (66, p0 - o), (100, 0.0)], False, [(10, H1), (40, 2.1)]),
    ([(0, p0), (10, p0 - o), (40, p0 - 2 * o), (78, p0 - 2 * o), (100, 0.0)], False, [(10, H1), (40, 2.1)]),
]
forks = [(10, p0, H1, "noise"), (30, p0 + o, H2, "decide"), (40, p0 - o, 2.1, "noise"), (50, p0, H3, "decide"),
         (58, 0.85, 1.6, "noise")]


def jumps(points):
    return [ta for (ta, va), (tb, vb) in zip(points, points[1:]) if abs(vb - va) > 0.1]


def h_row(points, fork_hs):
    """Entropy per token: low background (seeded by the shared prefix, so shared prefixes match), forks on top."""
    fh = dict(fork_hs)
    js = set(jumps(points))
    row = []
    for t in range(100):
        key = tuple(k for k in points if k[0] <= t)
        rng = random.Random(f"{key}-{t}")
        h = min(rng.expovariate(1 / 0.22), 1.4)
        if rng.random() < 0.06:
            h = rng.uniform(0.8, 1.5)  # wording, names: open but harmless
        if t in js and t not in fh:
            h = min(h, 0.12)  # the low-entropy decisions (A4)
        row.append(fh.get(t, h))
    return row


def r_of(h):
    return 4 + 6.9 * h ** 0.5


svg = []
a = svg.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="IBM Plex Mono, Menlo, monospace" role="img" aria-labelledby="t d">')
a('<title id="t">What we expect: many forks, few decisions</title>')
a('<desc id="d">Illustration, not data. Seven sampled proof walks start at a 31 percent chance of success. '
  'At most high-entropy forks the walks split but keep the same chance; at a few tokens the chance jumps up to a '
  'valid proof or drops to a dead end, one at low and one at high entropy. Below, the entropy of every token of '
  'every walk, and the next-token distribution at the three labelled forks.</desc>')
a(f'''<style>
  .bg{{fill:{PAPER}}} .ink{{fill:{INK}}} .ink2{{fill:{INK2}}} .grid{{stroke:{GRID};stroke-width:0.8}}
  .axis{{stroke:{INK2};stroke-width:0.8}} .walk{{fill:none;stroke:{WALK};stroke-width:1.6;stroke-linecap:round}}
  .ok{{fill:{ACCENT}}} .dead{{fill:{INK}}} .same{{fill:{WALK}}}
  .fork{{fill:#ffffff;stroke:{INK};stroke-width:1.2}} .decide{{fill:{TAN};stroke:{INK};stroke-width:1.2}}
  .dot{{fill:{ACCENT}}} .lead{{stroke:{INK2};stroke-width:0.8;fill:none;stroke-dasharray:3 3}}
  text{{font-size:12px}} .b{{font-weight:600}} .s{{font-size:11px}}
</style>''')
a(f'<rect class="bg" width="{W}" height="{H}"/>')
a(f'<text class="ink b" x="{X0}" y="30" style="font-size:16px">What we expect: many forks, few decisions</text>')
a(f'<text class="ink2" x="{X0}" y="50">Illustration, not data. Each line is one proof the model could write; dots are samples running along them.</text>')

# ---- value panel
for v in (0, 0.25, 0.5, 0.75, 1.0):
    a(f'<line class="grid" x1="{X0}" x2="{X1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
    a(f'<text class="ink2" x="{X0 - 10}" y="{Y(v) + 4:.1f}" text-anchor="end">{int(v * 100)} %</text>')
a(f'<line class="axis" x1="{X0}" x2="{X0}" y1="{Y0}" y2="{Y1}"/>')
a(f'<line class="axis" x1="{X0}" x2="{X1}" y1="{Y1}" y2="{Y1}"/>')
a(f'<text class="ink2" transform="translate(28,{(Y0 + Y1) / 2}) rotate(-90)" text-anchor="middle">'
  'chance the proof can still succeed (v)</text>')
a(f'<text class="ink2" x="{X1}" y="{Y1 + 22}" text-anchor="end">position in the proof (tokens) →</text>')
a(f'<text class="ink2" x="{X0}" y="{Y1 + 22}">start: 31 %</text>')
for p, _, _ in walks:
    a(f'<path class="walk" d="{d_of(p)}"/>')
a(f'<text class="ok b" x="{X1 + 14}" y="{Y(1) + 5:.1f}">✓ Lean accepts</text>')
a(f'<text class="dead b" x="{X1 + 14}" y="{Y(0) + 5:.1f}">✗ dead end</text>')
for p, ok, _ in walks:
    t, v = p[-1]
    a(f'<circle class="{"ok" if ok else "dead"}" cx="{X(t):.1f}" cy="{Y(v):.1f}" r="5"/>')
for t, v, h, kind in forks:
    a(f'<circle class="{"decide" if kind == "decide" else "fork"}" cx="{X(t):.1f}" cy="{Y(v):.1f}" r="{r_of(h):.1f}"/>')


def callout(t, v, tx, ty, lines, side=False):
    end_y = ty - 14 if ty > Y(v) else ty + 16 * (len(lines) - 1) + 6
    if side:  # leader to the left edge of the text block
        end_x, end_y = tx - 6, ty - 4
    else:
        end_x = tx + 40
    a(f'<path class="lead" d="M{X(t):.1f},{Y(v):.1f} L{end_x:.1f},{end_y:.1f}"/>')
    for k, line in enumerate(lines):
        a(f'<text class="{"ink b" if k == 0 else "ink2"}" x="{tx:.1f}" y="{ty + 16 * k:.1f}">{line}</text>')


callout(10, p0 - 0.04, X(2), Y(0.19), ["① no decision", "many options,", "all equally good"])
callout(30, p0 + o + 0.04, X(2), Y(0.95), ["② decided at low entropy", "one token almost certain, yet it mattered"])
callout(50, p0 + 0.04, X(56), Y(0.62), ["③ decided at high entropy", "here entropy points", "to the decision"])
callout(88, 0.85 - o, X1 + 22, Y(0.66), ["④ not certain", "85 % can", "still fail,", "12 % can", "still succeed"], side=True)

# ---- entropy strips
SY = Y1 + 62
RH, RG = 13, 4
a(f'<text class="ink b" x="{X0}" y="{SY - 12}">Entropy of the next token along each walk</text>')
a(f'<text class="ink2" x="{X1}" y="{SY - 12}" text-anchor="end">▲ = token where the chance jumps</text>')
cw = (X1 - X0) / 100
rows_y = []
for i, (p, ok, fh) in enumerate(walks):
    y = SY + i * (RH + RG)
    rows_y.append(y)
    for t, h in enumerate(h_row(p, fh)):
        a(f'<rect x="{X(t):.2f}" y="{y}" width="{cw + 0.3:.2f}" height="{RH}" fill="{ramp(h)}"/>')
    for t in jumps(p):
        a(f'<path d="M{X(t) + cw / 2:.1f},{y + RH + 0.5} l-3.5,4 h7 z" fill="{TAN}" stroke="{INK}" stroke-width="0.6"/>')
    a(f'<text class="{"ok" if ok else "dead"} b" x="{X1 + 14}" y="{y + 10}">{"✓" if ok else "✗"}</text>')
SB = SY + len(walks) * (RH + RG)
# entropy scale
lx = X1 + 40
a(f'<text class="ink2 s" x="{lx}" y="{SY + 8}">H, bits</text>')
for k in range(31):
    a(f'<rect x="{lx + k * 3}" y="{SY + 16}" width="3.2" height="10" fill="{ramp(k / 10)}"/>')
a(f'<text class="ink2 s" x="{lx}" y="{SY + 40}">0</text><text class="ink2 s" x="{lx + 93}" y="{SY + 40}" text-anchor="end">3</text>')
for t, lab in ((10, "①"), (30, "②"), (50, "③")):
    a(f'<text class="ink2 s" x="{X(t) + cw / 2:.1f}" y="{SB + 12}" text-anchor="middle">{lab}</text>')

# ---- distributions at the labelled forks
DY = SB + 46
a(f'<text class="ink b" x="{X0}" y="{DY}">Next-token distribution at the labelled forks</text>')
BH = 58  # bar area height for p = 1
bw, gap = 14, 4
for k, (t, h) in enumerate(((10, H1), (30, H2), (50, H3))):
    bx = X0 + k * 215
    base = DY + 18 + BH
    a(f'<line class="axis" x1="{bx}" x2="{bx + 5 * (bw + gap)}" y1="{base}" y2="{base}"/>')
    for j, (pp, lead) in enumerate(DIST[k + 1]):
        cls = {"up": "ok", "down": "dead", "same": "same"}[lead]
        a(f'<rect class="{cls}" x="{bx + j * (bw + gap)}" y="{base - BH * pp:.1f}" width="{bw}" height="{BH * pp:.1f}"/>')
    a(f'<text class="ink b" x="{bx + 5 * (bw + gap) + 10}" y="{DY + 34}">{"①②③"[k]}</text>')
    a(f'<text class="ink2" x="{bx + 5 * (bw + gap) + 10}" y="{DY + 52}">H = {h:.1f} bits</text>')
lgx = X0 + 3 * 215 - 20
for j, (cls, lab) in enumerate((("ok", "token leads up"), ("same", "keeps the chance"), ("dead", "leads to a dead end"))):
    a(f'<rect class="{cls}" x="{lgx}" y="{DY + 22 + j * 18}" width="10" height="10"/>')
    a(f'<text class="ink2" x="{lgx + 16}" y="{DY + 31 + j * 18}">{lab}</text>')

# ---- legend and question
ly = DY + BH + 58
a(f'<circle class="fork" cx="{X0 + 8}" cy="{ly}" r="{r_of(0.2):.1f}"/>')
a(f'<circle class="fork" cx="{X0 + 34}" cy="{ly}" r="{r_of(2.5):.1f}"/>')
a(f'<text class="ink2" x="{X0 + 58}" y="{ly + 4}">fork; circle size = entropy (0.2 vs 2.5 bits)</text>')
a(f'<circle class="decide" cx="{X0 + 430}" cy="{ly}" r="{r_of(1.0):.1f}"/>')
a(f'<text class="ink2" x="{X0 + 448}" y="{ly + 4}">token where the chance jumps</text>')
a(f'<text class="ink b" x="{X0}" y="{ly + 40}">The question of Core A: are the big circles where the lines split vertically (③),</text>')
a(f'<text class="ink b" x="{X0}" y="{ly + 58}">or mostly where they run on side by side (①)? In the strips: do the dark cells sit on the ▲?</text>')

# ---- animation: dot on the walk and cursor on its strip move with the token position, in sync
DUR = 7.0
for i, (p, ok, _) in enumerate(walks):
    begin = f"{i * 1.0:.1f}s"
    pts = [(X(t / 4), Y(v_at(p, t / 4))) for t in range(401)]
    poly = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    cum = [0.0]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(xb - xa, yb - ya))
    idx = range(0, 401, 8)
    kp = ";".join(f"{cum[j] / cum[-1]:.4f}" for j in idx)
    kt = ";".join(f"{j / 400:.4f}" for j in idx)
    fade = f'<animate attributeName="opacity" dur="{DUR}s" begin="{begin}" repeatCount="indefinite" values="0;1;1;0" keyTimes="0;0.03;0.95;1"/>'
    a(f'<circle class="dot" r="5" opacity="0"><animateMotion dur="{DUR}s" begin="{begin}" repeatCount="indefinite" '
      f'calcMode="linear" keyPoints="{kp}" keyTimes="{kt}" path="{poly}"/>{fade}</circle>')
    y = rows_y[i]
    a(f'<rect x="{X0 - 1}" y="{y - 2}" width="3" height="{RH + 4}" fill="{ACCENT}" opacity="0">'
      f'<animate attributeName="x" dur="{DUR}s" begin="{begin}" repeatCount="indefinite" values="{X0 - 1};{X1 - 1}"/>{fade}</rect>')
a('</svg>')
out = Path(__file__).with_name("expectation.svg")
out.write_text("\n".join(svg) + "\n")
# compact variant (value panel only) for the project card on batmanvane.github.io
card = "\n".join(svg).replace(f'viewBox="0 0 {W} {H}" width="{W}" height="{H}"',
                               f'viewBox="0 0 {W} {Y1 + 34}" width="{W}" height="{Y1 + 34}"', 1)
out.with_name("expectation-card.svg").write_text(card + "\n")
print(out, f"H1={H1:.2f} H2={H2:.2f} H3={H3:.2f}")

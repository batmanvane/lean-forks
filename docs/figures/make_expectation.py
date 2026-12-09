"""Draw docs/figures/expectation.svg: the expected picture of Core A as a tree of proof walks.

Hand-made illustration (not data). x = position in the proof, y = value v (chance that the proof can still be
completed). Circles mark forks, their area grows with the entropy there. Dots run along the walks (SMIL animation).
Run: python3 docs/figures/make_expectation.py
"""
from pathlib import Path

W, H = 920, 520
X0, X1, Y0, Y1 = 110, 760, 70, 370  # plot area: x0..x1, y(v=1)..y(v=0)


def X(t):  # t in 0..100
    return X0 + (X1 - X0) * t / 100


def Y(v):
    return Y1 - (Y1 - Y0) * v


def seg(path, t, v):
    """Continue path (list of (t, v)) to (t, v) with a smooth step if v changes."""
    path.append((t, v))
    return path


def d_of(points, step=4.0):
    t0, v0 = points[0]
    d = f"M{X(t0):.1f},{Y(v0):.1f}"
    for (ta, va), (tb, vb) in zip(points, points[1:]):
        if abs(vb - va) < 1e-9:
            d += f" L{X(tb):.1f},{Y(vb):.1f}"
        else:  # jump happens right after ta, over `step` units, then flat to tb
            xm = X(ta + step / 2)
            d += f" C{xm:.1f},{Y(va):.1f} {xm:.1f},{Y(vb):.1f} {X(ta + step):.1f},{Y(vb):.1f}"
            d += f" L{X(tb):.1f},{Y(vb):.1f}"
    return d


p0 = 0.31
o = 0.022  # visual offset so that equal-value strands stay distinguishable
# leaf walks: list of (t, v) knots; a change in v between knots is a jump right after the first knot
walks = [
    # strand a1: low-entropy decision at t=30 (cause up / cliff down)
    ([(0, p0), (10, p0 + o), (30, p0 + o), (58, 0.85), (100, 0.85)], True),
    ([(0, p0), (10, p0 + o), (30, p0 + o), (58, 0.85 - o), (84, 0.85 - o), (100, 1.0)], True),
    ([(0, p0), (10, p0 + o), (30, p0 + o), (70, 0.06), (100, 0.0)], False),
    # strand a2: high-entropy decision at t=50
    ([(0, p0), (10, p0), (50, p0), (86, 0.72), (100, 1.0)], True),
    ([(0, p0), (10, p0), (50, p0), (90, 0.12), (100, 0.0)], False),
    # strand a3: high-entropy noise fork at t=40, later low-entropy cliffs
    ([(0, p0), (10, p0 - o), (40, p0 - o), (66, p0 - o), (100, 0.0)], False),
    ([(0, p0), (10, p0 - o), (40, p0 - 2 * o), (78, p0 - 2 * o), (100, 0.0)], False),
]
# final value of a walk that ends at 0.85 is drawn up to 1 at the end for the success marker
walks[0] = ([(0, p0), (10, p0 + o), (30, p0 + o), (58, 0.85), (92, 0.85), (100, 1.0)], True)

# forks: (t, v, entropy bits, kind)
forks = [
    (10, p0, 2.6, "noise"),
    (30, p0 + o, 0.15, "decide"),
    (40, p0 - o, 2.1, "noise"),
    (50, p0, 2.3, "decide"),
    (58, 0.85, 1.6, "noise"),
]


def r_of(h):
    return 4 + 5.5 * h ** 0.5 * 1.25


svg = []
a = svg.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
  'font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
  'role="img" aria-labelledby="t d">')
a('<title id="t">What we expect: most forks do not decide, a few tokens do</title>')
a('<desc id="d">Illustration, not data. Seven sampled proof walks start at a 31 percent chance of success. '
  'At high-entropy forks the walks split but keep the same chance. At a few tokens the chance jumps up to a valid '
  'proof or drops to a dead end; one such jump sits at a low-entropy position, one at a high-entropy position. '
  'Core A measures where the jumps are and whether entropy marks them.</desc>')
a('''<style>
  .bg{fill:#ffffff} .ink{fill:#1f2328} .ink2{fill:#59636e} .grid{stroke:#d1d9e0;stroke-width:1}
  .axis{stroke:#59636e;stroke-width:1.2} .walk{fill:none;stroke:#8c959f;stroke-width:2;stroke-linecap:round}
  .ok{fill:#1a7f37} .dead{fill:#cf222e} .okst{stroke:#1a7f37} .deadst{stroke:#cf222e}
  .fork{fill:#ffffff;stroke:#0969da;stroke-width:2} .decide{fill:#fff8c5;stroke:#9a6700;stroke-width:2.5}
  .dot{fill:#0969da} .lead{stroke:#59636e;stroke-width:1;fill:none;stroke-dasharray:3 3}
  @media (prefers-color-scheme: dark){
    .bg{fill:#0d1117} .ink{fill:#e6edf3} .ink2{fill:#9198a1} .grid{stroke:#30363d} .axis{stroke:#9198a1}
    .walk{stroke:#6e7681} .ok{fill:#3fb950} .dead{fill:#f85149} .okst{stroke:#3fb950} .deadst{stroke:#f85149}
    .fork{fill:#0d1117;stroke:#4493f8} .decide{fill:#3b2e00;stroke:#d29922} .dot{fill:#4493f8} .lead{stroke:#9198a1}
  }
  text{font-size:13px}
</style>''')
a(f'<rect class="bg" width="{W}" height="{H}" rx="8"/>')
a(f'<text class="ink" x="{X0}" y="30" style="font-size:17px;font-weight:600">What we expect: many forks, few decisions</text>')
a(f'<text class="ink2" x="{X0}" y="50">Illustration, not data. Each line is one proof the model could write; dots are samples running along them.</text>')

# grid and axes
for v in (0, 0.25, 0.5, 0.75, 1.0):
    a(f'<line class="grid" x1="{X0}" x2="{X1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
    a(f'<text class="ink2" x="{X0 - 10}" y="{Y(v) + 4:.1f}" text-anchor="end">{int(v * 100)} %</text>')
a(f'<line class="axis" x1="{X0}" x2="{X0}" y1="{Y0}" y2="{Y1}"/>')
a(f'<line class="axis" x1="{X0}" x2="{X1}" y1="{Y1}" y2="{Y1}"/>')
a(f'<text class="ink2" transform="translate(28,{(Y0 + Y1) / 2}) rotate(-90)" text-anchor="middle">'
  'chance the proof can still succeed (v)</text>')
a(f'<text class="ink2" x="{X1}" y="{Y1 + 22}" text-anchor="end">position in the proof (tokens) →</text>')
a(f'<text class="ink2" x="{X0}" y="{Y1 + 22}">start: 31 %</text>')

# walks
ds = [d_of(p) for p, _ in walks]
for d in ds:
    a(f'<path class="walk" d="{d}"/>')

# end markers
a(f'<text class="ok" x="{X1 + 14}" y="{Y(1) + 5:.1f}" style="font-weight:600">✓ Lean accepts</text>')
a(f'<text class="dead" x="{X1 + 14}" y="{Y(0) + 5:.1f}" style="font-weight:600">✗ dead end</text>')
for p, ok in walks:
    t, v = p[-1]
    a(f'<circle class="{"ok" if ok else "dead"}" cx="{X(t):.1f}" cy="{Y(v):.1f}" r="5"/>')

# forks
for t, v, h, kind in forks:
    a(f'<circle class="{"decide" if kind == "decide" else "fork"}" cx="{X(t):.1f}" cy="{Y(v):.1f}" r="{r_of(h):.1f}"/>')

# animated dots: one per walk, staggered
dur = 7.0
for i, (d, (p, ok)) in enumerate(zip(ds, walks)):
    begin = i * 1.0
    a(f'<circle class="dot" r="5" opacity="0"><animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="{d}"/>'
      f'<animate attributeName="opacity" dur="{dur}s" begin="{begin}s" repeatCount="indefinite" '
      'values="0;1;1;0" keyTimes="0;0.03;0.95;1"/></circle>')


# callouts
def callout(t, v, tx, ty, lines, anchor="start"):
    end_y = ty - 14 if ty > Y(v) else ty + 16 * (len(lines) - 1) + 6
    a(f'<path class="lead" d="M{X(t):.1f},{Y(v):.1f} L{tx + 40:.1f},{end_y:.1f}"/>')
    for k, line in enumerate(lines):
        cls = "ink" if k == 0 else "ink2"
        w = "font-weight:600" if k == 0 else ""
        a(f'<text class="{cls}" x="{tx:.1f}" y="{ty + 16 * k:.1f}" text-anchor="{anchor}" style="{w}">{line}</text>')


callout(10, p0 - 0.04, X(2), Y(0.16), ["① high entropy, no decision",
                                       "other token, same chance",
                                       "(wording, names; most forks)"])
callout(30, p0 + o + 0.04, X(2), Y(0.95), ["② decided at low entropy",
                                           "the model was sure, and it mattered"])
callout(50, p0 + 0.04, X(53), Y(0.62), ["③ decided at high entropy",
                                        "what entropy would have to find"])

# legend + question
ly = Y1 + 58
a(f'<circle class="fork" cx="{X0 + 8}" cy="{ly}" r="{r_of(0.2):.1f}"/>')
a(f'<circle class="fork" cx="{X0 + 34}" cy="{ly}" r="{r_of(2.5):.1f}"/>')
a(f'<text class="ink2" x="{X0 + 58}" y="{ly + 4}">fork; circle size = entropy (0.2 vs 2.5 bits)</text>')
a(f'<circle class="decide" cx="{X0 + 380}" cy="{ly}" r="{r_of(1.0):.1f}"/>')
a(f'<text class="ink2" x="{X0 + 398}" y="{ly + 4}">a token where the chance jumps (cause or cliff)</text>')
a(f'<text class="ink" x="{X0}" y="{ly + 44}" style="font-weight:600">The question of Core A: are the big circles where the lines split vertically (③),</text>')
a(f'<text class="ink" x="{X0}" y="{ly + 62}" style="font-weight:600">or mostly where they run on side by side (①)?</text>')
a('</svg>')
out = Path(__file__).with_name("expectation.svg")
out.write_text("\n".join(svg) + "\n")
print(out)

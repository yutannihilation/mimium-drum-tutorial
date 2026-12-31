# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib"]
# ///
"""Regenerates every figure in docs/img/ from the code in examples/.

    uv run tools/figures.py            # all figures
    uv run tools/figures.py kick fm    # only figures whose name contains one of these words

Each plot of a sound is drawn from audio that mimium-cli renders offline (the
oscillator-bank chart and pattern charts are read straight from the code, and
the signal-flow diagrams are drawn by hand). The script writes
short probe programs next to the examples (mimium finds modules beside the file
that uses them), renders them to CSV in a temporary folder, and removes the
probes again.

Where it can, a probe takes its code from the examples by name (see `grab`,
`grab_let` and `bank_of`), so the plot follows the example when it changes.
These things are written by hand here and need updating by hand if the code
they describe changes: the signal-flow diagrams; the titles, labels and marked
values; the probe lines that call a library filter or a voice with literal
settings; and the sequencer probe, which repeats the kit's tempo and its
`retrig`, `chance` and `latch` calls; and the tempos of examples 15, 18 and 19
in the figures of chapters 9 and 10.
"""
import os
import re
import subprocess
import sys
import tempfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EX = os.path.join(ROOT, "examples")
OUT = os.path.join(ROOT, "docs", "img")
SR = 48000

# ------------------------------------------------------------------ style ----
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e4e4e4", "#ffffff"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
SEQ = LinearSegmentedColormap.from_list("seq", ["#ffffff", "#cfe2f8", "#257de0", "#0b2a55"])

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9.5,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": GRID, "axes.linewidth": 1, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 9.5, "axes.titlelocation": "left", "axes.titlepad": 5,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 1, "axes.axisbelow": True,
    "xtick.major.size": 0, "ytick.major.size": 0,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "savefig.dpi": 160, "legend.frameon": False,
})


def panels(rows, cols=1, height=1.5, width=8.0, **kw):
    fig, axes = plt.subplots(rows, cols, figsize=(width, height * rows + 0.5), squeeze=False, **kw)
    return fig, axes


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name + ".png"))
    plt.close(fig)
    print("wrote docs/img/" + name + ".png")


def wave(ax, x, t0=0.0, t1=None, color=C1, lw=1.0, ms=True, ylim=(-1.1, 1.1)):
    """Draws a stretch of signal against time."""
    t1 = len(x) / SR if t1 is None else t1
    seg = x[int(t0 * SR):int(t1 * SR)]
    t = (np.arange(len(seg)) / SR + t0) * (1000 if ms else 1)
    ax.plot(t, seg, color=color, lw=lw)
    ax.set_xlim(t[0], t[-1])
    if ylim:
        ax.set_ylim(*ylim)


def stems(ax, x, t0, t1, color=C1, ms=False):
    """Draws a pulse signal as one vertical line per non-zero sample."""
    seg = x[int(t0 * SR):int(t1 * SR)]
    idx = np.nonzero(seg)[0]
    t = (idx / SR + t0) * (1000 if ms else 1)
    ax.vlines(t, 0, seg[idx], color=color, lw=2)
    ax.plot(t, seg[idx], "o", color=color, ms=4)
    span = (t1 - t0) * (1000 if ms else 1)
    ax.set_xlim(t0 * (1000 if ms else 1) - span * 0.012, t1 * (1000 if ms else 1))


def pitch_track(x, t1=None):
    """Pitch from the spacing of upward zero crossings: (time in s, Hz)."""
    x = x[:int(t1 * SR)] if t1 else x
    i = np.where((x[:-1] < 0) & (x[1:] >= 0))[0]
    cross = (i + (-x[i]) / (x[i + 1] - x[i])) / SR
    return (cross[:-1] + cross[1:]) / 2, 1 / np.diff(cross)


def spectrum(x, smooth=None, window=True):
    """Magnitude spectrum in dB relative to its peak. smooth = bands per octave.
    window=False suits a whole hit that starts at the first sample and has died away by the last."""
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)) if window else x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    if smooth:
        edges = 20 * 2 ** (np.arange(0, np.log2(SR / 2 / 20) * smooth + 1) / smooth)
        fc, p = [], []
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (f >= lo) & (f < hi)
            if m.any():
                fc.append(np.sqrt(lo * hi))
                p.append(X[m].mean())
        f, X = np.array(fc), np.array(p)
    return f, 10 * np.log10(X / X.max() + 1e-12)


def logf(ax, lo=50, hi=20000):
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ticks = [t for t in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000) if lo <= t <= hi]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t // 1000}k" if t >= 1000 else str(t) for t in ticks])
    ax.minorticks_off()


def spectrogram(ax, x, t1, fmax, fmin=0, win=1024, hop=96, floor=-60):
    seg = x[:int(t1 * SR)]
    n = 1 + (len(seg) - win) // hop
    frames = np.stack([seg[i * hop:i * hop + win] * np.hanning(win) for i in range(n)])
    S = 20 * np.log10(np.abs(np.fft.rfft(frames, axis=1)).T + 1e-9)
    S -= S.max()
    f = np.fft.rfftfreq(win, 1 / SR)
    keep = (f >= fmin) & (f <= fmax)
    im = ax.imshow(S[keep], origin="lower", aspect="auto", cmap=SEQ, vmin=floor, vmax=0,
                   extent=[win / 2 / SR * 1000, (win / 2 + n * hop) / SR * 1000, f[keep][0] / 1000, f[keep][-1] / 1000])
    ax.grid(False)
    return im


# ----------------------------------------------------- rendering with mimium ----
def grab(filename, *names):
    """Returns the source of the named functions from an example file."""
    src = open(os.path.join(EX, filename)).read()
    out = []
    for name in names:
        m = re.search(r"^(?:pub )?fn " + re.escape(name) + r"\(.*?^}\n", src, re.S | re.M)
        assert m, f"{name} not found in {filename}"
        out.append(re.sub(r"^pub ", "", m.group(0)))
    return "\n".join(out)


def grab_let(filename, *names):
    """Returns the source of the named top-level `let` bindings."""
    src = open(os.path.join(EX, filename)).read()
    out = []
    for name in names:
        m = re.search(r"^let " + re.escape(name) + r"\s*=.*?\]\n", src, re.S | re.M)
        assert m, f"{name} not found in {filename}"
        out.append(m.group(0))
    return "".join(out)


def bank_of(filename, fn_name):
    """Returns the `metal6(...)` call inside the named function, and its six frequencies."""
    m = re.search(r"metal6\(([^)]*)\)", grab(filename, fn_name))
    assert m, f"no metal6 call in {fn_name}"
    return m.group(0), tuple(float(v) for v in m.group(1).split(","))


def render(name, source, seconds):
    """Renders a mimium program and returns its output columns as an array."""
    probe = os.path.join(EX, f"_fig_{name}.mmm")
    with tempfile.TemporaryDirectory() as tmp:
        csv = os.path.join(tmp, "out.csv")
        try:
            with open(probe, "w") as fh:
                fh.write(source)
            run = subprocess.run(["mimium-cli", probe, "--output", csv, "--times", str(int(seconds * SR))],
                                 capture_output=True, text=True)
            if not os.path.exists(csv) or os.path.getsize(csv) == 0:
                sys.exit(f"mimium-cli failed on probe '{name}':\n{run.stdout}\n{run.stderr}")
            return np.loadtxt(csv, delimiter=",", skiprows=1, ndmin=2)
        finally:
            if os.path.exists(probe):
                os.remove(probe)


ONE = "let one = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]\n"
HIT = "    let step = step16(60, 0.5)\n    let tk = tick(step)\n    let x = hit(one, step, tk)\n"


# ----------------------------------------------------------- flow diagrams ----
def flow(name, nodes, edges, note=None, col=1.6, row=0.95):
    """Draws a signal-flow diagram. nodes: id -> (column, row, label, kind);
    kind is "box", "op" (a small circle), "src" (a source) or "out".
    Everything is laid out in inches so that labels can be checked against boxes."""
    BW, BH, OP = 0.68, 0.3, 0.16
    cs = [n[0] for n in nodes.values()]
    rs = [n[1] for n in nodes.values()]
    x0, x1 = min(cs) * col - BW - 0.15, max(cs) * col + BW + 0.15
    y0, y1 = min(rs) * row - BH - 0.15, max(rs) * row + BH + (0.45 if note else 0.15)
    fig = plt.figure(figsize=(x1 - x0, y1 - y0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    half = {}
    for key, (c, r, label, kind) in nodes.items():
        x, y = c * col, r * row
        if kind == "op":
            ax.add_patch(plt.Circle((x, y), OP, fc=SURFACE, ec=INK2, lw=1))
            ax.text(x, y, label, ha="center", va="center", fontsize=12, color=INK)
            half[key] = (OP, OP)
        else:
            assert max(len(line) for line in label.split("\n")) <= 18, f"label too wide for its box: {label!r}"
            face = {"src": "#eaf2fc", "out": "#f3f3f3"}.get(kind, SURFACE)
            ax.add_patch(FancyBboxPatch((x - BW, y - BH), 2 * BW, 2 * BH, boxstyle="round,pad=0,rounding_size=0.06",
                                        fc=face, ec=INK2, lw=1))
            ax.text(x, y, label, ha="center", va="center", fontsize=8.5, color=INK, linespacing=1.25)
            half[key] = (BW, BH)
    for a, b in edges:
        xa, ya, xb, yb = nodes[a][0] * col, nodes[a][1] * row, nodes[b][0] * col, nodes[b][1] * row
        (wa, ha), (wb, hb) = half[a], half[b]
        if abs(xa - xb) < 1e-9:
            sgn = np.sign(yb - ya)
            start, end = (xa, ya + sgn * ha), (xb, yb - sgn * hb)
        else:
            sgn = np.sign(xb - xa)
            start, end = (xa + sgn * wa, ya), (xb - sgn * wb, yb)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=9, lw=1, color=INK2,
                                     shrinkA=0, shrinkB=1))
    if note:
        ax.text(x0 + 0.15, y1 - 0.12, note, fontsize=8.5, color=INK2, va="bottom")
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name + ".png"))
    plt.close(fig)
    print("wrote docs/img/" + name + ".png")


# ================================================================= chapter 1 ====
def fig_clock():
    src = "use drumlib::*\n" + grab_let("03_pattern.mmm", "pattern") + """
fn dsp(){
    let step = step16(120, 0.5)
    let tk = tick(step)
    let swung = step16(120, 0.62)
    (step % 16, tk, hit(pattern, step, tk), hit(pattern, swung, tick(swung)))
}
"""
    d = render("clock", src, 2.0)
    fig, ax = panels(4, height=1.05, sharex=True)
    ax = ax[:, 0]
    t = np.arange(len(d)) / SR
    ax[0].plot(t, d[:, 0], color=C1, lw=1.5, drawstyle="steps-post")
    ax[0].set_title("step16(120, 0.5) % 16: which 16th note we are in")
    ax[0].set_yticks([0, 4, 8, 12])
    stems(ax[1], d[:, 1], 0, 2)
    ax[1].set_title("tick(step): one sample at 1 each time the step changes")
    ax[1].set_ylim(0, 1.15)
    stems(ax[2], d[:, 2], 0, 2)
    ax[2].set_title("hit(pattern, step, tk): a pulse as tall as the velocity in the pattern")
    ax[2].set_ylim(0, 1.15)
    stems(ax[3], d[:, 3], 0, 2, color=C2)
    ax[3].set_title("the same pattern with swing 0.62: every second 16th arrives late")
    ax[3].set_ylim(0, 1.15)
    ax[3].set_xlabel("time (s), one bar at 120 BPM")
    for a in ax[1:]:
        a.set_xticks(np.arange(0, 2.01, 0.25))
    save(fig, "01-clock")


def fig_envelopes():
    src = """use drumlib::*
fn dsp(){
    let step = step16(120, 0.5)
    let trig = tick(step) && (step % 4 == 0)
    let t = since(trig)
    (trig, t, decay(t, 0.03), decay(t, 0.15), decay(t, 0.6), ramp(t, 0.1), pulse(t, 0.05),
     sine(phase(60, trig)), sine(phase(60, trig)) * decay(t, 0.15))
}
"""
    d = render("env", src, 1.5)
    t = np.arange(len(d)) / SR
    fig, ax = panels(3, height=1.35, sharex=True)
    ax = ax[:, 0]
    stems(ax[0], d[:, 0] * 0.5, 0, 1.5, color=INK2)
    ax[0].plot(t, d[:, 1], color=C1, lw=2)
    ax[0].set_title("since(trig): seconds since the last trigger (grey marks are the triggers)")
    ax[0].set_ylim(0, 0.6)
    for col, lab, c in ((2, "time = 0.03", C1), (3, "time = 0.15", C2), (4, "time = 0.6", C3)):
        ax[1].plot(t, d[:, col], color=c, lw=2, label=lab)
    ax[1].set_title("decay(t, time): the same shape at three lengths")
    ax[1].legend(loc="upper right", ncols=3, fontsize=8.5)
    ax[1].set_ylim(0, 1.55)
    ax[1].set_yticks([0, 0.5, 1])
    ax[2].plot(t, d[:, 5], color=C1, lw=2, label="ramp(t, 0.1)")
    ax[2].plot(t, d[:, 6], color=C2, lw=2, label="pulse(t, 0.05)")
    ax[2].set_title("ramp and pulse")
    ax[2].legend(loc="upper right", ncols=2, fontsize=8.5)
    ax[2].set_ylim(0, 1.55)
    ax[2].set_yticks([0, 0.5, 1])
    ax[2].set_xlabel("time (s)")
    save(fig, "01-envelopes")

    fig, ax = panels(3, height=1.2, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 7], 0, 0.5)
    ax[0].set_title("sine(phase(60, trig)): the oscillator, restarted by the trigger")
    wave(ax[1], d[:, 3], 0, 0.5, color=C2, lw=2, ylim=(0, 1.1))
    ax[1].set_title("decay(t, 0.15): the envelope")
    wave(ax[2], d[:, 8], 0, 0.5)
    ax[2].plot(np.arange(0, 0.5, 1 / SR) * 1000, d[:int(0.5 * SR), 3], color=C2, lw=1)
    ax[2].plot(np.arange(0, 0.5, 1 / SR) * 1000, -d[:int(0.5 * SR), 3], color=C2, lw=1)
    ax[2].set_title("multiplied together: the thump")
    ax[2].set_xlabel("time since the trigger (ms)")
    save(fig, "01-thump")


def fig_flow_voice():
    flow("01-flow-voice", {
        "pat": (0, 0, "pattern\n[1, 0, 0.4, ...]", "src"),
        "hit": (1, 0, "hit\npulse x", "box"),
        "trig": (2, 0, "unpack x into\ntrig, vel and t", "box"),
        "src": (3, 0, "sources\nsine, noise,\nmetal, ping", "box"),
        "env": (4, 0, "envelopes\nmade from t", "box"),
        "out": (5, 0, "sound", "out"),
    }, [("pat", "hit"), ("hit", "trig"), ("trig", "src"), ("src", "env"), ("env", "out")])


# ================================================================= chapter 2 ====
def fig_kick():
    src = ("use drumlib::*\nuse basickit::*\n" + ONE + grab("04_kick.mmm", "kick_thump", "kick_sweep") + """
fn dsp(){
""" + HIT + """    let s = sine(phase(100, 0))
    let line = now / samplerate * 2 - 1
    (kick_thump(x), kick_sweep(x), kick(x, 50, 180, 0.2, 0.5), kick(x, 50, 180, 0.2, 0),
     s, overdrive(s, 1.5), overdrive(s, 5), line, overdrive(line, 1.5), overdrive(line, 5))
}
""")
    d = render("kick", src, 1.0)
    fig, ax = panels(4, height=1.25, sharex=True)
    ax = ax[:, 0]
    for i, title in enumerate(("Stage 1, kick_thump: a 50 Hz sine and a volume envelope",
                               "Stage 2, kick_sweep: the first cycles are squeezed together, because the pitch starts high",
                               "Stage 3, kick: a burst of noise at the front, and peaks flattened by overdrive")):
        wave(ax[i], d[:, i], 0, 0.15)
        ax[i].set_title(title)
    for col, lab, c in ((0, "stage 1", C1), (3, "stages 2 and 3", C2)):
        tt, ff = pitch_track(d[:, col], 0.16)
        ax[3].plot(tt * 1000, ff, color=c, lw=2, label=lab)
    ax[3].set_ylim(0, 250)
    ax[3].set_title("Pitch, measured from the spacing of the cycles (Hz)")
    ax[3].legend(loc="upper right", ncols=2, fontsize=8.5)
    ax[3].set_xlabel("time since the hit (ms)")
    save(fig, "02-kick-stages")

    fig, ax = panels(1, 2, height=2.6)
    a, b = ax[0]
    a.plot(d[:, 7], d[:, 7], color=INK2, lw=1.5, ls=(0, (6, 4)), label="no overdrive")
    a.plot(d[:, 7], d[:, 8], color=C1, lw=2, label="amount = 1.5")
    a.plot(d[:, 7], d[:, 9], color=C2, lw=2, label="amount = 5")
    a.set_xlabel("input")
    a.set_ylabel("output")
    a.set_title("overdrive(x, amount): in against out")
    a.legend(loc="upper left", fontsize=8.5)
    a.set_aspect("equal")
    n0, n1 = 0, int(0.02 * SR)
    tm = np.arange(n1) / SR * 1000
    b.plot(tm, d[n0:n1, 4], color=INK2, lw=1.5, ls=(0, (6, 4)), label="sine in")
    b.plot(tm, d[n0:n1, 5], color=C1, lw=2, label="amount = 1.5")
    b.plot(tm, d[n0:n1, 6], color=C2, lw=2, label="amount = 5")
    b.set_xlim(0, 20)
    b.set_ylim(-1.15, 1.5)
    b.set_xlabel("time (ms)")
    b.set_title("A 100 Hz sine through it: the peaks flatten")
    b.legend(loc="upper right", ncols=3, fontsize=8)
    save(fig, "02-overdrive")


def fig_flow_kick():
    flow("02-flow-kick", {
        "penv": (0, 0, "pitch envelope\nstarts high, falls", "box"),
        "osc": (1, 0, "sine\noscillator", "box"),
        "amp": (2, 0, "\u00d7", "op"),
        "aenv": (2, -1, "amp envelope\ndecay(t, time)", "box"),
        "noise": (0, 1, "white noise", "src"),
        "hp": (1, 1, "high-pass\n1.5 kHz", "box"),
        "camp": (2, 1, "\u00d7", "op"),
        "cenv": (2, 2, "click envelope\ndecay(t, 0.004)", "box"),
        "sum": (3, 0, "+", "op"),
        "od": (4, 0, "overdrive", "box"),
        "out": (5, 0, "kick", "out"),
    }, [("penv", "osc"), ("osc", "amp"), ("aenv", "amp"), ("amp", "sum"), ("noise", "hp"), ("hp", "camp"),
        ("cenv", "camp"), ("camp", "sum"), ("sum", "od"), ("od", "out")])


# ================================================================= chapter 3 ====
def fig_snare():
    clap_src = grab("basickit.mmm", "clap")
    env_src = clap_src.replace("fn clap(", "fn clap_env(")
    assert "    let body = bandpass(white!(), 1300, 1.6)\n" in env_src and "    body * (hands + room * 0.7) * vel\n" in env_src
    env_src = env_src.replace("    let body = bandpass(white!(), 1300, 1.6)\n", "").replace(
        "    body * (hands + room * 0.7) * vel\n", "    (hands + room * 0.7) * vel\n")
    src = ("use drumlib::*\nuse basickit::*\nuse filter::*\nuse noise::*\n" + ONE
           + grab("05_snare.mmm", "snare_head", "snare_wires") + grab("06_clap.mmm", "clap_single") + env_src + """
fn dsp(){
""" + HIT + """    let w = white!()
    (snare_head(x), snare_wires(x), snare(x, 185, 0.7, 0.11), w, highpass(w, 1800, 0.8),
     lowpass(highpass(w, 1800, 0.8), 8500, 0.7), bandpass(w, 1300, 1.6) / 1.6,
     clap_single(x), clap_env(x, 0.09), clap(x, 0.09))
}
""")
    d = render("snare", src, 3.0)
    fig, ax = panels(3, height=1.25, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 0], 0, 0.25, ylim=(-1.6, 1.6))
    ax[0].set_title("The head: two sine waves, 180 Hz and 330 Hz")
    wave(ax[1], d[:, 1], 0, 0.25, ylim=(-1.6, 1.6))
    ax[1].set_title("The wires: high-passed noise that lasts longer")
    wave(ax[2], d[:, 2], 0, 0.25)
    ax[2].set_title("The finished snare: both, with the pitch bend at the front")
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "03-snare-parts")

    fig, ax = panels(1, 4, height=2.2, sharey=True)
    for a, col, title in zip(ax[0], (3, 4, 5, 6), ("white noise", "highpass 1800", "then lowpass 8500", "bandpass 1300")):
        f, db = spectrum(d[:, col], smooth=6)
        a.plot(f, db, color=C1, lw=2)
        logf(a, 100, 20000)
        a.set_xticks([100, 1000, 10000])
        a.set_xticklabels(["100", "1k", "10k"])
        a.set_ylim(-45, 5)
        a.set_title(title)
        a.set_xlabel("frequency (Hz)")
    ax[0][0].set_ylabel("level (dB)")
    save(fig, "03-noise-filters")

    fig, ax = panels(3, height=1.25, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 7], 0, 0.25, ylim=(-1.1, 1.1))
    ax[0].set_title("clap_single: one burst of band-passed noise")
    wave(ax[1], d[:, 8], 0, 0.25, color=C2, lw=2, ylim=(0, 1.1))
    ax[1].set_title("The clap's envelope: three bursts 11 ms apart, then the room")
    wave(ax[2], d[:, 9], 0, 0.25, ylim=(-1.1, 1.1))
    ax[2].set_title("clap: the same noise under that envelope")
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "03-clap")


def fig_flow_snare():
    flow("03-flow-snare", {
        "o1": (0, 0, "sine\ntune", "box"),
        "o2": (0, 1, "sine\ntune × 1.83", "box"),
        "e1": (1, 0, "× decay 0.07", "box"),
        "e2": (1, 1, "× decay 0.04", "box"),
        "n": (0, 2, "white noise", "src"),
        "hp": (1, 2, "high-pass 1.8 kHz\nlow-pass 8.5 kHz", "box"),
        "e3": (2, 2, "× decay time", "box"),
        "head": (2, 0.5, "+", "op"),
        "sum": (3, 1, "+", "op"),
        "out": (4, 1, "snare", "out"),
    }, [("o1", "e1"), ("o2", "e2"), ("e1", "head"), ("e2", "head"), ("n", "hp"), ("hp", "e3"),
        ("head", "sum"), ("e3", "sum"), ("sum", "out")],
        note="Top two rows: the head.  Bottom row: the wires, scaled by snappy.")


# ================================================================= chapter 4 ====
def fig_hats():
    src = ("use drumlib::*\nuse basickit::*\nuse filter::*\nuse noise::*\n" + ONE
           + "let third = [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]\n" + grab("basickit.mmm", "sizzle") + """
fn dsp(){
    let step = step16(120, 0.5)
    let tk = tick(step)
    let x = hit(one, step, tk)
    let c = hit(third, step, tk)
    (square(phase(FIRST, 0)), BANK, sizzle(), highpass(white!(), 7000, 0.7),
     open_hat(x, 0, 0.3), open_hat(x, c, 0.3), closed_hat(c, 0.03))
}
""")
    bank, freqs = bank_of("basickit.mmm", "sizzle")
    src = src.replace("BANK", bank).replace("FIRST", f"{freqs[0]:g}")
    d = render("hats", src, 2.0)
    fig, ax = panels(3, height=1.2, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 0], 0, 0.03, lw=1.5, ylim=(-1.25, 1.25))
    ax[0].set_title(f"One square wave at {freqs[0]:g} Hz")
    wave(ax[1], d[:, 1], 0, 0.03, lw=1.2, ylim=(-1.25, 1.25))
    ax[1].set_title("metal6: six square waves at unrelated pitches, added together")
    wave(ax[2], d[:, 2], 0, 0.03, lw=0.8, ylim=(-1.25, 1.25))
    ax[2].set_title("sizzle: the same six after the band-pass and high-pass filters")
    ax[2].set_xlabel("time (ms)")
    save(fig, "04-square-bank")

    fig, ax = panels(1, 3, height=2.3, sharey=True)
    for a, col, title in zip(ax[0], (1, 2, 3), ("six squares, unfiltered", "after the filters (the metal hat)", "high-passed white noise")):
        f, db = spectrum(d[:SR, col])
        a.plot(f, db, color=C1, lw=0.5)
        logf(a, 100, 20000)
        a.set_xticks([100, 1000, 10000])
        a.set_xticklabels(["100", "1k", "10k"])
        a.set_ylim(-60, 5)
        a.set_title(title)
        a.set_xlabel("frequency (Hz)")
    ax[0][0].set_ylabel("level (dB)")
    save(fig, "04-hat-spectra")

    fig, ax = panels(3, height=1.15, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 4], 0, 0.7, lw=0.6, ylim=(-1, 1))
    ax[0].set_title("open_hat left to ring")
    wave(ax[1], d[:, 5], 0, 0.7, lw=0.6, ylim=(-1, 1))
    ax[1].set_title("open_hat with a closed hat arriving at 250 ms: the choke")
    wave(ax[2], d[:, 6], 0, 0.7, lw=0.6, color=C2, ylim=(-1, 1))
    ax[2].set_title("the closed hat that did it")
    ax[2].set_xlabel("time (ms)")
    for a in ax[:2]:
        a.axvline(250, color=INK2, lw=1.5, ls=(0, (6, 4)))
    save(fig, "04-choke")


def fig_flow_hat():
    flow("04-flow-hat", {
        "bank": (0, 0, "six square\nwaves", "src"),
        "bp": (1, 0, "band-pass\n8 kHz", "box"),
        "hp": (2, 0, "high-pass\n7 kHz", "box"),
        "c": (3, 0, "×", "op"),
        "ce": (3, 1, "short decay", "box"),
        "o": (3, -1, "×", "op"),
        "oe": (3, -2, "long decay\n× choke", "box"),
        "co": (4, 0, "closed hat", "out"),
        "oo": (4, -1, "open hat", "out"),
    }, [("bank", "bp"), ("bp", "hp"), ("hp", "c"), ("ce", "c"), ("c", "co"), ("hp", "o"), ("oe", "o"), ("o", "oo")])


# ================================================================= chapter 5 ====
def fig_808():
    src = ("use drumlib::*\nuse tr808::*\nuse tr909::*\nuse tr606::*\nuse filter::*\nuse noise::*\nuse math::*\n" + ONE
           + grab("drumlib.mmm", "spin") + grab("tr808.mmm", "bank808", "low_band", "high_band") + """
fn dsp(){
""" + HIT + """    let (re, im) = spin(x, 50, 0.06)
    (re, im, bd808(x, 0.5, 0.5), bank808(), low_band(), high_band(), cy808(x, 0.5, 0.9),
     bd909(x, 0.4, 0.8, 0.3), bd606(x), sd909(x, 185, 0.5, 0.8), ch606(x), oh606(x, 0), oh606(x, x),
     bd808(x, 0.4, 0.45), bd909(x, 0.4, 0, 0.3), sd808(x, 0.5, 0.7))
}
""")
    d = render("808", src, 2.5)

    fig, ax = panels(1, 2, height=3.0, gridspec_kw={"width_ratios": [1, 1.7]})
    a, b = ax[0]
    n = int(0.3 * SR)
    a.plot(d[:n, 0], d[:n, 1], color=C1, lw=1.2)
    a.plot([d[0, 0]], [d[0, 1]], "o", color=C2, ms=7)
    a.annotate("the hit knocks\nthe point out here", (d[0, 0], d[0, 1]), xytext=(0.3, 0.72), fontsize=8.5,
               color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=1))
    a.set_aspect("equal")
    a.set_xlim(-1.1, 1.1)
    a.set_ylim(-1.1, 1.1)
    a.set_xlabel("re")
    a.set_ylabel("im")
    a.set_title("spin: the point spirals inwards")
    wave(b, d[:, 1], 0, 0.3, lw=1.5)
    b.set_xlabel("time since the hit (ms)")
    b.set_title("ping returns im: a sine that fades by itself")
    save(fig, "05-spin")

    fig, ax = panels(3, height=1.3)
    ax = ax[:, 0]
    wave(ax[0], d[:, 2], 0, 1.2, lw=0.9)
    ax[0].set_title("bd808(x, 0.5, 0.5): more than a second of slowly fading, nearly pure tone")
    ax[0].set_xlabel("time since the hit (ms)")
    wave(ax[1], d[:, 2], 0, 0.06, lw=1.5)
    ax[1].axvspan(0, 6, color="#eaf2fc", lw=0)
    ax[1].set_title("The first 60 ms. Shaded: the 6 ms in which the resonator runs at more than twice its resting pitch")
    ax[1].set_xlabel("time since the hit (ms)")
    tt, ff = pitch_track(d[:, 2], 1.3)
    keep = tt > 0.012
    ax[2].plot(tt[keep] * 1000, ff[keep], color=C1, lw=2)
    ax[2].set_xlim(0, 1200)
    ax[2].set_ylim(48, 57)
    ax[2].set_title("Pitch after the attack (Hz): the sigh, from 55 Hz down to 50 Hz")
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "05-bd808")

    fig, ax = panels(3, height=1.25, sharex=True)
    ax = ax[:, 0]
    for a, col, title in zip(ax, (3, 4, 5), ("bank808: six square waves. The tallest peaks are the six fundamentals",
                                             "low_band: what the 3440 Hz band-pass keeps",
                                             "high_band: what the 7100 Hz band-pass keeps")):
        f, db = spectrum(d[:SR, col])
        a.plot(f, db, color=C1, lw=0.8)
        logf(a, 100, 20000)
        a.set_ylim(-70, 5)
        a.set_title(title)
    for a, fc in ((ax[1], 3440), (ax[2], 7100)):
        a.axvline(fc, color=INK2, lw=1.5, ls=(0, (6, 4)))
    ax[2].set_xlabel("frequency (Hz)")
    ax[1].set_ylabel("level (dB)")
    save(fig, "05-bank808")

    fig, ax = panels(1, height=2.9)
    a = ax[0, 0]
    im = spectrogram(a, d[:, 6], 1.6, 12000, fmin=1500)
    a.set_xlabel("time since the hit (ms)")
    a.set_ylabel("frequency (kHz)")
    a.set_title("cy808(x, 0.5, 0.9): the band around 3.4 kHz rings on long after the band around 7.1 kHz has faded")
    cb = fig.colorbar(im, ax=a, pad=0.01)
    cb.set_label("level (dB)")
    cb.outline.set_visible(False)
    save(fig, "05-cymbal")
    return d


def fig_ping_repeats():
    src = "use drumlib::*\n" + grab_let("09_ping.mmm", "pattern") + """
fn dsp(){
    let step = step16(100, 0.5)
    let x = hit(pattern, step, tick(step))
    (x, ping(x, 50, 0.4))
}
"""
    d = render("ping", src, 2.4)
    fig, ax = panels(2, height=1.3, sharex=True)
    ax = ax[:, 0]
    stems(ax[0], d[:, 0], 0, 2.4)
    ax[0].set_ylim(0, 1.15)
    ax[0].set_title("The hits: one bar of 09_ping.mmm. The last three are equally strong")
    ax[1].plot(np.arange(len(d)) / SR, d[:, 1], color=C1, lw=0.8)
    ax[1].set_ylim(-1.7, 1.7)
    ax[1].set_title("ping(x, 50, 0.4): each hit adds to the motion already there. It can boost the ringing or cancel it")
    ax[1].set_xlabel("time (s)")
    save(fig, "05-ping-repeats")


def fig_flow_808():
    flow("05-flow-bd808", {
        "x": (0, 0, "hit pulse", "src"),
        "res": (1, 0, "resonator\n49.5 Hz", "box"),
        "f": (1, 1, "pitch: high 6 ms,\nthen follows level", "box"),
        "sum": (2, 0, "+", "op"),
        "click": (2, 1, "1 ms click", "box"),
        "lp": (3, 0, "low-pass\n(tone)", "box"),
        "out": (4, 0, "bass drum", "out"),
    }, [("x", "res"), ("f", "res"), ("res", "sum"), ("click", "sum"), ("sum", "lp"), ("lp", "out")],
        note="No oscillator and no amplitude envelope: the resonator fades by itself.")


# ================================================================= chapter 6 ====
def fig_909(d):
    fig, ax = panels(3, height=1.3, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], d[:, 13], 0, 0.4, lw=1.2)
    ax[0].set_title("bd808: a brief high start, then straight to its resting pitch")
    wave(ax[1], d[:, 7], 0, 0.4, lw=1.2)
    ax[1].set_title("bd909: a snap of noise, then cycles that start tightly packed and spread out")
    for col, lab, c in ((13, "bd808", C1), (14, "bd909", C2)):
        tt, ff = pitch_track(d[:, col], 0.42)
        keep = tt > (0.012 if col == 13 else 0)
        ax[2].plot(tt[keep] * 1000, ff[keep], color=c, lw=2, label=lab)
    ax[2].set_ylim(0, 300)
    ax[2].set_title("Pitch (Hz)")
    ax[2].legend(loc="upper right", ncols=2, fontsize=8.5)
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "06-bd909-vs-bd808")

    fig, ax = panels(2, 2, height=2.1)
    for j, (col, name) in enumerate(((15, "sd808"), (9, "sd909"))):
        spectrogram(ax[0][j], d[:, col], 0.3, 1000, win=2048, hop=48)
        ax[0][j].set_title(name + ": the drum, below 1 kHz")
        im = spectrogram(ax[1][j], d[:, col], 0.3, 12000, win=512, hop=48)
        ax[1][j].set_title(name + ": the noise, up to 12 kHz")
        ax[1][j].set_xlabel("time since the hit (ms)")
    ax[0][0].set_ylabel("frequency (kHz)")
    ax[1][0].set_ylabel("frequency (kHz)")
    fig.tight_layout()
    cb = fig.colorbar(im, ax=ax.ravel().tolist(), pad=0.015)
    cb.set_label("level (dB)")
    cb.outline.set_visible(False)
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, "06-snares.png"))
    plt.close(fig)
    print("wrote docs/img/06-snares.png")


def fig_lofi():
    src = """use drumlib::*
fn dsp(){
    let s = sine(phase(200, 0))
    (s, downsample(s, 4000), crush(s, 3), crush(downsample(s, 4000), 3))
}
"""
    d = render("lofi", src, 0.1)
    fig, ax = panels(3, height=1.2, sharex=True)
    ax = ax[:, 0]
    n = int(0.01 * SR)
    tm = np.arange(n) / SR * 1000
    for a, col, title in zip(ax, (1, 2, 3), ("downsample(s, 4000): the value is held between clock ticks",
                                             "crush(s, 3): only 7 levels to choose from",
                                             "both together")):
        a.plot(tm, d[:n, 0], color=INK2, lw=1.5, ls=(0, (6, 4)))
        a.plot(tm, d[:n, col], color=C1, lw=1.8, drawstyle="steps-post")
        a.set_xlim(0, 10)
        a.set_ylim(-1.2, 1.2)
        a.set_title(title)
    ax[2].set_xlabel("time (ms). Dashed: the 200 Hz sine going in. Settings are exaggerated so the steps show")
    save(fig, "06-lofi")


def fig_flow_909():
    flow("06-flow-sd909", {
        "o1": (0, 0, "oscillator 1", "box"),
        "o2": (0, 1, "oscillator 2", "box"),
        "s1": (1, 0, "shaper\n× envelope", "box"),
        "s2": (1, 1, "shaper\n× envelope", "box"),
        "n": (0, 2.5, "white noise", "src"),
        "lp": (1, 2.5, "low-pass", "box"),
        "e1": (2, 2, "× short\nenvelope", "box"),
        "hp": (2, 3, "high-pass", "box"),
        "e2": (3, 3, "× longer\nenvelope", "box"),
        "sum": (4, 1.5, "+", "op"),
        "out": (5, 1.5, "snare", "out"),
    }, [("o1", "s1"), ("o2", "s2"), ("n", "lp"), ("lp", "e1"), ("lp", "hp"), ("hp", "e2"),
        ("s1", "sum"), ("s2", "sum"), ("e1", "sum"), ("e2", "sum"), ("sum", "out")],
        note="One noise source, two bands, two envelopes.")


# ================================================================= chapter 7 ====
def fig_606(d):
    fig, ax = panels(3, height=1.2, sharex=True)
    ax = ax[:, 0]
    for a, col, title in zip(ax, (8, 13, 7), ("bd606: over within about 150 ms",
                                              "bd808 (time 0.45)", "bd909 (time 0.3)")):
        wave(a, d[:, col], 0, 0.8, lw=0.9)
        a.set_title(title)
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "07-three-kicks")

    fig, ax = panels(1, height=1.6)
    a = ax[0, 0]
    banks = (("808", bank_of("tr808.mmm", "bank808")[1], C1), ("606", bank_of("tr606.mmm", "bank606")[1], C2))
    for row, (name, freqs, c) in enumerate(banks):
        a.hlines(row, min(freqs), max(freqs), color=GRID, lw=6)
        a.plot(freqs, [row] * 6, "o", color=c, ms=9, mec=SURFACE, mew=2)
    a.set_yticks([0, 1])
    a.set_yticklabels(["808", "606"])
    a.set_ylim(1.6, -0.6)
    logf(a, 180, 900)
    a.set_xticks([200, 300, 400, 500, 600, 800])
    a.set_xticklabels(["200", "300", "400", "500", "600", "800"])
    a.set_xlabel("oscillator frequency (Hz)")
    a.set_title("The six oscillators of each bank: the 606's sit closer together")
    a.grid(axis="y", visible=False)
    save(fig, "07-banks")

    fig, ax = panels(3, height=1.15, sharex=True)
    ax = ax[:, 0]
    for a, col, title in zip(ax, (10, 11, 12), ("ch606: the closed hat", "oh606 alone: the open hat",
                                                "oh606 with a closed hat on the same step: the half-open hat")):
        wave(a, d[:, col], 0, 0.4, lw=0.6, ylim=(-0.75, 0.75))
        a.set_title(title)
    ax[2].set_xlabel("time since the hit (ms)")
    save(fig, "07-hats606")


# ================================================================= chapter 8 ====
def fig_fm():
    cols = [f"fm(phase(220, 0), sine(phase(220 * {r}, 0)) * {dp})" for r in (2, 1.41) for dp in (0, 1.5, 5)]
    src = ("use drumlib::*\nuse modern::*\n" + ONE + "fn dsp(){\n" + HIT
           + "    let imp = if (now < 1) 1 else 0\n    (" + ",\n     ".join(cols) + """,
     fm_perc(x, 220, 3.37, 1, 0.3), fm_snare(x, 190, 0, 0.14), fm_snare(x, 190, 0.3, 0.14), fm_snare(x, 190, 1, 0.14),
     multimode(imp, 1000, 1.5, 0), multimode(imp, 1000, 1.5, 0.5), multimode(imp, 1000, 1.5, 1))
}
""")
    d = render("fm", src, 1.5)

    fig, ax = panels(3, 4, height=1.25, width=9.0)
    for r, depth in enumerate((0, 1.5, 5)):
        for half, ratio in enumerate((2, 1.41)):
            x = d[:, half * 3 + r]
            a = ax[r][half * 2]
            n = int(0.02 * SR)
            a.plot(np.arange(n) / SR * 1000, x[:n], color=C1 if half == 0 else C2, lw=1.2)
            a.set_xlim(0, 20)
            a.set_ylim(-1.2, 1.2)
            a.set_yticks([])
            a.set_title(f"ratio {ratio}, depth {depth}")
            b = ax[r][half * 2 + 1]
            f, db = spectrum(x[:SR])
            b.plot(f, db, color=C1 if half == 0 else C2, lw=1)
            b.set_xlim(0, 4000)
            b.set_ylim(-60, 5)
            b.set_yticks([])
            b.set_xticks([0, 1000, 2000, 3000, 4000])
            b.set_xticklabels(["0", "1k", "2k", "3k", "4k"])
            if r == 2:
                a.set_xlabel("time (ms)")
                b.set_xlabel("frequency (Hz)")
    fig.suptitle("A 220 Hz sine pushed by a second sine. Left pair: modulator at twice the pitch. Right pair: at 1.41 times. Spectra span 60 dB",
                 fontsize=9.5, x=0.01, ha="left")
    save(fig, "08-fm-grid")

    fig, ax = panels(1, height=2.9)
    a = ax[0, 0]
    im = spectrogram(a, d[:, 6], 0.6, 6000, win=2048, hop=96)
    a.set_xlabel("time since the hit (ms)")
    a.set_ylabel("frequency (kHz)")
    a.set_title("fm_perc(x, 220, 3.37, 1, 0.3): many frequencies at the hit, one left by the end")
    cb = fig.colorbar(im, ax=a, pad=0.01)
    cb.set_label("level (dB)")
    cb.outline.set_visible(False)
    save(fig, "08-fm-perc")

    fig, ax = panels(1, 3, height=2.2, sharey=True)
    for a, col, title in zip(ax[0], (7, 8, 9), ("fm_snare, color 0: a tone", "color 0.3: a skirt of noise", "color 1: mostly noise")):
        f, db = spectrum(d[:int(0.3 * SR), col], smooth=12)
        a.plot(f, db, color=C1, lw=2)
        logf(a, 50, 20000)
        a.set_xticks([100, 1000, 10000])
        a.set_xticklabels(["100", "1k", "10k"])
        a.set_ylim(-60, 5)
        a.set_title(title)
        a.set_xlabel("frequency (Hz)")
    ax[0][0].set_ylabel("level (dB)")
    save(fig, "08-fm-snare")

    fig, ax = panels(1, height=2.4)
    a = ax[0, 0]
    for col, lab, c in ((10, "mode 0: low-pass", C1), (11, "mode 0.5: band-pass", C2), (12, "mode 1: high-pass", C3)):
        H = np.abs(np.fft.rfft(d[:SR, col]))
        f = np.fft.rfftfreq(SR, 1 / SR)
        a.plot(f[1:], 20 * np.log10(H[1:] + 1e-9), color=c, lw=2)
    logf(a, 50, 20000)
    a.set_ylim(-40, 8)
    a.axvline(1000, color=INK2, lw=1.5, ls=(0, (6, 4)))
    a.set_xlabel("frequency (Hz). Dashed line: the cutoff, 1000 Hz")
    a.set_ylabel("gain (dB)")
    a.set_title("multimode(x, 1000, 1.5, mode): one filter, three responses")
    for x, y, lab in ((58, 2.5, "mode 0: low-pass"), (6200, 3, "mode 1: high-pass"), (2600, -7.5, "mode 0.5: band-pass")):
        a.text(x, y, lab, fontsize=8.5, color=INK, va="bottom")
    save(fig, "08-multimode")


def fig_sequencer():
    lets = grab_let("14_modern_kit.mmm", "kick_pat", "kick_tune", "snare_pat", "snare_odds", "hat_pat", "hat_rolls")
    src = "use drumlib::*\nuse modern::*\nlet bpm = 132\n" + lets + """
fn dsp(){
    let step = step16(bpm, 0.5)
    let tk = tick(step)
    let i = step % 16
    let kx = hit(kick_pat, step, tk)
    let h = hit(hat_pat, step, tk)
    let s = hit(snare_pat, step, tk)
    (kx, latch(kick_tune[i], kx > 0), h, retrig(h, hat_rolls[i], bpm), s, chance(s, snare_odds[i]))
}
"""
    bar = 60 / 132 * 4
    d = render("seq", src, bar * 4)
    fig, ax = panels(4, height=1.1)
    ax = ax[:, 0]
    t = np.arange(len(d)) / SR / bar
    stems(ax[0], d[:, 0], 0, bar)
    ax[0].set_ylim(0, 1.15)
    ax[0].set_title("Kick hits over one bar (the axes of the first three plots are in bars)")
    ax[1].plot(t, d[:, 1], color=C1, lw=2, drawstyle="steps-post")
    ax[1].set_xlim(-0.012, 1)
    ax[1].set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax[1].set_xticklabels(["0", "0.25", "0.5", "0.75", "1"])
    ax[1].set_ylim(40, 72)
    ax[1].set_title("The kick's tune over the same bar, latched from kick_tune at each hit (Hz): a parameter lock")
    stems(ax[2], d[:, 3], 0, bar)
    ax[2].set_ylim(0, 1.15)
    ax[2].set_title("Hat hits over the same bar, after retrig: the 8th step is doubled, the 16th becomes four")
    for a in ax[:1].tolist() + [ax[2]]:
        a.set_xticks(np.arange(0, bar + 1e-6, bar / 4))
        a.set_xticklabels(["0", "0.25", "0.5", "0.75", "1"])
    before = np.nonzero(d[:, 4])[0]
    after = np.nonzero(d[:, 5])[0]
    ax[3].plot(before / SR / bar, d[before, 4], "o", ms=8, mfc=SURFACE, mec=INK2, mew=1.5, label="programmed")
    ax[3].vlines(after / SR / bar, 0, d[after, 5], color=C1, lw=2)
    ax[3].plot(after / SR / bar, d[after, 5], "o", ms=4.5, color=C1, label="played")
    ax[3].set_xlim(-0.05, 4)
    ax[3].set_ylim(0, 1.95)
    ax[3].set_yticks([0, 1])
    ax[3].set_xticks([0, 1, 2, 3, 4])
    ax[3].set_title("Snare over four bars with chance: the quiet ghost notes come and go")
    ax[3].legend(loc="upper right", ncols=2, fontsize=8.5)
    ax[3].set_xlabel("bars")
    save(fig, "08-sequencer")


def fig_pump():
    src = open(os.path.join(EX, "14_modern_kit.mmm")).read()
    last = "    (tanh(bus_l), tanh(bus_r))\n"
    assert last in src
    src = src.replace(last, "    (overdrive(left, 1.5), bus_l)\n")
    bar = 60 / 132 * 4
    d = render("pump", src, bar * 2)
    seg = slice(int(bar * SR), int(bar * 2 * SR))
    pre, post = d[seg, 0], d[seg, 1]
    w = 240
    n = len(pre) // w
    rp = np.sqrt(np.mean(pre[:n * w].reshape(n, w) ** 2, axis=1))
    rq = np.sqrt(np.mean(post[:n * w].reshape(n, w) ** 2, axis=1))
    gain = 20 * np.log10((rq + 1e-6) / (rp + 1e-6))
    tb = (np.arange(n) + 0.5) * w / SR / bar
    t = np.arange(len(pre)) / SR / bar
    fig, ax = panels(3, height=1.25, sharex=True)
    ax = ax[:, 0]
    ax[0].plot(t, pre, color=C1, lw=0.6)
    ax[0].set_ylim(-1.1, 1.1)
    ax[0].set_title("The mix going into glue (one bar of 14_modern_kit.mmm, left channel)")
    ax[1].plot(tb, gain, color=C2, lw=2)
    ax[1].set_ylim(-10, 1)
    ax[1].set_title("Gain applied by glue (dB): pushed down by each kick, recovering in between")
    ax[2].plot(t, post, color=C1, lw=0.6)
    ax[2].set_ylim(-1.1, 1.1)
    ax[2].set_title("Coming out")
    ax[2].set_xlim(0, 1)
    ax[2].set_xlabel("bars")
    save(fig, "08-pump")


def fig_flow_modern():
    flow("08-flow-track", {
        "v": (0, 0, "voice\nfm_kick, ...", "src"),
        "od": (1, 0, "overdrive", "box"),
        "f": (2, 0, "multimode\nfilter", "box"),
        "fe": (2, 1, "filter\nenvelope", "box"),
        "ds": (3, 0, "downsample", "box"),
        "mix": (4, 0, "mixer", "box"),
        "send": (4, 1, "delay send", "box"),
        "mod": (5, 0, "overdrive", "box"),
        "glue": (6, 0, "glue", "box"),
        "out": (7, 0, "out", "out"),
    }, [("v", "od"), ("od", "f"), ("fe", "f"), ("f", "ds"), ("ds", "mix"), ("send", "mix"), ("mix", "mod"),
        ("mod", "glue"), ("glue", "out")], col=1.5,
        note="Left of the mixer: once per track.  Right of it: once, for the whole kit.")


# ============================================================ chapters 9, 10 ====
def nums(filename, name):
    """The numbers of a top-level `let name = [...]`, read from the example."""
    body = grab_let(filename, name).split("=", 1)[1]
    return np.array([float(v) for v in re.findall(r"-?\d+\.?\d*", body)])


def fig_ghost():
    src = "use drumlib::*\nuse breakkit::*\n" + ONE + "let soft = [0.3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]\n" + """
fn dsp(){
""" + HIT + """    (brk_snare(x, 1), brk_snare(hit(soft, step, tk), 1), brk_kick(x, 1), brk_kick(x, 1.2))
}
"""
    d = render("ghost", src, 0.5)
    hard, soft = d[:, 0], d[:, 1]
    fig, ax = panels(1, 3, height=2.3, gridspec_kw={"width_ratios": [1, 1, 1.5]})
    ax = ax[0]
    lim = np.abs(hard).max() * 1.08
    for a, x, c, title in ((ax[0], hard, C1, "Hit at velocity 1"), (ax[1], soft, C2, "Hit at velocity 0.3: a ghost note")):
        wave(a, x, 0, 0.2, color=c, lw=0.7, ylim=(-lim, lim))
        a.set_title(title)
        a.set_xlabel("ms")
    def tone(x):
        # Energy around the head's 205 Hz tone, which is the peak of both spectra.
        X = np.abs(np.fft.rfft(x[:int(0.25 * SR)])) ** 2
        fr = np.fft.rfftfreq(int(0.25 * SR), 1 / SR)
        return X[(fr > 150) & (fr < 260)].sum()

    for x, c, label in ((hard, C1, "velocity 1"), (soft, C2, "velocity 0.3")):
        f, db = spectrum(x[:int(0.25 * SR)], smooth=6, window=False)
        offset = 10 * np.log10(tone(x) / tone(hard))
        ax[2].plot(f, db + offset, color=c, lw=2, label=label)
    logf(ax[2], 80, 20000)
    ax[2].set_ylim(-70, 22)
    ax[2].set_yticks([-60, -40, -20, 0])
    ax[2].set_title("Their spectra (dB, on one scale)")
    ax[2].set_xlabel("Hz")
    ax[2].legend(loc="upper right", fontsize=8.5)
    save(fig, "09-ghost")

    k1, k2 = d[:, 2], d[:, 3]
    fig, ax = panels(2, height=1.25, sharex=True)
    ax = ax[:, 0]
    wave(ax[0], k1, 0, 0.25, color=C1)
    ax[0].set_title("brk_kick at speed 1")
    wave(ax[1], k2, 0, 0.25, color=C2)
    ax[1].set_title("The same hit at speed 1.2: every cycle and every envelope is shorter by the same factor")
    ax[1].set_xlabel("ms")
    save(fig, "09-speed")


def fig_break():
    rows = [("crash", "crash_bars", C3), ("ride", "ride_bars", C3), ("snare", "snare_bars", C2), ("kick", "kick_bars", C1)]
    fig, ax = plt.subplots(figsize=(8.0, 2.4))
    for y, (label, name, color) in enumerate(rows):
        v = nums("breakkit.mmm", name)
        assert len(v) == 64
        i = np.nonzero(v)[0]
        ax.scatter(i, np.full(len(i), y), s=15 + 75 * v[i] ** 2, color=color, zorder=3)
    for b in range(5):
        ax.axvline(b * 16 - 0.5, color=INK2, lw=1)
    ax.set_yticks(range(4))
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_ylim(-0.6, 3.6)
    ax.set_xlim(-1, 64)
    ax.set_xticks([0, 16, 32, 48])
    ax.set_xticklabels(["bar 1  (position 0)", "bar 2  (16)", "bar 3  (32)", "bar 4  (48)"], ha="left")
    ax.set_xticks(np.arange(0, 64, 4), minor=True)
    ax.grid(True, which="minor", axis="x")
    ax.grid(False, axis="y")
    ax.set_title("The four bars in breakkit.mmm. A larger dot is a harder hit; the small snare dots are ghost notes")
    save(fig, "09-break")


def fig_feel():
    src = open(os.path.join(EX, "15_ghost_notes.mmm")).read()
    last = "    (out, out)\n"
    assert last in src
    src = src.replace(last, "    (sx, sx)\n")
    step = 60 / 100 / 4
    bar = step * 16
    d = render("feel", src, bar * 8)
    fig, ax = panels(2, height=1.2, sharex=True)
    ax = ax[:, 0]
    for a, first_bar, color, title in (
            (ax[0], 4, C1, "Part 2 of 15_ghost_notes.mmm: snare hits exactly on the grid"),
            (ax[1], 6, C2, "Part 3: ghost notes 12 ms late, and each backbeat a flam (a quiet note, then the hit 25 ms after it)")):
        seg = d[int(first_bar * bar * SR):int((first_bar + 1) * bar * SR), 0]
        i = np.nonzero(seg)[0]
        a.vlines(i / SR / step, 0, seg[i], color=color, lw=2)
        a.plot(i / SR / step, seg[i], "o", color=color, ms=4)
        a.set_ylim(0, 1.15)
        a.set_xlim(-0.3, 16)
        a.set_xticks(range(0, 17))
        a.set_title(title)
    ax[1].set_xlabel("16th-note steps of one bar")
    save(fig, "09-feel")


def fig_chop():
    order, rolls, tune = (nums("17_chop.mmm", n) for n in ("order", "rolls", "tune"))
    assert len(order) == len(rolls) == len(tune) == 64
    x = np.arange(65)
    fig, ax = panels(3, height=1.0, sharex=True, gridspec_kw={"height_ratios": [2.6, 1, 1]})
    ax = ax[:, 0]
    ax[0].plot(x, x, color=GRID, lw=2, label="the record played straight")
    ax[0].plot(x, np.append(order, order[-1]), color=C1, lw=2, drawstyle="steps-post", label="order")
    ax[0].set_yticks([0, 16, 32, 48, 64])
    ax[0].set_ylim(-2, 66)
    ax[0].set_title("17_chop.mmm: the position on the record that each step plays")
    ax[0].legend(loc="upper left", fontsize=8.5, ncols=2)
    ax[1].plot(x, np.append(rolls, rolls[-1]), color=C2, lw=2, drawstyle="steps-post")
    ax[1].set_ylim(0.5, 3.5)
    ax[1].set_yticks([1, 2, 3])
    ax[1].set_title("rolls: strikes inside the step")
    ax[2].plot(x, np.append(tune, tune[-1]), color=C3, lw=2, drawstyle="steps-post")
    ax[2].set_ylim(-5.5, 8.5)
    ax[2].set_yticks([-4, 0, 4, 8])
    ax[2].set_title("tune: semitones")
    ax[2].set_xlim(0, 64)
    ax[2].set_xticks([0, 16, 32, 48, 64])
    ax[2].set_xlabel("step of the four-bar phrase")
    save(fig, "10-chop")


def fig_chance():
    src = open(os.path.join(EX, "18_chance.mmm")).read()
    last = "    let out = dusty(break_loop(pos, tk, speed)) * 0.8\n    (out, out)\n"
    assert last in src
    src = src.replace(last, "    (step, pos, if (cut) 1 else 0, n)\n")
    step = 15 / 165
    d = render("chance", src, step * 64 * 4)
    first = np.concatenate([[0], np.nonzero(np.diff(d[:, 0]))[0] + 1])
    assert len(first) == 256, len(first)
    pos, cut = d[first, 1].reshape(4, 64), d[first, 2].reshape(4, 64)
    assert (pos[0] == pos[2]).all() and (pos[1] == pos[3]).all() and (pos[0] != pos[1]).any()
    wild = nums("18_chance.mmm", "wild")
    fig, ax = panels(3, height=1.25, sharex=True, gridspec_kw={"height_ratios": [1, 2, 2]})
    ax = ax[:, 0]
    ax[0].bar(np.arange(16) * 4 + 2, wild, width=3.6, color=GRID)
    ax[0].set_ylim(0, 1.05)
    ax[0].set_title("wild: the odds of a cut on each beat")
    x = np.arange(65)
    for a, row, title in ((ax[1], 0, "Phrases 1 and 3: position played on each step (cut slices marked)"),
                          (ax[2], 1, "Phrases 2 and 4: other dice, same odds")):
        a.plot(x, x, color=GRID, lw=2)
        a.plot(x, np.append(pos[row], pos[row][-1]), color=C1, lw=2, drawstyle="steps-post")
        i = np.nonzero(cut[row])[0]
        a.plot(i + 0.5, pos[row][i], "o", color=C2, ms=3.5)
        a.set_yticks([0, 16, 32, 48, 64])
        a.set_ylim(-2, 66)
        a.set_title(title)
    ax[2].set_xlim(0, 64)
    ax[2].set_xticks([0, 16, 32, 48, 64])
    ax[2].set_xlabel("step of the four-bar phrase")
    save(fig, "10-chance")


def fig_glitch():
    src = open(os.path.join(EX, "19_jungle.mmm")).read()
    last = "    (tanh(out), tanh(out))\n"
    assert last in src
    src = src.replace(last, "    (drums, bus)\n")
    glitch = nums("19_jungle.mmm", "glitch")
    step = 15 / 165
    d = render("glitch", src, step * 64)
    fig, ax = panels(4, height=1.05)
    ax = ax[:, 0]

    def pair(a_in, a_out, s0, s1, what):
        t = np.arange(int(s0 * step * SR), int(s1 * step * SR))
        for a, ch, color in ((a_in, 0, C1), (a_out, 1, C2)):
            a.plot(t / SR / step, d[t, ch], color=color, lw=0.6)
            a.set_xlim(s0, s1)
            a.set_ylim(-1.1, 1.1)
            a.set_xticks(range(s0, s1 + 1))
            on = [i for i in range(s0, s1) if glitch[i] > 0]
            a.axvspan(on[0], on[-1] + 1, color=GRID, alpha=0.6, lw=0)
        a_in.set_title(f"The drum bus going in (steps {s0} to {s1} of 19_jungle.mmm)")
        a_out.set_title(what)

    pair(ax[0], ax[1], 56, 64, "After stutter: the grey area repeats the 16th note before it twice, then the last half of that twice")
    pair(ax[2], ax[3], 34, 42, "After rewind: in the grey area the sound runs backwards from where the area begins")
    ax[3].set_xlabel("step")
    save(fig, "10-glitch")


def fig_flow_jungle():
    flow("10-flow-jungle", {
        "st": (0, 0, "step", "src"),
        "ch": (1, 0, "chance", "box"),
        "bl": (2, 0, "break_loop\n(pos, tk, speed)", "box"),
        "du": (3, 0, "dusty", "box"),
        "gl": (4, 0, "stutter\nrewind", "box"),
        "mix": (5, 0, "+", "op"),
        "glue": (6, 0, "glue", "box"),
        "out": (7, 0, "out", "out"),
        "bp": (4, 1, "bass pattern", "src"),
        "sub": (5, 1, "sub", "box"),
    }, [("st", "ch"), ("ch", "bl"), ("bl", "du"), ("du", "gl"), ("gl", "mix"), ("mix", "glue"), ("glue", "out"),
        ("bp", "sub"), ("sub", "mix")], col=1.5,
        note="Chopping changes what the break is asked to play. Glitches change the sound after it is played.")


FIGURES = {
    "clock": fig_clock, "envelopes": fig_envelopes, "flow-voice": fig_flow_voice,
    "kick": fig_kick, "flow-kick": fig_flow_kick,
    "snare": fig_snare, "flow-snare": fig_flow_snare,
    "hats": fig_hats, "flow-hat": fig_flow_hat,
    "ping": fig_ping_repeats, "flow-808": fig_flow_808,
    "lofi": fig_lofi, "flow-909": fig_flow_909,
    "fm": fig_fm, "sequencer": fig_sequencer, "pump": fig_pump, "flow-modern": fig_flow_modern,
    "ghost": fig_ghost, "break": fig_break, "feel": fig_feel,
    "chop": fig_chop, "chance": fig_chance, "glitch": fig_glitch, "flow-jungle": fig_flow_jungle,
}


def main():
    want = sys.argv[1:]
    chosen = lambda name: not want or any(w in name for w in want)
    known = list(FIGURES) + ["808", "909", "606"]
    unknown = [w for w in want if not any(w in name for name in known)]
    if unknown:
        sys.exit(f"no figure matches {unknown}; names are: {', '.join(known)}")
    for name, fn in FIGURES.items():
        if chosen(name):
            fn()
    # The 808, 909 and 606 figures share one render.
    if chosen("808") or chosen("909") or chosen("606"):
        d = fig_808()
        fig_909(d)
        fig_606(d)


if __name__ == "__main__":
    main()

"""Charts for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .checks import CASH, CHECKS, FUNDING, HINT, KNOWN, OPEN, PASS, ROUNDING, UNTESTED  # noqa: E402
from .reports import SHORT  # noqa: E402

INK, SOFT = "#1d2b28", "#5d6f6a"
COLOUR = {PASS: "#1f7a6c", ROUNDING: "#8cc3b5", KNOWN: "#c79a3f", HINT: "#6b5aa8", OPEN: "#c43d2f"}
SAY = {PASS: "Agrees exactly", ROUNDING: "Rounding", KNOWN: "Known item", HINT: "Possible reason", OPEN: "Open"}


def _axes(title: str, note: str, tall: float, left: float):
    fig, ax = plt.subplots(figsize=(9, tall), dpi=150)
    fig.subplots_adjust(top=1 - 1.0 / tall, bottom=0.6 / tall, left=left, right=0.95)
    fig.text(0.02, 1 - 0.33 / tall, title, fontsize=14, fontweight="bold", color=INK)
    fig.text(0.02, 1 - 0.62 / tall, note, fontsize=10, color=SOFT)
    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
    ax.tick_params(colors=SOFT, length=0)
    ax.set_xticks([])
    return fig, ax


def _save(fig, out: Path) -> None:
    fig.savefig(out, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def draw(found: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    n = len(found["companies"])
    fig, ax = _axes("Most gaps have an ordinary explanation", "Share of tested companies, newest report of each, filed January to June 2026", 4.3, 0.3)
    for i, c in enumerate(CHECKS):
        t = found["tally"][c]
        tested, x = n - t[UNTESTED], 0
        for s in COLOUR:
            w = t[s] / tested * 100
            ax.barh(i, w, left=x, color=COLOUR[s], height=0.6, edgecolor="white", linewidth=1.5, label=SAY[s] if i == 0 else None)
            if w >= 5:
                ax.text(x + w / 2, i, f"{w:.0f}%", ha="center", va="center", fontsize=9.5, fontweight="bold", color=INK if s in (ROUNDING, KNOWN) else "white")
            x += w
        ax.text(0, i + 0.42, f"{tested:,} tested, {t[OPEN] + t[HINT]:,} need a person", fontsize=8.5, color=SOFT, va="center")
    ax.set_yticks(range(len(CHECKS)), [SHORT[c] for c in CHECKS], color=INK, fontsize=10)
    ax.set_xlim(0, 100)
    ax.set_ylim(len(CHECKS) - 0.4, -0.5)
    ax.legend(loc="upper center", bbox_to_anchor=(0.36, 0.0), ncols=5, frameon=False, fontsize=9, labelcolor=INK, columnspacing=1.2, handlelength=1.2)
    _save(fig, out / "checks.png")

    fig, ax = _axes("Is the explanation real, or luck?", "Share of gaps closed by a known item, against the same search with another company's gap", 3.1, 0.3)
    for i, c in enumerate((FUNDING, CASH)):
        d = found["luck"][c]
        for j, (k, colour, say) in enumerate((("real_known", COLOUR[KNOWN], "its own gap"), ("luck_known", "#b9c4c0", "another company's gap"))):
            w, y = d[k] / d["tested"] * 100, i + (j - 0.5) * 0.36
            ax.barh(y, w, color=colour, height=0.32)
            ax.text(w + 1, y, f"{w:.0f}%, {say}", va="center", fontsize=9.5, color=INK)
    ax.set_yticks([0, 1], [SHORT[FUNDING], SHORT[CASH]], color=INK, fontsize=10)
    ax.set_xlim(0, 125)
    ax.set_ylim(1.55, -0.55)
    _save(fig, out / "luck.png")

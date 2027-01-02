"""The figures of the paper, drawn from result files only.

Every figure is a function from data to a matplotlib figure. ``save`` writes a PDF for the
paper and a PNG for the repository page, without dates, so that a second run gives the
same bytes. Text is never colored by data; names and values are printed next to the marks.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker
import matplotlib.transforms
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle

INK, SOFT, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
PALE_BLUE, PALE_ORANGE, PALE_GRAY = "#e6f1fd", "#fdeee6", "#f4f4f4"
RAMP = LinearSegmentedColormap.from_list("blue", ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd"])
WIDTH = 6.4  # Inches: the text width of the paper, so that font sizes are real.

STYLE: dict[str, Any] = {
    "font.family": "DejaVu Sans", "font.size": 7.5, "axes.titlesize": 8, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.labelsize": 7.5, "axes.labelcolor": SOFT, "axes.edgecolor": AXIS,
    "axes.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.6, "text.color": INK,
    "xtick.color": SOFT, "ytick.color": INK, "xtick.labelsize": 7, "ytick.labelsize": 7.5, "xtick.major.size": 0,
    "ytick.major.size": 0, "pdf.fonttype": 42, "svg.hashsalt": "swefork", "figure.dpi": 100,
    "text.hinting": "no_hinting",
}


def save(figure: Figure, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context(STYLE):  # The kind of font in the PDF is read only here.
        figure.savefig(folder / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None, "Producer": None})
        figure.savefig(folder / f"{name}.png", metadata={"Software": None}, dpi=220)
    plt.close(figure)


def _canvas(height: float, columns: int = 1, rows: int = 1, **kw: Any) -> tuple[Figure, Any]:
    with mpl.rc_context(STYLE):
        return plt.subplots(rows, columns, figsize=(WIDTH, height), layout="constrained", **kw)


# Results -----------------------------------------------------------------------------------

CAPABILITY_TITLES = {"fix": "Fix (turn 2)", "keep": "Keep (turn 3)", "reuse": "Reuse (turn 4)",
                     "adapt": "Adapt (turn 5)"}


def capabilities(rows: Sequence[tuple[str, Mapping[str, Any], str]]) -> Figure:
    """One panel per capability. Each row is (label, capabilities of a model, "main" or "side" or "all")."""
    with mpl.rc_context(STYLE):
        figure, panels = _canvas(0.62 + 0.21 * len(rows), 4, sharey=True)
        for axis, (name, title) in zip(panels, CAPABILITY_TITLES.items(), strict=True):
            for y, (_, table, kind) in enumerate(rows):
                row = table[name]
                if row["n"]:
                    _interval(axis, y, 100 * row["rate"], 100 * row["low"], 100 * row["high"], kind)
            axis.set(title=title, xlim=(-3, 103), xticks=[0, 50, 100], xticklabels=["0", "50", "100%"])
            axis.grid(axis="y", visible=False)
        _row_labels(panels[0], [label for label, _, _ in rows])
        return figure


def _interval(axis: Axes, y: float, value: float, low: float, high: float, kind: str) -> None:
    color = {"main": BLUE, "all": INK, "side": GRAY}[kind]
    axis.plot([low, high], [y, y], color=color, linewidth=1.5, solid_capstyle="round", zorder=2, clip_on=False)
    axis.plot([value], [y], marker="D" if kind == "all" else "o", markersize=5, color=color,
              markeredgecolor="white", markeredgewidth=0.8, zorder=3, clip_on=False)


def _row_labels(axis: Axes, labels: Sequence[str]) -> None:
    axis.set_yticks(range(len(labels)), labels)
    axis.set_ylim(len(labels) - 0.5, -0.5)


def forks(blocks: Sequence[tuple[str, Sequence[tuple[str, Mapping[str, Any], str]]]]) -> Figure:
    """A forest plot. Each block is a fork with rows (label, paired comparison, kind)."""
    with mpl.rc_context(STYLE):
        rows = sum(len(block) + 1.1 for _, block in blocks)
        figure, axis = _canvas(0.5 + 0.185 * rows)
        y, ticks, labels = 0.0, [], []
        at_the_edge = matplotlib.transforms.blended_transform_factory(figure.transFigure, axis.transData)
        for title, block in blocks:  # The long titles reach into the plot, so that the names take little room.
            axis.text(0.006, y, title, transform=at_the_edge, va="center", weight="bold",
                      bbox={"facecolor": "white", "edgecolor": "none", "pad": 1}).set_in_layout(False)
            y += 1
            for label, row, kind in block:
                ticks.append(y)
                labels.append(label)
                if row["pairs"]:
                    _interval(axis, y, 100 * row["lift"], 100 * row["low"], 100 * row["high"], kind)
                    note = f"{row['only_second']} gained, {row['only_first']} lost, of {row['pairs']}"
                else:
                    note = "no pairs"
                axis.text(1.01, y, note, transform=axis.get_yaxis_transform(), ha="left", va="center", color=SOFT,
                          fontsize=7)
                y += 1
            y += 0.1
        axis.axvline(0, color=SOFT, linewidth=0.8, zorder=1)
        axis.set_yticks(ticks, labels)
        axis.set_ylim(y - 0.4, -0.7)
        reach = max((100 * max(abs(row["low"]), abs(row["high"])) for _, block in blocks for _, row, _ in block
                     if row["pairs"]), default=10)
        axis.set_xlim(-reach * 1.06 - 1, reach * 1.06 + 1)
        axis.xaxis.set_major_formatter(lambda v, _: f"{v:+.0f}".replace("-", "\u2212") if round(v) else "0")
        axis.grid(axis="y", visible=False)
        axis.set_xlabel("Difference in percentage points (second branch minus first)")
        return figure


def pairs(rows: Sequence[str], blocks: Sequence[tuple[str, Mapping[tuple[str, int], tuple[bool, bool]]]],
          halves: tuple[str, str], colors: tuple[str, str]) -> Figure:
    """Every pair as a tile of two halves, one for each branch: blue if its outcome is good, and gray if not.

    Each block is a model. It maps (row, repetition) to the two outcomes, and its repetitions stand side by side.
    """
    light, gap, least = "#d4d4d4", 0.7, 2  # A block is at least this wide, so that the names have room.
    with mpl.rc_context(STYLE):
        figure, axis = _canvas(0.95 + 0.165 * len(rows))

        def tile(x: float, y: float, good: tuple[bool, bool]) -> None:
            for half, right in enumerate(good):
                axis.add_patch(Rectangle((x + 0.06 + 0.45 * half, y + 0.1), 0.43, 0.8, linewidth=0,
                                         facecolor=BLUE if right else light))

        left, ticks, labels = 0.0, [], []
        for name, found in blocks:
            repetitions = max([rep for _, rep in found], default=1)
            for (row, rep), good in found.items():
                tile(left + rep - 1, rows.index(row), good)
            ticks += [left + rep - 0.5 for rep in range(1, repetitions + 1)]
            labels += [str(rep) for rep in range(1, repetitions + 1)]
            axis.text(left + 0.06, -1.1, "\n".join(name.rsplit(" ", 1)), ha="left", va="bottom", weight="bold")
            left += max(repetitions, least) + gap
        wide = max(left - gap, 12)
        axis.set_xlim(0, wide)
        axis.set_ylim(len(rows), -3.2)
        axis.set_yticks([y + 0.5 for y in range(len(rows))], rows)
        axis.set_xticks([])
        for x, label in zip(ticks, labels, strict=True):
            axis.text(x, -0.45, label, ha="center", va="center", color=SOFT, fontsize=6.5)
        axis.grid(visible=False)
        axis.spines["bottom"].set_visible(False)
        keys = [Patch(facecolor=BLUE, label=colors[0]), Patch(facecolor=light, label=colors[1]),
                Patch(alpha=0, label=f"left half: {halves[0]}, right half: {halves[1]}")]
        figure.legend(handles=keys, loc="outside lower left", ncols=3, frameon=False, columnspacing=1.2,
                      handlelength=0.9, handleheight=0.9, handletextpad=0.5)
        return figure


def grader_errors(policies: Sequence[tuple[str, str]], graders: Sequence[tuple[str, str]],
                  table: Mapping[str, Any]) -> Figure:
    """Heatmap: in which share of turns does each grader judge a scripted agent wrongly?"""
    with mpl.rc_context(STYLE):
        figure, axis = _canvas(0.75 + 0.205 * len(policies))
        for y, (policy, _) in enumerate(policies):
            row = table["policies"][policy]
            for x, (grader, _) in enumerate(graders):
                accepted = row["accepted_by"][grader]["rate"]
                wrong = float(1 - accepted if row["correct"] else accepted)  # An int would be a color index.
                axis.add_patch(FancyBboxPatch((x + 0.02, y + 0.05), 0.96, 0.9, boxstyle="square,pad=0",
                                              facecolor=RAMP(wrong), edgecolor="none"))
                axis.text(x + 0.5, y + 0.52, f"{100 * wrong:.0f}%" if wrong else "\u2013", ha="center", va="center",
                          color="white" if wrong > 0.6 else INK if wrong else SOFT)
        axis.set_xlim(0, len(graders))
        axis.set_ylim(len(policies), 0)
        axis.set_xticks([x + 0.5 for x in range(len(graders))], [label for _, label in graders])
        axis.xaxis.tick_top()
        axis.tick_params(axis="x", colors=INK, labelsize=7.5)
        axis.set_yticks([y + 0.5 for y in range(len(policies))], [label for _, label in policies])
        axis.grid(visible=False)
        axis.spines["bottom"].set_visible(False)
        return figure


def funnel(panels: Sequence[tuple[str, Sequence[tuple[str, int]]]]) -> Figure:
    """What is left after each filter. Dots on a log axis, because bars would have no honest baseline there."""
    sizes = [len(rows) for _, rows in panels]
    most = max(count for _, rows in panels for _, count in rows)
    with mpl.rc_context(STYLE):
        figure, grid = plt.subplots(len(panels), 1, figsize=(WIDTH, 0.45 + 0.28 * len(panels) + 0.2 * sum(sizes)),
                                    layout="constrained", sharex=True, squeeze=False, height_ratios=sizes)
        for axis, (title, rows) in zip(grid[:, 0], panels, strict=True):
            left = [count for _, count in rows]
            places = range(len(rows))
            shown = [max(count, 0.7) for count in left]
            axis.plot(shown, places, color=BLUE, linewidth=1, alpha=0.45, zorder=2)
            axis.scatter(shown, places, s=42, color=BLUE, edgecolors="white", linewidths=1.2, zorder=3)
            for y, count in enumerate(left):
                lost = f"\u2212{left[y - 1] - count:,}" if y and left[y - 1] != count else ""
                lower = -4 if y and left[y - 1] > 3 * count else 0  # Out of the way of the line that comes from there.
                axis.annotate(f"{count:,}", (shown[y], y), (7, lower), textcoords="offset points", va="center")
                axis.text(1.0, y, lost, transform=axis.get_yaxis_transform(), ha="right", va="center", color=SOFT,
                          fontsize=7)
            axis.set(title=title, xscale="log", xlim=(0.5, most * 150))  # Room for two columns of numbers.
            axis.grid(axis="y", visible=False)
            _row_labels(axis, [label for label, _ in rows])
        axis.xaxis.set_major_locator(mpl.ticker.FixedLocator([10**n for n in range(len(str(3 * most)))]))
        axis.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
        axis.xaxis.set_minor_locator(mpl.ticker.NullLocator())
        axis.set_xlabel("Conversations left (log scale); in gray: removed by this filter")
        return figure


def effort(points: Sequence[tuple[str, Mapping[str, float], Mapping[str, float | None]]],
           measures: Sequence[tuple[str, str]]) -> Figure:
    """Turn 4 without new faults, against what it takes. Each point is (label, share, values by measure).

    An upright line is the interval of a share. Another line joins the models that no other one beats in both
    directions.
    """
    with mpl.rc_context(STYLE):
        figure, grid = _canvas(4.1, 2, rows=2, sharey=True)
        for left in grid[:, 0]:
            left.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
            left.set_ylabel("Turn 4: nothing new is wrong")
        panels = list(grid.flat)
        names = []
        for axis, (name, title) in zip(panels, measures, strict=True):
            chosen = [(label, x, *(100 * share[end] for end in ("rate", "low", "high")))
                      for label, share, values in points if (x := values[name])]
            axis.set_xscale("log")
            low, high = min(x for _, x, *_ in chosen), max(x for _, x, *_ in chosen)
            reach = max((high / low) ** 0.3, 1.6)
            axis.set(title=title, xlim=(low / reach, high * reach), ylim=(-4, 104))
            ranked = sorted((x, -y) for _, x, y, *_ in chosen)  # Cheap first, then good first.
            best = [(x, -y) for i, (x, y) in enumerate(ranked) if all(y < other for _, other in ranked[:i])]
            axis.plot(*zip(*best, strict=True), color=GRAY, linewidth=1, zorder=2)
            for _, x, y, worst, most in chosen:
                axis.plot([x, x], [worst, most], color=BLUE, linewidth=1, alpha=0.45, zorder=1, solid_capstyle="butt")
                axis.scatter([x], [y], s=46, color=BLUE, edgecolors="white", linewidths=1.2, zorder=3)
            _log_ticks(axis.xaxis, *axis.get_xlim())
            names.append((chosen, best))
        for axis, (chosen, line) in zip(panels, names, strict=True):  # Last, because everything else moves the panels.
            _name_points(figure, axis, chosen, line)
        return figure


def _log_ticks(axis: Any, low: float, high: float) -> None:
    """The fewest round numbers that still give three labels, if there are as many between the limits."""
    powers = [10.0 ** n for n in range(math.floor(math.log10(low)), math.ceil(math.log10(high)) + 1)]
    for steps in ((1,), (1, 2, 5), (1, 1.5, 2, 3, 5, 7)):
        ticks = [step * power for power in powers for step in steps if low <= step * power <= high]
        if len(ticks) >= 3:
            break
    axis.set_major_locator(mpl.ticker.FixedLocator(ticks))
    axis.set_major_formatter(lambda v, _: f"{v:,.0f}" if v >= 1 else f"{v:g}")
    axis.set_minor_locator(mpl.ticker.NullLocator())


def _name_points(figure: Figure, axis: Axes, points: Sequence[tuple[str, float, float, float, float]],
                 line: Sequence[tuple[float, float]]) -> None:
    """Write each name next to its point, at the first place where it covers no point, no name and no line.

    A point is (name, x, y, and the two ends of its upright line)."""
    figure.canvas.draw()
    corners = [axis.transData.transform(point) for point in line]
    along = [a + (b - a) * part / 20 for a, b in itertools.pairwise(corners) for part in range(1, 20)]
    taken = [mpl.transforms.Bbox.from_bounds(px - 5, py - 5, 10, 10)
             for px, py in (axis.transData.transform((x, y)) for _, x, y, *_ in points)]
    for _, x, _, *ends in points:
        (px, bottom), (_, top) = (axis.transData.transform((x, end)) for end in ends)
        taken.append(mpl.transforms.Bbox.from_extents(px - 1, bottom, px + 1, top))
    taken += [mpl.transforms.Bbox.from_bounds(px - 1, py - 1, 2, 2) for px, py in along]
    frame = axis.get_window_extent()
    spots = [(7, 0, "left", "center"), (-7, 0, "right", "center"), (0, 7, "center", "bottom"),
             (0, -7, "center", "top"), (6, 7, "left", "bottom"), (6, -7, "left", "top"), (-6, 7, "right", "bottom"),
             (-6, -7, "right", "top")]
    for label, x, y, *_ in sorted(points, key=lambda p: p[2]):
        best = None
        for dx, dy, ha, va in spots:
            text = axis.annotate(label, (x, y), (dx, dy), textcoords="offset points", ha=ha, va=va, fontsize=6.8)
            box = text.get_window_extent(figure.canvas.get_renderer())
            clash = sum(box.overlaps(other) for other in taken) + 2 * (box.x0 < frame.x0 or box.x1 > frame.x1)
            if best is None or clash < best[0]:
                if best:
                    best[1].remove()
                best = (clash, text, box)
            else:
                text.remove()
            if clash == 0:
                break
        assert best is not None
        taken.append(best[2])


def scaling(panels: Sequence[tuple[str, Sequence[tuple[str, Sequence[tuple[float, float]], bool]]]]) -> Figure:
    """Projections over the number of families. Each panel has (title, lines); a line is (name, points, solid)."""
    with mpl.rc_context(STYLE):
        figure, axes = _canvas(2.3, len(panels))
        for axis, (title, lines) in zip(axes, panels, strict=True):
            ends = sorted(points[-1][1] for _, points, _ in lines)
            for name, points, solid in lines:
                xs, ys = zip(*points, strict=True)
                axis.plot(xs, ys, color=BLUE if solid else GRAY, linewidth=1.8, marker="o", markersize=4.5,
                          markeredgecolor="white", markeredgewidth=0.8, solid_capstyle="round", zorder=2 + solid)
                # Lines that end close together get their names further apart.
                place = (ends.index(ys[-1]) - (len(ends) - 1) / 2) * 7
                axis.annotate(name, (xs[-1], ys[-1]), (6, place), textcoords="offset points", va="center", fontsize=6.8,
                              bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5})
            axis.set(title=title, xscale="log", yscale="log")
            axis.set_xlim(70, 10_000 * (2.2 if all(not name for name, *_ in lines) else 14))
            axis.set_ymargin(0.1)  # Room for a name at the end of the upper line.
            axis.set_xticks([100, 1000, 10_000], ["100", "1,000", "10,000"])
            axis.xaxis.set_minor_locator(mpl.ticker.NullLocator())
            _log_ticks(axis.yaxis, *axis.get_ylim())
            axis.tick_params(axis="y", colors=SOFT, labelsize=7)
            axis.set_xlabel("Task families")
        return figure


# Schematic drawings ------------------------------------------------------------------------


def _drawing(height: float) -> tuple[Figure, Axes]:
    """A plain sheet whose units are inches."""
    figure = plt.figure(figsize=(WIDTH, height))
    axis = figure.add_axes((0, 0, 1, 1))
    axis.set(xlim=(0, WIDTH), ylim=(0, height))
    axis.axis("off")
    return figure, axis


def _box(axis: Axes, x: float, y: float, width: float, height: float, title: str, text: str = "", *,
         face: str = PALE_GRAY, size: float = 6.8) -> None:
    """A card with its lower left corner at (x, y)."""
    axis.add_patch(FancyBboxPatch((x, y), width, height, boxstyle="round,pad=0,rounding_size=0.05", facecolor=face,
                                  edgecolor="none", zorder=1))
    axis.text(x + 0.08, y + height - 0.075, title, ha="left", va="top", weight="bold", fontsize=size, zorder=2)
    if text:
        axis.text(x + 0.08, y + height - 0.215, text, ha="left", va="top", fontsize=size, linespacing=1.3, zorder=2)


def _measured(axis: Axes, x: float, y: float, name: str, question: str) -> None:
    """A line at the foot of a card: what this turn measures."""
    bold = axis.text(x + 0.08, y + 0.07, name, weight="bold", fontsize=6.8, zorder=2)
    end = bold.get_window_extent().transformed(axis.transData.inverted()).x1
    axis.text(end + 0.05, y + 0.07, question, fontsize=6.8, color=SOFT, zorder=2)


def _arrow(axis: Axes, start: tuple[float, float], end: tuple[float, float], label: str = "", *,
           at: tuple[float, float] | None = None, align: str = "center") -> None:
    axis.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=7, linewidth=1, color=SOFT, shrinkA=0,
                                   shrinkB=0, zorder=3))
    if label and at:
        axis.text(*at, label, ha=align, va="center", fontsize=6.5, color=SOFT, linespacing=1.25)


def episode(past: Sequence[tuple[str, str]], branches: Sequence[tuple[str, Sequence[tuple[str, str]]]],
            measured: Mapping[str, tuple[str, str]], note: str) -> Figure:
    """The tree of one task: shared turns on the left, pairs of branches on the right.

    ``past`` has (title, words of the user). ``branches`` has (name of the fork, two cards). ``measured`` has the
    capability and its question for some titles. ``note`` stands below.
    """
    with mpl.rc_context(STYLE):
        row, gap, foot = 0.94, 0.08, 0.38
        height = len(branches) * (row + 0.2) + (len(branches) - 1) * gap + 0.28 + foot
        figure, axis = _drawing(height)
        top = height - 0.2
        axis.text(0.02, height - 0.09, "One shared past, saved after turn 3", weight="bold", fontsize=7.5, va="center")
        axis.text(2.56, height - 0.09, "Branches from the saved state, compared in pairs", weight="bold", fontsize=7.5,
                  va="center")
        card = (top - 0.02 - 2 * 0.17) / 3
        axis.text(2.56, foot - 0.1, note, fontsize=6.8, color=SOFT, va="top", linespacing=1.3)
        for i, (title, words) in enumerate(past):
            y = top - card - i * (card + 0.17)
            _box(axis, 0.02, y, 2.08, card, title, words)
            if title in measured:
                _measured(axis, 0.02, y, *measured[title])
            if i:
                _arrow(axis, (1.06, y + card + 0.16), (1.06, y + card + 0.01))
        trunk = 2.34
        middles = []
        for i, (name, cards) in enumerate(branches):
            y = top - 0.2 - row - i * (row + 0.2 + gap)
            axis.text(2.56, y + row + 0.085, name, fontsize=6.8, color=SOFT, va="center")
            for side, (title, words) in enumerate(cards):
                _box(axis, 2.56 + side * 1.94, y, 1.88, row, title, words, face=PALE_ORANGE if side else PALE_BLUE)
                if title in measured:
                    _measured(axis, 2.56 + side * 1.94, y, *measured[title])
            middles.append(y + row / 2)
        last = top - card - 2 * (card + 0.17) + card / 2
        axis.plot([2.1, trunk], [last, last], color=SOFT, linewidth=1)
        axis.plot([trunk, trunk], [min(middles[-1], last), middles[0]], color=SOFT, linewidth=1)
        for y in middles:
            _arrow(axis, (trunk, y), (2.55, y))
        axis.plot([trunk], [last], marker="D", markersize=7, color=INK, markeredgecolor="white", markeredgewidth=1.2)
        return figure


def architecture() -> Figure:
    """Who can see what. Arrows are the only ways in which information moves."""
    with mpl.rc_context(STYLE):
        figure, axis = _drawing(3.05)
        width, top, tall = 1.72, 2.98, 1.42
        left, middle, right = 0.02, 2.34, 4.66
        for x, face, title in ((left, PALE_ORANGE, "User"), (middle, PALE_GRAY, "Agent"),
                               (right, PALE_BLUE, "Verifier")):
            axis.add_patch(FancyBboxPatch((x, top - tall), width, tall, boxstyle="round,pad=0,rounding_size=0.05",
                                          facecolor=face, edgecolor="none", zorder=0))
            axis.text(x + 0.08, top - 0.1, title, weight="bold", fontsize=7.8, va="center")
        for x, text in (
                (left, "Fixed script, no model\n\nTries the result out with\nsample data, like a user\n\n"
                       "Has no access to hidden\nchecks or grades"),
                (middle, "One container per turn:\nno network, no root rights\n\nRepository with one commit\n"
                         "and the user\u2019s open changes\n\nSix tools"),
                (right, "One throw-away container\nper probe, which returns\nobservations only\n\n"
                        "The list of expected values\nand the grader stay\non the host")):
            axis.text(x + 0.08, top - 0.24, text, fontsize=6.7, va="top", linespacing=1.3)
        between = (left + width + middle) / 2
        _arrow(axis, (left + width + 0.03, top - 0.42), (middle - 0.03, top - 0.42), "requests",
               at=(between, top - 0.31))
        _arrow(axis, (middle - 0.03, top - 0.86), (left + width + 0.03, top - 0.86), "questions,\nsubmission",
               at=(between, top - 0.7))
        between = (middle + width + right) / 2
        _arrow(axis, (middle + width + 0.03, top - 0.86), (right - 0.03, top - 0.86), "cleaned\ncopy of\nthe files",
               at=(between, top - 0.62))
        base, high = 0.78, 0.46
        _box(axis, left, base, 6.36, high, "Requirement ledger (events are added, never changed)",
             "Which rule holds where, since when, and whether it was said. Known rules must hold, and replaced "
             "behavior must be gone.")
        _arrow(axis, (left + 0.86, top - tall - 0.02), (left + 0.86, base + high + 0.02), "what was said",
               at=(left + 0.94, 1.4), align="left")
        _arrow(axis, (right + 0.86, base + high + 0.02), (right + 0.86, top - tall - 0.02), "what to grade",
               at=(right + 0.94, 1.4), align="left")
        _box(axis, left, 0.06, 6.36, high, "Saved states (named by their content)",
             "After every turn we save all files, the conversation, the ledger and the state of the user. Every branch "
             "starts from an exact copy.")
        return figure

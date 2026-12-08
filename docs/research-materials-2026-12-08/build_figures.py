"""Build reusable static research figures from the material pack's results.

Run with Python and matplotlib from any directory. No network or model calls.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
CONTROL = "#8a98a7"
LEARNED = "#276b96"
DIAGNOSTIC = "#d69b3b"
TEXT = "#172c42"


def load_rows() -> list[dict[str, str]]:
    with (ROOT / "results.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


ROWS = load_rows()


def select(study: str) -> list[dict[str, str]]:
    return [row for row in ROWS if row["study"] == study]


def configure_axis(axis: plt.Axes, maximum: int = 100) -> None:
    axis.set_xlim(0, maximum + maximum * 0.15)
    axis.set_xticks([0, 20, 40, 60, 77] if maximum == 77
                   else np.linspace(0, maximum, 5))
    axis.grid(axis="x", color="#e3e8ec", linewidth=0.8)
    axis.set_axisbelow(True)
    for spine in axis.spines.values():
        spine.set_visible(False)
    axis.tick_params(axis="both", length=0, labelcolor=TEXT, pad=7)


def bars(axis: plt.Axes, rows: list[dict[str, str]], labels: list[str],
         title: str, percent: bool = False) -> None:
    total = int(rows[0]["episodes"])
    values = [float(row["rate_percent"]) if percent else int(row["successes"])
              for row in rows]
    colors = [CONTROL] + [LEARNED] * (len(rows) - 1)
    y = np.arange(len(rows))
    axis.barh(y, values, color=colors, height=0.52)
    axis.set_yticks(y, labels)
    axis.invert_yaxis()
    configure_axis(axis, 100 if percent or total == 100 else total)
    for position, value, row in zip(y, values, rows):
        suffix = f"{int(row['successes'])}/{total}"
        axis.text(value + (2 if total >= 64 else 0.4), position,
                  suffix, va="center", color=TEXT, fontsize=12)
    axis.set_title(title, loc="left", pad=18, fontweight="semibold")
    axis.set_xlabel("Machine-contract success (%)" if percent
                    else f"Official successes (out of {total})", labelpad=13)


def save(figure: plt.Figure, name: str, note: str) -> None:
    figure.text(0.02, 0.025, note, ha="left", va="bottom", fontsize=10.5,
                color="#425468", linespacing=1.5)
    figure.savefig(FIGURES / f"{name}.png", dpi=220, facecolor="white")
    figure.savefig(FIGURES / f"{name}.svg", facecolor="white")
    plt.close(figure)


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12,
                         "axes.titlesize": 14, "axes.labelsize": 11,
                         "text.color": TEXT, "axes.labelcolor": TEXT,
                         "svg.fonttype": "none"})

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    fig.subplots_adjust(left=0.18, right=0.96, top=0.83, bottom=0.24, wspace=0.80)
    fig.suptitle("AppWorld Trace2Skill: refinement gains were not consistent",
                 x=0.02, ha="left", fontsize=17, fontweight="semibold")
    bars(axes[0], select("appworld-t2s-deepseek"),
         ["No skill", "Handwritten seed", "Refined skill"], "DeepSeek")
    bars(axes[1], select("appworld-t2s-qwen"),
         ["Handwritten seed", "Refined skill"], "Qwen4-35B-A3B")
    save(fig, "appworld-trace2skill",
         "100 matched tasks per arm; one execution per task. Refinement-only differences: DeepSeek +3 pp [−4, +10]; Qwen −3 pp [−8, +2].\n"
         "Intervals resample scenarios, not repeated model executions. No Qwen no-skill control. Sources S06–S08; results.csv.")

    sbs = select("sbs-machine-first")
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.5))
    fig.subplots_adjust(left=0.15, right=0.97, top=0.83, bottom=0.24, wspace=1.25)
    fig.suptitle("SBS: learned skills improved the checked analytical contract",
                 x=0.02, ha="left", fontsize=17, fontweight="semibold")
    bars(axes[0], sbs[:3], ["Unchanged", "One-repair A", "One-repair B"],
         "Interface-only starting skill", percent=True)
    bars(axes[1], sbs[3:], ["Unchanged", "Six-repair A", "Six-repair B"],
         "Vetted starting skill", percent=True)
    save(fig, "sbs-machine-first",
         "64 episodes per package, clustered within 16 final worlds. Starting skill and repair depth differ across panels.\n"
         "Two full interface acquisitions produced no candidate. Narrative review pending; no winner selected. Source S03; results.csv.")

    official = select("appworld-skillx-rerun")
    diagnostic = select("appworld-skillx-rerun-diagnostic")
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.5))
    fig.subplots_adjust(left=0.13, right=0.98, top=0.79, bottom=0.24, wspace=0.60)
    fig.suptitle("SkillX rerun: final submission explains much of the score gap",
                 x=0.02, ha="left", fontsize=17, fontweight="semibold")
    bars(axes[0], official, ["A: no skills", "B: epoch 1", "C: epoch 2"],
         "Official task success")
    axis = axes[1]
    y = np.arange(3)
    for offset, rows, color, label in [(-0.17, official, LEARNED, "Official pass"),
                                       (0.17, diagnostic, DIAGNOSTIC, "All non-answer checks pass")]:
        values = [int(row["successes"]) for row in rows]
        axis.barh(y + offset, values, height=0.28, color=color, label=label)
        for position, value in zip(y + offset, values):
            axis.text(value + 1.5, position, str(value), va="center", fontsize=11)
    axis.set_yticks(y, ["A", "B", "C"])
    axis.invert_yaxis()
    configure_axis(axis)
    axis.set_xlabel("Tasks out of 100", labelpad=13)
    axis.set_title("Submission diagnostic", loc="left", pad=18, fontweight="semibold")
    axis.legend(loc="lower left", bbox_to_anchor=(-0.05, 1.12), frameon=False,
                fontsize=10)
    save(fig, "appworld-skillx",
         "All 300 rerun episodes scored. B−A: −6 pp [−18, +6]; C−B: +9 pp [−3, +21]. One execution per task.\n"
         "Non-answer checks are a diagnostic, not task success. C−B's net official gain was answer-only flips. Source S10; results.csv.")

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    fig.subplots_adjust(left=0.15, right=0.97, top=0.83, bottom=0.25, wspace=0.70)
    fig.suptitle("SkillX pilot and rerun are separate matched comparisons",
                 x=0.02, ha="left", fontsize=17, fontweight="semibold")
    bars(axes[0], select("appworld-skillx-pilot"),
         ["No skills", "Initial library", "Updated library"], "7 December pilot")
    bars(axes[1], official, ["No skills", "Epoch 1", "Epoch 2"], "8 December rerun")
    save(fig, "skillx-pilot-versus-rerun",
         "100 tasks per arm; one execution each. All reported paired intervals in both collections include zero.\n"
         "Harness and library setup changed across studies; these panels are not an iteration curve. Sources S09–S11; results.csv.")

    fig, axes = plt.subplots(1, 2, figsize=(14.2, 6.0))
    fig.subplots_adjust(left=0.19, right=0.96, top=0.84, bottom=0.21, wspace=0.95)
    fig.suptitle("Text-to-SQL: richer reflection did not beat the reference",
                 x=0.02, ha="left", fontsize=17, fontweight="semibold")
    current = [row for row in select("sql-current-failure-reflection")
               if row["arm"] != "Baseline B"]
    bars(axes[0], current, ["Baseline A", "M0: single call", "M3: MapReduce", "M3r: refined"],
         "Current-failure reflection")
    bars(axes[1], select("sql-historical-evidence"),
         ["v2 incumbent", "H0: current", "H1: + regressions", "H2: + recoveries", "H3: full history"],
         "Historical-evidence study")
    for axis in axes:
        axis.set_xlabel("Execution matches (out of 77)", labelpad=13)
    save(fig, "sql-reflection",
         "Closed-corpus optimization on 77 questions from one database. Panels have different incumbents and are not a single trajectory.\n"
         "M0 remains the reflection default; M3r is negative; Phase 3 prospective confirmation is pending. Sources Q00–Q04; results.csv.")

    print("Built five figures in PNG and editable-text SVG formats.")


if __name__ == "__main__":
    main()

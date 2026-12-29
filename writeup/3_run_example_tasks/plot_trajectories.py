"""Problem 7 figures. Run from the repo root:

    uv run python writeup/3_run_example_tasks/plot_trajectories.py
"""

import json
import re
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = Path(__file__).parent
JOBS = {
    "HumanEval": "humaneval-agent",
    "SWE-bench": "swebench-django-11099",
    "Terminal-Bench": "terminal-bench-model-extraction",
}
SUBMIT = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"

# Steps that exited 0 but returned a wrong result (labelled by hand).
WRONG_RESULT = {"Terminal-Bench": {17, 19, 30, 32}}

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
BLUE, AQUA, YELLOW, GRAY = "#2a78d6", "#1baf7a", "#eda100", "#b4b2ab"
OK, RED, AMBER = "#d6d5d0", "#d03b3b", "#fab219"

plt.rcParams.update(
    {
        "figure.facecolor": "#fcfcfb",
        "axes.facecolor": "#fcfcfb",
        "savefig.facecolor": "#fcfcfb",
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "font.size": 10,
    }
)


def load(job):
    """One record per bash call: (step id, command, exit code)."""
    path = next((HERE / "artifacts" / job).glob("*/agent/trajectory.json"))
    records = []
    for step in json.loads(path.read_text())["steps"]:
        for call in step.get("tool_calls") or []:
            result = json.loads(step["observation"]["results"][0]["content"])
            records.append(
                (step["step_id"], call["arguments"]["command"].strip(), result["returncode"])
            )
    return records


def program(command):
    """The first program of a call, skipping `cd x &&` and `VAR=x` prefixes."""
    command = re.sub(r"^cd \S+ && ", "", command)
    command = re.sub(r"^(\w+=\S+ )+", "", command)
    name = command.split()[0].rsplit("/", 1)[-1]
    if name.startswith("python"):
        return "python"
    return "runtests.py" if name == "runtests.py" else name


def activity(command):
    if SUBMIT in command:
        return "Submit / clean up"
    if command.startswith("rm "):
        return "Submit / clean up"
    # Writing a file: a heredoc redirect, or Python opening a file for writing.
    if command.startswith("cat <<") or re.search(r"open\([^)]*, *['\"]w['\"]\)|\.write\(", command):
        return "Edit files"
    if program(command) in {"python", "runtests.py"} and "--version" not in command:
        return "Run code / test"
    return "Inspect / search"


def clean(ax):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)


def command_usage(data):
    totals = Counter(program(c) for recs in data.values() for _, c, _ in recs)
    names = [n for n, count in totals.most_common() if count > 1]
    labels = names + ["other"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 5), sharey=True, sharex=True)
    for ax, (task, recs) in zip(axes, data.items()):
        counts = Counter(program(c) for _, c, _ in recs)
        values = [counts[n] for n in names]
        values.append(sum(v for n, v in counts.items() if n not in names))
        bars = ax.barh(labels, values, color=BLUE, height=0.65)
        ax.bar_label(bars, labels=[str(v) if v else "" for v in values], padding=3, color=INK)
        ax.set_title(f"{task} ({len(recs)} calls)", fontsize=11)
        ax.set_xticks([])
        clean(ax)
    axes[0].invert_yaxis()
    fig.suptitle("Bash calls by program (first program of each call)", fontsize=13)
    fig.tight_layout()
    fig.savefig(HERE / "bash-command-usage.png", dpi=180)


def effort(data):
    kinds = {"Inspect / search": BLUE, "Run code / test": AQUA, "Edit files": YELLOW,
             "Submit / clean up": GRAY}
    fig, ax = plt.subplots(figsize=(11, 3.8))
    for y, (task, recs) in enumerate(data.items()):
        counts = Counter(activity(c) for _, c, _ in recs)
        left = 0.0
        for kind, color in kinds.items():
            share = 100 * counts[kind] / len(recs)
            ax.barh(y, share, left=left, color=color, height=0.6, edgecolor="#fcfcfb", linewidth=2)
            if share >= 6:
                ax.text(left + share / 2, y, f"{share:.0f}% ({counts[kind]})",
                        ha="center", va="center", fontsize=9, color=INK)
            left += share
    ax.set_yticks(range(len(data)), [f"{t} ({len(r)} calls)" for t, r in data.items()])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of bash calls (%)")
    clean(ax)
    ax.legend(handles=[Patch(color=c, label=k) for k, c in kinds.items()], ncol=4,
              loc="lower center", bbox_to_anchor=(0.45, 1.0), frameon=False)
    fig.suptitle("Effort by activity", fontsize=13)
    fig.tight_layout()
    fig.savefig(HERE / "effort-distribution.png", dpi=180)


def failure_recovery(data):
    last = max(step for recs in data.values() for step, _, _ in recs)
    fig, ax = plt.subplots(figsize=(13, 3.8))
    for y, (task, recs) in enumerate(data.items()):
        for step, command, code in recs:
            color, mark = OK, ""
            if code != 0 and SUBMIT not in command:
                color, mark = RED, "E"
            elif step in WRONG_RESULT.get(task, ()):
                color, mark = AMBER, "W"
            ax.barh(y, 0.85, left=step - 0.425, height=0.55, color=color)
            if mark:
                ax.text(step, y, mark, ha="center", va="center", fontsize=8, fontweight="bold",
                        color="white" if mark == "E" else INK)
                ax.text(step, y - 0.42, str(step), ha="center", va="center", fontsize=8, color=MUTED)
    ax.set_yticks(range(len(data)), list(data))
    ax.set_ylim(len(data) - 0.5, -0.7)
    ax.set_xlim(2, last + 1)
    ax.set_xlabel("Trajectory step")
    ax.xaxis.grid(False)
    clean(ax)
    ax.legend(handles=[Patch(color=OK, label="Exit code 0 (or final submit)"),
                       Patch(color=RED, label="E: non-zero exit or timeout"),
                       Patch(color=AMBER, label="W: exit 0, wrong result (hand-labelled)")],
              ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    fig.suptitle("Where commands failed, and what followed", fontsize=13)
    fig.tight_layout()
    fig.savefig(HERE / "failure-recovery.png", dpi=180)


if __name__ == "__main__":
    data = {task: load(job) for task, job in JOBS.items()}
    command_usage(data)
    effort(data)
    failure_recovery(data)
    for task, recs in data.items():
        print(task, len(recs))
        print("  programs:", dict(Counter(program(c) for _, c, _ in recs).most_common()))
        print("  activity:", dict(Counter(activity(c) for _, c, _ in recs)))
        print("  non-zero:", [s for s, c, code in recs if code != 0 and SUBMIT not in c])

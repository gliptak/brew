#!/usr/bin/env python3

import json
import statistics
import sys
from pathlib import Path


def load_samples(path):
    report = json.loads(path.read_text())
    if report["schema_version"] != 1 or report["runs"] != 1:
        raise ValueError(f"Unexpected benchmark report format: {path}")
    samples = {}
    for sample in report["samples"]:
        key = (sample["operation"], sample["workload"], sample["batch_size"])
        if key in samples:
            raise ValueError(f"Duplicate workload in {path}: {key}")
        samples[key] = {
            "wall": sample["wall_time_seconds"],
            **{name: value / 1_000_000 for name, value in sample["phase_totals_microseconds"].items()},
        }
    if not samples:
        raise ValueError(f"No benchmark samples in {path}")
    return report["formulae"], samples


def render(directory, platform):
    pairs = []
    formulae = None
    expected_keys = None
    for number in range(1, 4):
        pair = []
        for revision in ("base", "head"):
            current_formulae, samples = load_samples(directory / str(number) / revision / "benchmark/results.json")
            if formulae is None:
                formulae = current_formulae
                expected_keys = samples.keys()
            if current_formulae != formulae or samples.keys() != expected_keys:
                raise ValueError("Formulae or workloads differ between benchmark runs")
            if pairs and any(samples[key].keys() != pairs[0][0][key].keys() for key in samples):
                raise ValueError("Metrics differ between benchmark runs")
            if pair and any(samples[key].keys() != pair[0][key].keys() for key in samples):
                raise ValueError("Metrics differ between benchmark runs")
            pair.append(samples)
        pairs.append(pair)

    rows = []
    chart = []
    for key in pairs[0][0]:
        for metric in pairs[0][0][key]:
            base = [pair[0][key][metric] for pair in pairs]
            head = [pair[1][key][metric] for pair in pairs]
            if not any(base + head) and metric != "wall":
                continue
            operation, workload, batch = key
            label = f"{operation} {workload.replace('_', ' ')} ({batch})"
            if any(value == 0 for value in base):
                change = "N/A (zero base)"
                if metric == "wall":
                    chart.append((label, None))
            else:
                changes = [(after / before - 1) * 100 for before, after in zip(base, head)]
                median = statistics.median(changes)
                change = f"{median:+.1f}% ({min(changes):+.1f}% to {max(changes):+.1f}%)"
                if metric == "wall":
                    chart.append((label, median))
            rows.append(
                f"| {label} / {metric} | {change} | "
                f"{statistics.median(base) * 1000:.1f} | {statistics.median(head) * 1000:.1f} |"
            )

    label_width = max(len(label) for label, _ in chart) if chart else 0
    bars = []
    for label, median in chart:
        width = min(round(abs(median) / 5), 10) if median is not None else 0
        left = "-" * width if median is not None and median < 0 else ""
        right = "+" * width if median is not None and median > 0 else ""
        value = f"{median:+.1f}%" if median is not None else "N/A (zero base)"
        bars.append(f"{label:<{label_width}} {left:>10}|{right:<10} {value}")

    lines = [
        f"### {platform}",
        "",
        "Three interleaved base/PR pairs; times are medians in milliseconds. "
        "Changes are the median and range of paired percentages. "
        "This is advisory; the range is not a confidence interval.",
        "",
        "**Wall-time changes** (each mark is approximately 5 percentage points; "
        "bars are capped at 50%. Negative is faster, positive is slower.)",
        "",
        "```text",
        *bars,
        "```",
        "",
        "<details>",
        "<summary>Phase and wall-time comparison</summary>",
        "",
        "| Workload / metric | Paired change (range) | Base ms | PR ms |",
        "| --- | ---: | ---: | ---: |",
        *rows,
        "",
        "</details>",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(render(Path(sys.argv[1]), sys.argv[2]), end="")

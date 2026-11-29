"""Produce event-time charts and descriptive contrasts from the county panel."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from build_panel import CAUSES
from did_regression import estimates, fitted_lines
from select_controls import choose_controls, rank_candidates
from summarize_policy_trends import OUTCOMES, POLICY_YEARS, summarize

NAMES = {"12": "Florida", "53": "Washington"}
# Regional comparison groups used in the first draft, kept as a sensitivity check.
REGIONAL = {"12": ("01", "37", "45"), "53": ("06", "08", "41")}
HORIZONS = (2, 3)
LABELS = ("Retail shipments\n(MME mg per resident)",
          "Reported unintentional overdose deaths\n(per 100,000 residents)")
COLORS = {"treated": "#126782", "control": "#a64629"}


def decorate(ax, title, ylabel):
    ax.axvline(0, color="#54585f", lw=1, linestyle="--")
    ax.set(title=title, xlabel="Years from policy change", ylabel=ylabel)
    ax.grid(axis="y", alpha=.2)
    ax.spines[["top", "right"]].set_visible(False)


def draw_trends(tables, lines, cases, output, comparative):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    for row, (state, (name, _, controls)) in enumerate(cases.items()):
        for col, (outcome, ylabel) in enumerate(zip(OUTCOMES, LABELS)):
            ax = axes[row, col]
            means = tables[state].loc[lambda x: x.outcome.eq(outcome)]
            fits = lines[state, outcome]
            groups = ("treated", "control") if comparative else ("treated",)
            for group in groups:
                label = name if group == "treated" else controls
                points = means[means.group.eq(group)]
                ax.scatter(points.event_year, points["mean"].astype(float), s=14,
                           color=COLORS[group], alpha=.55, zorder=3)
                for _, seg in fits[fits.group.eq(group)].groupby("post"):
                    seg = seg.sort_values("event_year")
                    ax.plot(seg.event_year, seg.fit, color=COLORS[group], lw=2, label=label)
                    ax.fill_between(seg.event_year, seg.lower, seg.upper, color=COLORS[group], alpha=.18)
                    label = None
            decorate(ax, f"{name} ({POLICY_YEARS[state]})", ylabel)
            ax.legend(frameon=False, fontsize=8)
    title = ("Difference-in-differences: treated and comparison counties" if comparative
             else "Pre/post: treated counties")
    fig.suptitle(f"{title}\nLines: OLS fit before and after the policy; shading: 95% CI "
                 "(county-clustered); dots: yearly county means")
    fig.savefig(output, dpi=160)
    plt.close(fig)


def balanced_mortality(panel, state, controls):
    sample = panel[panel.state_fips.isin((state, *controls))].copy()
    consistently_observed = sample.groupby("county_fips")["unintentional"].transform("count").eq(10)
    sample = sample[consistently_observed].copy()
    sample["group"] = sample.state_fips.where(sample.state_fips.eq(state), "control")
    sample["group"] = sample["group"].replace(state, "treated")
    # For this consistently observed cohort, bound each withheld non-D1
    # category under the course data's count-suppression rule of 0 to 9.
    observed = sample[CAUSES]
    sample["low"] = observed.sum(axis=1) / sample.population * 100_000
    sample["high"] = sample["low"] + observed.isna().sum(axis=1) * 9 / sample.population * 100_000
    summary = sample.groupby(["group", "year"], as_index=False).agg(
        low=("low", "mean"), high=("high", "mean"), counties=("county_fips", "size"),
        d1=("overdose_deaths_per_100k", "mean")
    )
    summary["event_year"] = summary.year - POLICY_YEARS[state]
    summary["policy_state_fips"] = state
    return summary


def draw_bounds(bounds, cases, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained")
    for ax, (state, (name, _, controls)) in zip(axes, cases.items()):
        for group, data in bounds[state].groupby("group"):
            data = data.sort_values("event_year")
            ax.fill_between(data.event_year, data.low.astype(float), data.high.astype(float),
                            color=COLORS[group], alpha=.25,
                            label=name if group == "treated" else controls)
            ax.plot(data.event_year, data.low.astype(float), color=COLORS[group], lw=1)
        decorate(ax, f"{name} ({POLICY_YEARS[state]})", "All-intent deaths per 100,000")
        ax.legend(frameon=False, fontsize=8)
    fig.suptitle("All-intent overdose mortality bounds in consistently observed counties")
    fig.savefig(output, dpi=160)
    plt.close(fig)


def contrasts(tables, bounds):
    rows = []
    for state, table in tables.items():
        for outcome, data in table.groupby("outcome"):
            values = data.pivot(index="event_year", columns="group", values="mean")
            for event, result in values.iterrows():
                change = result - values.loc[-1]
                rows.append((state, outcome, event, change.treated, change.control,
                             change.treated - change.control, None, None))
        wide = bounds[state].pivot(index="event_year", columns="group")
        base = wide.loc[-1]
        for event, row in wide.iterrows():
            low = row["low"]["treated"] - base["high"]["treated"] - row["high"]["control"] + base["low"]["control"]
            high = row["high"]["treated"] - base["low"]["treated"] - row["low"]["control"] + base["high"]["control"]
            rows.append((state, "all_intent_balanced_bounds", event, None, None, None,
                         0 if event == -1 else low, 0 if event == -1 else high))
    return pd.DataFrame(rows, columns=[
        "policy_state_fips", "outcome", "event_year", "treated_change",
        "control_change", "difference_in_changes", "lower_bound", "upper_bound",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path("data/analysis/county_year.parquet"))
    parser.add_argument("--outdir", type=Path, default=Path("reports"))
    args = parser.parse_args()
    panel = pd.read_parquet(args.panel)
    csv_path = args.panel.with_suffix(".csv")
    panel.to_csv(csv_path, index=False)
    args.outdir.mkdir(parents=True, exist_ok=True)
    figures = args.outdir / "figures"
    figures.mkdir(exist_ok=True)
    state_names = panel.drop_duplicates("state_fips").set_index("state_fips")["state_name"]
    pd.concat([rank_candidates(panel, state) for state in NAMES]).assign(
        state_name=lambda x: x.state_fips.map(state_names)
    ).to_csv(args.outdir / "control_selection.csv", index=False)
    cases = {}
    for state, name in NAMES.items():
        controls = choose_controls(panel, state)
        cases[state] = (name, controls, ", ".join(state_names[c] for c in controls))
    tables, bounds, lines, rows = {}, {}, {}, []
    for state, (_, controls, _) in cases.items():
        tables[state] = pd.DataFrame(summarize(csv_path, state, controls))
        bounds[state] = balanced_mortality(panel, state, controls)
        for outcome in OUTCOMES:
            lines[state, outcome] = fitted_lines(panel, state, controls, outcome)
            for control_set, pool in (("pre-trend matched", controls), ("regional", REGIONAL[state])):
                for row in estimates(panel, state, pool, outcome, HORIZONS):
                    rows.append({"control_set": control_set, **row})
    pd.concat(tables.values()).to_csv(args.outdir / "annual_trends.csv", index=False)
    pd.concat(bounds.values()).to_csv(args.outdir / "mortality_bounds.csv", index=False)
    pd.DataFrame(rows).to_csv(args.outdir / "did_estimates.csv", index=False)
    pd.concat([df.assign(policy_state_fips=s, outcome=o) for (s, o), df in lines.items()]).to_csv(
        args.outdir / "fitted_lines.csv", index=False)
    contrasts(tables, bounds).to_csv(args.outdir / "event_contrasts.csv", index=False)
    draw_trends(tables, lines, cases, figures / "difference_in_differences.png", comparative=True)
    draw_trends(tables, lines, cases, figures / "pre_post.png", comparative=False)
    draw_bounds(bounds, cases, figures / "mortality_bounds.png")


if __name__ == "__main__":
    main()

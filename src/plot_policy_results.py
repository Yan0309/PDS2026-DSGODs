"""Produce event-time charts and descriptive contrasts from the county panel."""

import argparse
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from did_regression import estimates, fitted_lines
from mortality_sample import coverage, restrict_mortality, suppression_bounds
from select_controls import choose_controls, rank_candidates
from summarize_policy_trends import OUTCOMES, POLICY_YEARS, summarize

NAMES = {"12": "Florida", "53": "Washington"}
# Regional comparison groups used in the first draft, kept as a sensitivity check.
REGIONAL = {"12": ("01", "37", "45"), "53": ("06", "08", "41")}
HORIZONS = (2, 3)
LABELS = ("Retail shipments\n(MME mg per resident)",
          "Unintentional overdose deaths per 100,000\n(counties reporting every year)")
REGIONAL_NAMES = {"12": ("Alabama", "North Carolina", "South Carolina"),
                  "53": ("California", "Colorado", "Oregon")}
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


def draw_robustness(estimates_table, cases, output):
    """Three-year difference-in-differences under both comparison groups."""
    did = estimates_table[estimates_table.quantity.eq("did_3y_after_vs_1y_before")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True, layout="constrained")
    for ax, outcome, title in zip(axes, OUTCOMES, (
            "Retail shipments (MME mg per resident)",
            "Unintentional overdose deaths per 100,000")):
        rows = []
        for state, (name, _, controls) in cases.items():
            regional = ", ".join(REGIONAL_NAMES[state])
            for control_set, label in (("pre-trend matched", f"{name} vs {controls}\n(matched on pre-policy trend)"),
                                       ("regional", f"{name} vs {regional}\n(neighbouring states)")):
                row = did[did.policy_state_fips.eq(state) & did.outcome.eq(outcome)
                          & did.control_set.eq(control_set)].iloc[0]
                rows.append((label, row.estimate, row.ci_lower, row.ci_upper,
                             COLORS["treated"] if control_set == "pre-trend matched" else COLORS["control"]))
        for y, (label, est, lo, hi, color) in enumerate(reversed(rows)):
            ax.errorbar(est, y, xerr=[[est - lo], [hi - est]], fmt="o", color=color, capsize=3)
        ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)], fontsize=9)
        ax.axvline(0, color="#54585f", lw=1, linestyle="--")
        ax.set(title=title, xlabel="Treated minus comparison change\n(3 years after vs 1 year before the policy)")
        ax.grid(axis="x", alpha=.2)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Do the estimates hold with a different comparison group?\nPoints: difference-in-differences estimate; bars: 95% CI (county-clustered); left of the dashed line = relative decline")
    fig.savefig(output, dpi=160)
    plt.close(fig)


def contrasts(tables):
    rows = []
    for state, table in tables.items():
        for outcome, data in table.groupby("outcome"):
            values = data.pivot(index="event_year", columns="group", values="mean")
            for event, result in values.iterrows():
                change = result - values.loc[-1]
                rows.append((state, outcome, event, change.treated, change.control,
                             change.treated - change.control))
    return pd.DataFrame(rows, columns=[
        "policy_state_fips", "outcome", "event_year", "treated_change",
        "control_change", "difference_in_changes",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path("data/analysis/county_year.parquet"))
    parser.add_argument("--outdir", type=Path, default=Path("reports"))
    args = parser.parse_args()
    panel = pd.read_parquet(args.panel)
    # Mortality uses only counties that report every year (see mortality_sample.py).
    analysis = restrict_mortality(panel)
    workdir = tempfile.TemporaryDirectory()
    csv_path = Path(workdir.name) / "county_year_analysis.csv"
    analysis.to_csv(csv_path, index=False)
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
    states = sorted({s for state, (_, c, _) in cases.items() for s in (state, *c, *REGIONAL[state])})
    coverage(panel, states).to_csv(args.outdir / "mortality_coverage.csv", index=False)
    tables, lines, rows, bounds = {}, {}, [], []
    for state, (_, controls, _) in cases.items():
        tables[state] = pd.DataFrame(summarize(csv_path, state, controls))
        year = POLICY_YEARS[state]
        for control_set, pool in (("pre-trend matched", controls), ("regional", REGIONAL[state])):
            bounds.append({
                "policy_state_fips": state, "control_set": control_set, "controls": " ".join(pool),
                **suppression_bounds(panel, state, pool, year - 1, year + 3),
            })
        for outcome in OUTCOMES:
            lines[state, outcome] = fitted_lines(panel, state, controls, outcome)
            for control_set, pool in (("pre-trend matched", controls), ("regional", REGIONAL[state])):
                for row in estimates(panel, state, pool, outcome, HORIZONS):
                    rows.append({"control_set": control_set, **row})
    pd.DataFrame(bounds).to_csv(args.outdir / "mortality_suppression_bounds.csv", index=False)
    workdir.cleanup()
    estimates_table = pd.DataFrame(rows)
    pd.concat(tables.values()).to_csv(args.outdir / "annual_trends.csv", index=False)
    estimates_table.to_csv(args.outdir / "did_estimates.csv", index=False)
    pd.concat([df.assign(policy_state_fips=s, outcome=o) for (s, o), df in lines.items()]).to_csv(
        args.outdir / "fitted_lines.csv", index=False)
    contrasts(tables).to_csv(args.outdir / "event_contrasts.csv", index=False)
    draw_trends(tables, lines, cases, figures / "difference_in_differences.png", comparative=True)
    draw_trends(tables, lines, cases, figures / "pre_post.png", comparative=False)
    draw_robustness(estimates_table, cases, figures / "robustness.png")


if __name__ == "__main__":
    main()

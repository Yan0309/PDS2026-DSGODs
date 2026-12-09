"""Difference-in-differences regressions with separate pre/post trends (project Appendix A).

Specification (2) of the project description, with event time t = year - policy year
(so t = 0 is the first policy year), post = 1{t >= 0} and T = 1 for treated counties:

    Y = a + b1 T + b2 t + b3 t*T + b4 post + b5 post*T + b6 post*t + b7 post*t*T + e

* fitted_lines() estimates it without fixed effects, which is the same as an OLS
  line for each group and period, and returns predicted values with 95% bands
  for the figures.
* estimates() adds county fixed effects (b1 is absorbed) and reports the level
  change b5, the slope change b7 and the difference-in-differences k years after
  the policy relative to one year before: (k + 1) b3 + b5 + k b7.

Mortality is always estimated on the fixed sample of counties that report an
unintentional overdose count in every year (mortality_sample.py), so the same
counties are compared before and after the policy.

Standard errors are clustered by county. Policy varies at the state level and
there are only four states per comparison, so these are descriptive measures of
precision rather than design-based inference about the policy.
"""

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from mortality_sample import MORTALITY, YEARS, restrict_mortality
from summarize_policy_trends import POLICY_YEARS

TERMS = ["T", "t", "tT", "post", "postT", "post_t", "post_tT"]
Z95 = 1.959964


def prepare(panel: pd.DataFrame, treated: str, controls, outcome: str,
            sample_years=YEARS) -> pd.DataFrame:
    if outcome == MORTALITY:
        panel = restrict_mortality(panel, sample_years)
    data = panel[panel["state_fips"].isin((treated, *controls)) & panel["year"].between(2006, 2015)]
    data = data.dropna(subset=[outcome]).copy()
    data["y"] = data[outcome].astype(float)
    data["T"] = data["state_fips"].eq(treated).astype(float)
    data["t"] = (data["year"] - POLICY_YEARS[treated]).astype(float)
    data["post"] = data["t"].ge(0).astype(float)
    data["tT"] = data["t"] * data["T"]
    data["postT"] = data["post"] * data["T"]
    data["post_t"] = data["post"] * data["t"]
    data["post_tT"] = data["post"] * data["t"] * data["T"]
    return data


def _fit(data: pd.DataFrame, formula: str):
    groups = pd.factorize(data["county_fips"])[0]
    return smf.ols(formula, data=data).fit(cov_type="cluster", cov_kwds={"groups": groups})


def fitted_lines(panel, treated, controls, outcome) -> pd.DataFrame:
    """Predicted group means by event year with 95% confidence bands."""
    data = prepare(panel, treated, controls, outcome)
    model = _fit(data, "y ~ " + " + ".join(TERMS))
    names = model.params.index
    rows = []
    for t in sorted(data["t"].unique()):
        for group, treated_flag in (("treated", 1.0), ("control", 0.0)):
            post = float(t >= 0)
            x = {"Intercept": 1.0, "T": treated_flag, "t": t, "tT": t * treated_flag, "post": post,
                 "postT": post * treated_flag, "post_t": post * t, "post_tT": post * t * treated_flag}
            vec = np.array([x[name] for name in names])
            fit = float(vec @ model.params.to_numpy())
            se = float(np.sqrt(vec @ model.cov_params().to_numpy() @ vec))
            rows.append({"group": group, "event_year": int(t), "post": int(post), "fit": fit,
                         "lower": fit - Z95 * se, "upper": fit + Z95 * se})
    return pd.DataFrame(rows)


def estimates(panel, treated, controls, outcome, horizons=(2,), sample_years=YEARS) -> list[dict]:
    """County fixed-effects estimates of the level shift, slope change and point-in-time DiD.

    sample_years sets which years a county must report to enter the mortality
    sample (default: every year; the pre-policy years give a robustness check).
    """
    data = prepare(panel, treated, controls, outcome, sample_years)
    model = _fit(data, "y ~ " + " + ".join(TERMS[1:]) + " + C(county_fips)")
    names = list(model.params.index)
    combos = {
        "pre_trend_gap (b3)": {"tT": 1},
        "level_change (b5)": {"postT": 1},
        "slope_change (b7)": {"post_tT": 1},
    }
    for k in horizons:
        combos[f"did_{k}y_after_vs_1y_before"] = {"tT": k + 1, "postT": 1, "post_tT": k}
    rows = []
    for label, weights in combos.items():
        vec = np.array([weights.get(name, 0.0) for name in names])
        test = model.t_test(vec)
        estimate, se = float(np.squeeze(test.effect)), float(np.squeeze(test.sd))
        rows.append({
            "policy_state_fips": treated, "controls": " ".join(controls), "outcome": outcome,
            "quantity": label, "estimate": estimate, "std_error": se,
            "ci_lower": estimate - Z95 * se, "ci_upper": estimate + Z95 * se,
            "p_value": float(np.squeeze(test.pvalue)),
            "county_years": int(model.nobs), "counties": int(data["county_fips"].nunique()),
        })
    return rows

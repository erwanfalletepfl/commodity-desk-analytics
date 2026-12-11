"""crude_flows mechanism charts for the in-tab explanations (no Streamlit).

Each builder returns a figure that isolates one step of a calculation and a data-driven insight.
"""

from __future__ import annotations

from cdesk.core.units import AVG_DAYS_PER_MONTH, MONTHS_PER_YEAR, PCT
from cdesk.projects.base import ProjectResult
from cdesk.projects.crude_flows.params import CrudeFlowsParams
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

BBL = "USD/bbl"
MONTHLY = "USD/bbl/month"


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def europe_build(r: ProjectResult) -> ChartInsight:
    row = mc.latest(
        r.frames["arb_europe"], "brent", "wti", "houston_diff", "td25_usd_bbl", "wti_europe_arb"
    )
    if row is None:
        return _none("TD25 or another input has no data")
    when, x = row
    steps = [
        ("Brent", x["brent"], "absolute"),
        ("− WTI Cushing", -x["wti"], "relative"),
        ("− to Houston", -x["houston_diff"], "relative"),
        ("− TD25 freight", -x["td25_usd_bbl"], "relative"),
        ("= arb", x["wti_europe_arb"], "total"),
    ]
    fig = mc.waterfall(f"WTI→Europe arb built up ({when.date()})", BBL, steps)
    spread = x["brent"] - x["wti"]
    share = x["td25_usd_bbl"] / spread * PCT if spread > 0 else float("nan")
    state = "open" if x["wti_europe_arb"] > 0 else "shut"
    return ChartInsight(
        fig,
        f"Brent − WTI is {spread:.2f} USD/bbl; moving the barrel costs {x['houston_diff']:.2f} to Houston plus {x['td25_usd_bbl']:.2f} of freight ({share:.0f} % of the spread). What is left, {x['wti_europe_arb']:+.2f} USD/bbl, keeps the arb {state}.",
    )


def china_bridge(r: ProjectResult, p: CrudeFlowsParams) -> ChartInsight:
    f = r.frames["arb_china"]
    row = mc.latest(f, "dubai", "td3c", "wti", "td22", "wti_china_vs_dubai", "wti_delivered")
    if row is None:
        return _none("TD3C or TD22 has no data")
    when, x = row
    us_fr, me_fr = x["td22"] / p.bbl_per_t_wti, x["td3c"] / p.bbl_per_t_dubai
    diff = x["wti_delivered"] - x["wti"] - us_fr
    steps = [
        ("Dubai − WTI (crude)", x["dubai"] - x["wti"], "relative"),
        ("+ MEG freight", me_fr, "relative"),
        ("+ quality adj.", p.quality_adj_wti_vs_dubai, "relative"),
        ("− USG freight", -us_fr, "relative"),
        ("− to Houston", -diff, "relative"),
        ("= US advantage", x["wti_china_vs_dubai"], "total"),
    ]
    fig = mc.waterfall(
        f"What separates the two barrels delivered to China ({when.date()})", BBL, steps
    )
    return ChartInsight(
        fig,
        f"WTI starts {x['dubai'] - x['wti']:+.2f} USD/bbl vs Dubai at origin, but its freight is {us_fr:.2f} USD/bbl against {me_fr:.2f} from the Gulf ({us_fr / me_fr:.1f}×). Net, US crude lands {abs(x['wti_china_vs_dubai']):.2f} USD/bbl {'under' if x['wti_china_vs_dubai'] > 0 else 'over'} Dubai-linked crude.",
    )


def efs_years(r: ProjectResult) -> ChartInsight:
    s = r.frames["east_west"]["efs_proxy"].dropna()
    if s.empty:
        return _none("no Brent/Dubai overlap")
    yearly = mc.annual_mean(s)
    fig = mc.bars(
        [str(y) for y in yearly.index],
        yearly.to_list(),
        title="Brent − Dubai, annual average",
        y_title=BBL,
    )
    this = yearly.iloc[-1]
    return ChartInsight(
        fig,
        f"{yearly.index[-1]} averages {this:.2f} USD/bbl against a {yearly.median():.2f} median of annual averages since {yearly.index[0]}: {'a wide-EFS year, unfavourable for Atlantic crude going East' if this > yearly.median() else 'a narrow-EFS year, supportive of West→East flows'}.",
    )


def tce_build(r: ProjectResult, p: CrudeFlowsParams) -> ChartInsight:
    row = mc.latest(r.frames["tce"], "td3c", "vlsfo", "tce")
    if row is None:
        return _none("TD3C or VLSFO has no data")
    when, x = row
    m = 1e6
    revenue, bunkers = (
        x["td3c"] * p.cargo_t / m,
        x["vlsfo"] * p.bunker_t_per_day * p.voyage_days / m,
    )
    steps = [
        ("freight revenue", revenue, "absolute"),
        ("− bunkers", -bunkers, "relative"),
        ("− port costs", -p.port_costs / m, "relative"),
        ("= voyage result", revenue - bunkers - p.port_costs / m, "total"),
    ]
    fig = mc.waterfall(f"One TD3C voyage ({when.date()})", "USD million per voyage", steps)
    return ChartInsight(
        fig,
        f"Dividing the voyage result by {p.voyage_days:.0f} days gives a TCE of {x['tce']:,.0f} USD/day. Bunkers take {bunkers / revenue * PCT:.0f} % of freight revenue, so a 10 % move in VLSFO moves the TCE by about {bunkers * 0.1 * m / p.voyage_days:,.0f} USD/day.",
    )


def storage_build(r: ProjectResult, p: CrudeFlowsParams) -> ChartInsight:
    row = mc.latest(
        r.frames["storage"],
        "contango",
        "freight_cost",
        "financing_cost",
        "insurance",
        "floating_storage_margin",
        "usd3m",
        "brent",
        "brent6",
    )
    if row is None:
        return _none("floating storage could not be computed")
    when, x = row
    steps = [
        ("contango per month", x["contango"], "absolute"),
        ("− ship (TCE)", -x["freight_cost"], "relative"),
        ("− financing", -x["financing_cost"], "relative"),
        ("− insurance", -x["insurance"], "relative"),
        ("= margin", x["floating_storage_margin"], "total"),
    ]
    fig = mc.waterfall(f"Floating storage, per barrel per month ({when.date()})", MONTHLY, steps)
    cost = x["freight_cost"] + x["financing_cost"] + x["insurance"]
    biggest = max(
        ("ship", x["freight_cost"]), ("financing", x["financing_cost"]), key=lambda t: t[1]
    )[0]
    fin = x["brent"] * (x["usd3m"] + p.financing_spread_pct) / PCT / MONTHS_PER_YEAR
    spread = x["brent6"] - x["brent"]
    months = spread / x["contango"] if x["contango"] else float("nan")
    return ChartInsight(
        fig,
        f"Storage costs {cost:.2f} USD/bbl/month, mostly {biggest} (financing alone is {fin:.2f}; the ship at {AVG_DAYS_PER_MONTH} days is {x['freight_cost']:.2f}). Breaking even needs CO6 − CO1 ≥ {cost * months:.2f} USD/bbl of contango over {months:.0f} months; the curve offers {spread:+.2f}.",
    )

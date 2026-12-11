"""dry_bulk_iron mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

from cdesk.core.stats import pct_rank
from cdesk.projects.base import ProjectResult
from cdesk.projects.toolkit import ordinal
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def netback_split(r: ProjectResult) -> ChartInsight:
    row = mc.latest(r.frames["shares"], "ore", "c3", "c5", "fob_brazil_equiv", "fob_aus_equiv")
    if row is None:
        return _none("no common date for SCO1, C3 and C5")
    when, x = row
    parts = {
        "FOB netback (miner keeps)": [x["fob_brazil_equiv"], x["fob_aus_equiv"]],
        "freight to Qingdao": [x["c3"], x["c5"]],
    }
    fig = mc.stacked(
        ["Brazil (C3)", "Australia (C5)"],
        parts,
        title=f"One CFR price, split between miner and shipowner ({when.date()})",
        y_title="USD/t",
    )
    gap = x["c3"] - x["c5"]
    ore_last = r.frames["shares"]["ore"].dropna().index.max()
    stale = (
        f" The comparison stops on {when.date()} because C5 does; ore and C3 run to {ore_last.date()}."
        if when < ore_last
        else ""
    )
    return ChartInsight(
        fig,
        f"Both bars total the same {x['ore']:.2f} USD/t CFR. Brazil pays {x['c3']:.2f} of freight vs {x['c5']:.2f} from Australia, so the Brazilian miner keeps {gap:.2f} USD/t less ({gap / x['ore'] * 100:.0f} % of the ore price).{stale}",
    )


def share_years(r: ProjectResult) -> ChartInsight:
    s = r.frames["shares"]["freight_share_c3"].dropna()
    if s.empty:
        return _none("no SCO1/C3 overlap")
    yearly = mc.annual_mean(s)
    fig = mc.bars(
        [str(y) for y in yearly.index],
        yearly.to_list(),
        title="Brazil freight share of the delivered ore price, annual average",
        y_title="% of CFR price",
    )
    return ChartInsight(
        fig,
        f"Freight from Brazil is {s.iloc[-1]:.1f} % of the delivered price today ({ordinal(pct_rank(s))} percentile), against {yearly.median():.1f} % in a typical year since {yearly.index[0]}.",
    )

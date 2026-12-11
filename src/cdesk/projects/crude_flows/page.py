"""crude_flows tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import BaseModel

from cdesk.core.curves import load_calendars, tenor_months
from cdesk.projects.base import ProjectResult
from cdesk.projects.crude_flows import charts
from cdesk.projects.crude_flows.params import CrudeFlowsParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

BRENT = {"brent": 1, "brent5": 5, "brent6": 6, "brent12": 12}
WTI = {"wti": 1, "wti3": 3, "wti4": 4, "wti5": 5, "wti12": 12}
FREIGHT = {
    "td3c": "TD3C MEG→China (M0)",
    "td22": "TD22 USG→China (M1)",
    "td25": "TD25 USG→UKC (M1)",
    "td20": "TD20 WAF→UKC (M1)",
    "td7": "TD7 N.Sea→UKC (M1)",
}


def _arbs(r: ProjectResult, p: CrudeFlowsParams) -> None:
    eu, cn, ew = r.frames["arb_europe"], r.frames["arb_china"], r.frames["east_west"]
    s = eu["wti_europe_arb"] if "wti_europe_arb" in eu else pd.Series(dtype=float)
    ui.chart_block(
        "cf-eu",
        ui.ts_chart(
            eu,
            ["wti_europe_arb"],
            title="WTI→Europe arb (Brent − delivered WTI)",
            y_title="USD/bbl",
            zero_line=True,
            regime=s > 0,
            regime_labels=("arb open", "arb closed"),
        )
        if len(s)
        else None,
        title="WTI → Europe arb",
        context="A US exporter can sell a barrel at the Houston dock or ship it across the Atlantic, where it competes with Brent-priced North Sea and West African crude.",
        explanation=(
            "An arb only compares prices *at the same place*, so we rebuild what a WTI barrel costs once it reaches Europe: the Cushing futures price (CL1), plus the move from Cushing to the Houston export dock (the WTI Houston–Cushing index; the ⚠ parameter only on days the index has no print), plus sea freight. "
            "Freight is quoted per **tonne**, and a tonne of light WTI holds about 7.6 barrels, so dividing by 7.6 turns USD/t into USD/bbl. "
            "We use the **M1** TD25 FFA because a cargo fixed today loads next month. If Brent, the price the barrel competes with, is above the delivered cost, then buying WTI, shipping it and selling against Brent locks in a margin: the arb is open (> 0). "
            "TD25 only starts in October 2024, so this series is short."
        ),
        formulas=["wti_europe_arb = brent − (wti + houston_diff + td25 / bbl_per_t_wti)"],
        insight=f"{mc.level(s, 'USD/bbl', 'The arb')}. {mc.sign_history(s, 'open', 'shut')}."
        if len(s)
        else "",
    )
    eb = charts.europe_build(r)
    ui.chart_block(
        "cf-eu-b",
        eb.figure,
        title="What closes the arb today",
        context="The time series says *whether* the arb is open; this waterfall says *why*, using the latest common date.",
        explanation="Start from Brent, then subtract each piece of the delivered cost in turn: the Cushing price, the pipeline to Houston, and the freight per barrel. The last bar is the arb. When freight is larger than the Brent–WTI spread, no crude-price move short of the spread widening can reopen the arb.",
        insight=eb.insight,
    )
    c = cn["wti_china_vs_dubai"] if "wti_china_vs_dubai" in cn else pd.Series(dtype=float)
    ui.chart_block(
        "cf-cn",
        ui.ts_chart(
            cn,
            ["wti_china_vs_dubai"],
            title="US crude into China vs Dubai-linked crude",
            y_title="USD/bbl",
            zero_line=True,
            regime=c > 0,
            regime_labels=("US crude competitive", "Dubai competitive"),
        )
        if len(c)
        else None,
        title="US crude into China vs Dubai-linked crude",
        context="A Chinese refiner chooses between a Middle East cargo priced off Dubai and a US cargo priced off WTI.",
        explanation=(
            "Put both barrels in the same place, China. The Middle East barrel costs Dubai + MEG→China freight (TD3C) + a quality adjustment, because WTI is lighter and sweeter and yields more gasoline and diesel (⚠ 0 by default). "
            "The US barrel costs WTI + the Houston diff + USG→China freight (TD22). Each freight is divided by its own crude's density: 7.3 bbl/t for heavier Dubai and 7.6 for WTI. "
            "A positive value means the US barrel lands cheaper. The US voyage is about three times longer, so VLCC rate spikes hit the US barrel hardest. TD3C stops on 2026-08-08, so this series ends there."
        ),
        formulas=[
            "wti_china_vs_dubai = (dubai + td3c / bbl_per_t_dubai + quality_adj) − (wti + houston_diff + td22 / bbl_per_t_wti)"
        ],
        insight=f"{mc.level(c, 'USD/bbl', 'The US advantage')}. {mc.sign_history(c, 'positive (US crude competitive)', 'negative (Dubai competitive)')}."
        if len(c)
        else "",
    )
    cb = charts.china_bridge(r, p)
    ui.chart_block(
        "cf-cn-b",
        cb.figure,
        title="What separates the two delivered barrels",
        context="A bridge from one delivered cost to the other shows which component decides the contest.",
        explanation="Start from the crude-price gap at origin (Dubai − WTI), add the Middle East freight and quality adjustment that the Dubai barrel carries, then subtract the US freight and pipeline. Each bar is one term of the formula above, so the bars add up exactly to the US advantage.",
        insight=cb.insight,
    )
    efs = ew["efs_proxy"] if "efs_proxy" in ew else pd.Series(dtype=float)
    ui.chart_block(
        "cf-ew",
        ui.ts_chart(
            ew,
            ["efs_proxy", "oman_dubai"],
            title="East-West: Brent − Dubai and Oman − Dubai",
            y_title="USD/bbl",
            zero_line=True,
            labels={"efs_proxy": "Brent − Dubai", "oman_dubai": "Oman − Dubai"},
        ),
        title="Brent–Dubai (EFS proxy) and Oman–Dubai",
        context="Brent prices light sweet Atlantic crude; Dubai prices medium sour crude sold east of Suez.",
        explanation=(
            "Their spread is the price of quality (sweet vs sour) plus geography. A wide Brent premium makes Dubai-linked crude cheap for Asian buyers and shuts the West→East arbitrage; a narrow one lets Atlantic barrels flow East. "
            "Oman − Dubai compares two sour Gulf grades, so quality mostly cancels and the spread isolates prompt demand for Middle East barrels. "
            "This series uses only Brent and Dubai, so it runs on the full 1990+ history."
        ),
        formulas=["efs_proxy = brent − dubai", "oman_dubai = oman − dubai"],
        insight=f"{mc.level(efs, 'USD/bbl', 'Brent − Dubai')}; {mc.change(efs, 365, 'USD/bbl')}."
        if len(efs)
        else "",
    )
    ey = charts.efs_years(r)
    ui.chart_block(
        "cf-ew-y",
        ey.figure,
        title="Brent–Dubai by year",
        context="The spread's *level* shifts with sanctions, OPEC+ policy and freight regimes, so daily noise hides structural change.",
        explanation="Averaging each calendar year removes day-to-day noise and shows the regime. Comparing this year with the median year tells you whether today is a structurally wide or narrow East-West market.",
        insight=ey.insight,
    )


def _freight(r: ProjectResult) -> None:
    f = r.frames["freight"]
    latest = {
        FREIGHT[c]: float(f[c].dropna().iloc[-1])
        for c in FREIGHT
        if c in f and not f[c].dropna().empty
    }
    ratio = ""
    if "td22" in f and "td3c" in f and not f[["td22", "td3c"]].dropna().empty:
        both = f[["td22", "td3c"]].dropna().iloc[-1]
        ratio = f" On the last common date, USG→China costs {both['td22'] / both['td3c']:.1f}× MEG→China per tonne."
    ui.chart_block(
        "cf-fr",
        ui.ts_chart(
            f, list(FREIGHT), title="Dirty tanker freight (FFA)", y_title="USD/t", labels=FREIGHT
        ),
        title="Dirty tanker freight by route",
        context="Freight is the cost that decides which crude goes where: every arb on this page subtracts one of these lines.",
        explanation=(
            "Each line is a Forward Freight Agreement: the market's price for the average Baltic route assessment over the current month (M0) or the next month (M1), in USD per tonne of cargo. "
            "The cost per tonne scales with voyage length and ship size: long-haul VLCC routes (TD3C, TD22) cost more per tonne than short-haul Aframax ones (TD7, TD25). "
            "To compare a freight rate with a crude price, divide it by the crude's barrels per tonne. "
            "The TD3C Worldscale series is not used: in 2026 it rose about 19× while the USD/t series rose about 2×, so one of the two pulls is wrong."
        ),
        formulas=["freight_usd_bbl = freight_usd_t / bbl_per_t"],
        insight=(
            "Latest prints: "
            + ", ".join(f"{k} {v:,.2f} USD/t" for k, v in latest.items())
            + "."
            + ratio
        )
        if latest
        else "",
    )


def _storage(r: ProjectResult, p: CrudeFlowsParams) -> None:
    s = r.frames["storage"]
    if s.empty:
        st.warning("Floating storage not computed (missing inputs, see data status).")
        return
    pays = float((s["contango"] > s["storage_cost"]).mean() * 100)
    ui.chart_block(
        "cf-st1",
        ui.ts_chart(
            s,
            ["contango", "storage_cost"],
            title="Brent contango vs cost of floating storage",
            y_title="USD/bbl/month",
            zero_line=True,
            labels={"contango": "Contango (CO6 − CO1) / 5", "storage_cost": "Storage cost"},
        ),
        title="Contango vs the cost of carry",
        context="In contango, a barrel bought today and sold forward earns the curve spread. Holding it on a VLCC costs the charter, the cash tied up and insurance.",
        explanation=(
            "Put both sides in USD per barrel per **month** so they can be compared. Contango per month is the six-month spread divided by the 5 months between CO1 and CO6 (read from the Brent contract calendar). "
            "The monthly cost has three parts: the ship (the daily TCE × 30.4 days ÷ 2 million barrels in a VLCC), financing (the Brent price × the annual funding rate ÷ 12) and insurance. "
            "The funding rate is USD LIBOR 3M until mid-2023, then term SOFR + 0.26161 (the ISDA fallback spread), plus a ⚠ trader spread. "
            "This is the cash-and-carry identity: storage pays only when the blue line is above the orange one."
        ),
        formulas=[
            "contango = (brent6 − brent) / months(CO1→CO6)",
            "storage_cost = tce × 30.4 / cargo_bbl + brent × (usd3m + financing_spread) / 100 / 12 + insurance",
        ],
        insight=f"Contango covered the cost of storage on {pays:.0f} % of days since {s.index.min().date()}. Today contango is {s['contango'].iloc[-1]:+.2f} against a cost of {s['storage_cost'].iloc[-1]:.2f} USD/bbl/month.",
    )
    sb = charts.storage_build(r, p)
    ui.chart_block(
        "cf-st-b",
        sb.figure,
        title="The storage trade on the latest date",
        context="Which cost stands between the curve and a profitable storage play?",
        explanation="Start from the contango earned per barrel per month, then subtract the ship, the financing and the insurance. The final bar is the margin. Because every term is per barrel per month, the bar sizes are directly comparable.",
        insight=sb.insight,
    )
    m = s["floating_storage_margin"]
    ui.chart_block(
        "cf-st2",
        ui.ts_chart(
            s,
            ["floating_storage_margin"],
            title="Floating storage margin",
            y_title="USD/bbl/month",
            zero_line=True,
            regime=m > 0,
            regime_labels=("storage pays", "storage does not pay"),
        ),
        title="Floating storage margin",
        context="The margin turns the comparison above into one number a desk can monitor.",
        explanation="Margin = monthly contango − monthly storage cost. It is positive only in deep contango, as in spring 2020 when prompt demand collapsed and the market paid tankers to hold crude at sea. The window starts in October 2019, when the real VLSFO bunker series begins.",
        formulas=["floating_storage_margin = contango − storage_cost"],
        insight=f"{mc.level(m, 'USD/bbl/month', 'The margin')}. {mc.sign_history(m, 'positive', 'negative')}.",
    )
    stack = s[["freight_cost", "financing_cost", "insurance"]].resample("ME").mean()
    fig = go.Figure([go.Bar(x=stack.index, y=stack[c], name=c.replace("_", " ")) for c in stack])
    fig.update_layout(
        barmode="stack",
        title="Storage cost stack (monthly average)",
        yaxis_title="USD/bbl/month",
        bargap=0.1,
    )
    last12 = stack.iloc[-12:].mean()
    ui.chart_block(
        "cf-st3",
        fig,
        title="What the cost of storage is made of, over time",
        context="Each cost component follows its own cycle, so the breakeven contango moves even when the curve does not.",
        explanation="These are monthly averages of the three daily components. The ship cost follows the tanker market (TD3C freight net of bunkers), financing follows interest rates times the oil price, and insurance is a fixed ⚠ 0.05 USD/bbl/month.",
        insight=f"Over the last 12 months the ship was {last12['freight_cost'] / last12.sum() * 100:.0f} % of the cost and financing {last12['financing_cost'] / last12.sum() * 100:.0f} %: the breakeven contango is mainly a {'freight' if last12['freight_cost'] > last12['financing_cost'] else 'rates'} story.",
    )


def _tce(r: ProjectResult, p: CrudeFlowsParams) -> None:
    t = r.frames["tce"]["tce"] if "tce" in r.frames["tce"] else pd.Series(dtype=float)
    ui.chart_block(
        "cf-tce",
        ui.ts_chart(
            r.frames["tce"],
            ["tce"],
            title="Approximate VLCC TCE on TD3C",
            y_title="USD/day",
            zero_line=True,
        )
        if len(t)
        else None,
        title="VLCC time-charter equivalent (TCE)",
        context="Freight is quoted per tonne of cargo, but shipowners think in dollars per day of ship time, which is what they compare with a time-charter offer.",
        explanation=(
            "Turn one TD3C voyage into a daily earning: freight revenue (USD/t × 270,000 t) minus the costs an owner pays on a voyage charter (fuel burned over the voyage, port costs), divided by the voyage days. "
            "Voyage days and fuel burn are fixed ⚠ assumptions (45 days, 55 t/day), so this TCE moves one-for-one with freight and inversely with bunker prices. It is an approximation, not the Baltic's published TCE."
        ),
        formulas=[
            "tce = (td3c × cargo_t − vlsfo × bunker_t_per_day × voyage_days − port_costs) / voyage_days"
        ],
        insight=f"{mc.level(t, 'USD/day', 'The TCE', 0)}; {mc.change(t, 365, 'USD/day')}."
        if len(t)
        else "TD3C or VLSFO has no data.",
    )
    tb = charts.tce_build(r, p)
    ui.chart_block(
        "cf-tce-b",
        tb.figure,
        title="One voyage, from revenue to daily earnings",
        context="Where does a VLCC's revenue go on a Middle East → China voyage?",
        explanation="This is one voyage in USD millions: freight revenue, minus bunkers (VLSFO price × daily burn × days), minus port costs, equals the voyage result. Dividing that by the voyage days gives the TCE.",
        insight=tb.insight,
    )


def _curve_snapshot(levels: pd.DataFrame) -> tuple[go.Figure, str]:
    fig = go.Figure()
    cal = load_calendars()
    notes = []
    for name, gens, cal_key in (("Brent", BRENT, "brent"), ("WTI", WTI, "wti")):
        cols = [c for c in gens if c in levels]
        row = levels[cols].dropna()
        if row.empty:
            continue
        date = pd.DatetimeIndex([row.index[-1]])
        x = [tenor_months(date, cal[cal_key], 1, gens[c]).iloc[0] for c in cols]
        y = row.iloc[-1].to_numpy()
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y,
                mode="lines+markers",
                name=f"{name} ({row.index[-1].date()})",
                marker={"size": 8},
            )
        )
        notes.append(
            f"{name} M1 {y[0]:.2f} vs 12th month {y[-1]:.2f} USD/bbl ({'backwardation' if y[0] > y[-1] else 'contango'}, {y[0] - y[-1]:+.2f})"
        )
    fig.update_layout(
        title="Forward curves (latest common date)",
        xaxis_title="months after the front contract",
        yaxis_title="USD/bbl",
    )
    return fig, "; ".join(notes)


def _curves(r: ProjectResult) -> None:
    fig, note = _curve_snapshot(r.frames["curve_levels"])
    ui.chart_block(
        "cf-cv1",
        fig,
        title="Today's forward curves",
        context="The shape of the curve is the market's price of time: what a barrel delivered later is worth versus one delivered now.",
        explanation=(
            "Each point is a generic future (1st, 3rd, 5th, 6th, 12th) placed at the number of months between its contract and the front contract on the latest date. Those month counts come from the contract calendar, because generic N is a rolling label, not a fixed month. "
            "A curve falling to the right is **backwardation**: barrels are scarce now, so holding inventory loses money and storage empties. A rising curve is **contango**: a surplus, and the market pays you to store."
        ),
        insight=note + "." if note else "",
    )
    cs = r.frames["curve_spreads"]
    b16 = cs["brent_1_6"] if "brent_1_6" in cs else pd.Series(dtype=float)
    ui.chart_block(
        "cf-cv2",
        ui.ts_chart(
            cs,
            ["brent_1_6", "brent_6_12", "wti_1_12"],
            title="Curve structure (> 0 = backwardation)",
            y_title="USD/bbl",
            zero_line=True,
            labels={
                "brent_1_6": "Brent M1 − M6",
                "brent_6_12": "Brent M6 − M12",
                "wti_1_12": "WTI M1 − M12",
            },
        ),
        title="Curve structure over time",
        context="Spreads between curve points track how tight the market is at different horizons.",
        explanation="Near minus far: positive means backwardation at that part of the curve. M1−M6 reacts to prompt inventories, while M6−M12 reflects expectations further out. Because both legs of a spread are taken on the same day, the spread is unaffected by the price level, but it jumps when a generic contract rolls.",
        formulas=["brent_1_6 = CO1 − CO6", "brent_6_12 = CO6 − CO12", "wti_1_12 = CL1 − CL12"],
        insight=f"{mc.level(b16, 'USD/bbl', 'Brent M1 − M6')}." if len(b16) else "",
    )
    bw = cs["brent_wti_m1"] if "brent_wti_m1" in cs else pd.Series(dtype=float)
    ui.chart_block(
        "cf-cv3",
        ui.ts_chart(
            cs,
            ["brent_wti_m1", "brent_wti_m12"],
            title="Brent − WTI along the curve",
            y_title="USD/bbl",
            zero_line=True,
            labels={"brent_wti_m1": "front month", "brent_wti_m12": "12th month"},
        ),
        title="Brent − WTI, now and a year out",
        context="In equilibrium, Brent − WTI should roughly equal the cost of moving US crude to Europe.",
        explanation="The front-month spread mixes that transport cost with prompt dislocations (Cushing stocks, refinery outages); the 12-month spread strips out most prompt noise. A front spread far above the 12-month one signals a temporary squeeze, not a structural shift.",
        formulas=["brent_wti_m1 = CO1 − CL1", "brent_wti_m12 = CO12 − CL12"],
        insight=f"{mc.level(bw, 'USD/bbl', 'Front-month Brent − WTI')}." if len(bw) else "",
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """Arbs, Freight, Floating storage, TCE, Curves."""
    assert isinstance(params, CrudeFlowsParams)
    tabs = st.tabs(["Arbs", "Freight", "Floating storage", "TCE", "Curves"])
    with tabs[0]:
        _arbs(result, params)
    with tabs[1]:
        _freight(result)
    with tabs[2]:
        _storage(result, params)
    with tabs[3]:
        _tce(result, params)
    with tabs[4]:
        _curves(result)

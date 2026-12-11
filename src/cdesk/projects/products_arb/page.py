"""products_arb tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.products_arb import charts
from cdesk.projects.products_arb.params import ProductsArbParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _diesel(r: ProjectResult, p: ProductsArbParams) -> None:
    d = r.frames["diesel_arb"]
    arb = _col(d, "diesel_usgc_ara_arb_usd_bbl")
    if len(arb):
        ui.chart_block(
            "pa-d1",
            ui.ts_chart(
                d,
                ["diesel_usgc_ara_arb_usd_bbl"],
                title="USGC→ARA diesel arb",
                y_title="USD/bbl",
                zero_line=True,
                regime=d["diesel_usgc_ara_arb_usd_bbl"] > 0,
                regime_labels=("arb open", "arb closed"),
            ),
            title="USGC → ARA diesel arb",
            context="US Gulf refiners export diesel to Europe when European gasoil pays more than US diesel plus freight.",
            explanation="Delivered cost in Europe = US Gulf ULSD (NY Harbor HO minus the ⚠ NYH–USGC diff, since USGC ULSD is not in the data) + TC14 freight. Positive means the eastbound arb is open.",
            formulas=[
                "diesel_usgc_ara_arb_usd_bbl = gasoil / 7.45 − (ho − diff) × 0.42 − tc14_usd_t / 7.45"
            ],
            insight=f"{mc.level(arb, 'USD/bbl', 'The diesel arb')}.",
        )
    b = charts.diesel_breakeven(r, p)
    ui.chart_block(
        "pa-d0",
        b.figure,
        title="Diesel arb: the breakeven freight rate",
        context="The diesel arb needs TC14 freight in USD/t, which is published in **Worldscale points**. Converting points to dollars needs the yearly Worldscale flat rate, which is not in the data and not public.",
        explanation=(
            "Instead of guessing the flat rate, invert the formula. The arb is `A − (WS/100 × flat) / 7.45`, where `A = gasoil/7.45 − (ho − diff) × 0.42` is the arb before freight. "
            "Units: ICE gasoil is USD/t, so divide by 7.45 bbl/t; HO is cents/gal, and `× 0.42` turns it into USD/bbl (42 gal/bbl ÷ 100). "
            "Setting the arb to zero and solving for the flat rate gives the **breakeven flat rate**: if the official TC14 flat rate is below this line, the arb is open. This is exact algebra, not an estimate. "
            "Below zero, the arb is shut even with free freight."
        ),
        formulas=[
            "breakeven_flat_rate = (gasoil / 7.45 − (ho − diff) × 0.42) × 7.45 / (tc14 / 100)"
        ],
        insight=b.insight,
    )
    f = r.frames["freight"]
    tc14 = _col(f, "tc14")
    ui.chart_block(
        "pa-d2",
        ui.ts_chart(
            f,
            ["tc14", "tc2"],
            title="Clean tanker freight (FFA M1)",
            y_title="Worldscale points",
            labels={"tc14": "TC14 USG→Cont", "tc2": "TC2 Cont→USAC"},
        ),
        title="Clean tanker freight in Worldscale points",
        context="TC14 carries US Gulf products to Europe, and TC2 carries European gasoline to the US East Coast. Together they are the two legs of the transatlantic product trade.",
        explanation="Worldscale points are a percentage of a route's yearly flat rate: WS 200 means twice the flat rate. Points are comparable over time *within* a year but not across years, because the flat rate is reset every January. These are M1 FFAs (next-month loading).",
        formulas=["usd_per_t = ws / 100 × flat_rate[year][route]"],
        insight=f"{mc.level(tc14, 'WS points', 'TC14', 0)}." if len(tc14) else "",
    )


def _gasoline(r: ProjectResult) -> None:
    g = r.frames["gasoline_breakeven"]
    e = _col(g, "eurobob_max_usd_bbl")
    ui.chart_block(
        "pa-g1",
        ui.ts_chart(
            g,
            ["eurobob_max_usd_bbl"],
            title="Maximum Eurobob for the westbound arb",
            y_title="USD/bbl",
        )
        if len(e)
        else None,
        title="Westbound gasoline: the maximum Eurobob price",
        context="Europe has a structural gasoline surplus, which it ships to New York on TC2.",
        explanation="Eurobob (ARA gasoline) is not in the data, so instead of an arb we compute the most a trader can pay for it in Europe and still break even in New York: RBOB in USD/bbl (`× 0.42`) minus TC2 freight per barrel (USD/t ÷ 8.45 bbl/t for gasoline). If Eurobob trades below this line, gasoline flows west. It needs Worldscale flat rates for TC2, which are not configured.",
        formulas=["eurobob_max_usd_bbl = rbob × 0.42 − tc2_usd_t / 8.45"],
        insight=f"{mc.level(e, 'USD/bbl', 'The maximum Eurobob')}."
        if len(e)
        else "No TC2 Worldscale flat rate is configured, so this breakeven cannot be computed without guessing. Add the rates to config/worldscale_flat_rates.yaml.",
    )


def _cracks(r: ProjectResult) -> None:
    c = r.frames["cracks"]
    g, c3 = _col(c, "gasoil_crack"), _col(c, "crack_321")
    ui.chart_block(
        "pa-c1",
        ui.ts_chart(
            c,
            ["gasoil_crack", "crack_321", "vlsfo_crack"],
            title="Refining cracks",
            y_title="USD/bbl",
            zero_line=True,
            labels={
                "gasoil_crack": "ICE gasoil − Brent",
                "crack_321": "US 3-2-1 vs WTI",
                "vlsfo_crack": "Singapore VLSFO − Brent (cross-region)",
            },
        ),
        title="Refining cracks",
        context="A crack is what a refiner earns per barrel of crude processed, before operating costs. It drives refinery run rates and therefore crude demand.",
        explanation=(
            "Put product and crude in USD/bbl, then subtract. Gasoil (USD/t) ÷ 7.45 bbl/t − Brent. The US **3-2-1** assumes 3 barrels of crude make 2 of gasoline and 1 of distillate: `(2 × RBOB + HO) × 0.42 / 3 − WTI`. "
            "The **VLSFO** crack (÷ 6.35 bbl/t for fuel oil) compares a Singapore bunker with Brent, so it is cross-region by construction."
        ),
        formulas=[
            "gasoil_crack = gasoil / 7.45 − brent",
            "crack_321 = (2 × rbob + ho) × 0.42 / 3 − wti",
            "vlsfo_crack = vlsfo / 6.35 − brent",
        ],
        insight=f"{mc.level(g, 'USD/bbl', 'The gasoil crack')}; {mc.level(c3, 'USD/bbl', 'the 3-2-1')}."
        if len(g) and len(c3)
        else "",
    )
    b = charts.crack_build(r)
    ui.chart_block(
        "pa-c2",
        b.figure,
        title="One barrel through a 3-2-1 refinery",
        context="Which product earns the margin?",
        explanation="Two thirds of a barrel of gasoline plus one third of a barrel of ULSD make the product basket; subtracting WTI gives the crack. A basket dominated by the distillate leg points to diesel-led refining margins.",
        insight=b.insight,
    )


def _jet(r: ProjectResult) -> None:
    j = r.frames["jet"]
    jc = _col(j, "jet_crack")
    ui.chart_block(
        "pa-j1",
        ui.ts_chart(
            j,
            ["jet_crack", "ulsd_crack_vs_wti"],
            title="USGC jet crack vs NYH ULSD crack (both vs WTI)",
            y_title="USD/bbl",
            labels={"jet_crack": "USGC jet 54 − WTI", "ulsd_crack_vs_wti": "NYH ULSD − WTI"},
        ),
        title="Two cracks that share a crude leg",
        context="Jet fuel and diesel come from the same cut of the barrel (middle distillates), so refiners can shift output between them.",
        explanation="Bloomberg publishes the USGC jet 54 crack against NYMEX WTI. We build the matching ULSD crack the same way, `HO × 0.42 − WTI`. Because both use the *same* crude leg, comparing them removes crude entirely.",
        formulas=["ulsd_crack_vs_wti = ho × 0.42 − wti"],
        insight=f"{mc.level(jc, 'USD/bbl', 'The jet crack')}." if len(jc) else "",
    )
    reg = _col(j, "jet_regrade_usd_bbl")
    ui.chart_block(
        "pa-j2",
        ui.ts_chart(
            j,
            ["jet_regrade_usd_bbl"],
            title="Jet regrade (USGC jet − NYH ULSD)",
            y_title="USD/bbl",
            zero_line=True,
        ),
        title="Jet regrade",
        context="The regrade is the price of jet quality over diesel. It tells a refiner which distillate to maximise.",
        explanation="`(jet − wti) − (ho − wti) = jet − ho`: subtracting the two cracks cancels WTI exactly and leaves jet minus ULSD. The legs are in different places (Gulf jet vs New York ULSD), so the value is regrade plus a location spread. This rebuild replaces the USGC jet spot series, which stopped in January 2024.",
        formulas=["jet_regrade_usd_bbl = jet_crack − ulsd_crack_vs_wti"],
        insight=f"{mc.level(reg, 'USD/bbl', 'The regrade')}." if len(reg) else "",
    )
    b = charts.jet_build(r)
    ui.chart_block(
        "pa-j3",
        b.figure,
        title="The regrade as a difference of two cracks",
        context="The cancellation of the crude leg, made visible.",
        explanation="The first two bars share the same WTI leg; their difference (third bar) is the regrade.",
        insight=b.insight,
    )


def _structure(r: ProjectResult) -> None:
    s = r.frames["structure"]
    ui.chart_block(
        "pa-s1",
        ui.ts_chart(
            s,
            ["gasoil_m1_m2", "ho_m1_m2", "rbob_m1_m2"],
            title="Prompt structure M1 − M2 (> 0 = backwardation)",
            y_title="USD/bbl",
            zero_line=True,
            labels={
                "gasoil_m1_m2": "ICE gasoil",
                "ho_m1_m2": "NYMEX ULSD",
                "rbob_m1_m2": "NYMEX RBOB",
            },
        ),
        title="Prompt structure",
        context="M1 − M2 is the price of having product now rather than next month. It is the cleanest real-time read of inventory tightness.",
        explanation=(
            "Backwardation (> 0) means prompt inventories are tight: holders are paid to release barrels and storage loses money. Contango (< 0) pays whoever stores the surplus. "
            "All three spreads are converted to USD/bbl (gasoil ÷ 7.45; cents/gal × 0.42) so they can be compared. Generic M1 − M2 jumps at each roll, and RBOB also switches between summer and winter grades."
        ),
        formulas=[
            "gasoil_m1_m2 = (gasoil − gasoil2) / 7.45",
            "ho_m1_m2 = (ho − ho2) × 0.42",
            "rbob_m1_m2 = (rbob − rbob2) × 0.42",
        ],
        insight=charts.structure_latest(r).insight,
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """Diesel arb, gasoline breakeven, cracks, jet, prompt structure."""
    assert isinstance(params, ProductsArbParams)
    tabs = st.tabs(["Diesel arb", "Gasoline breakeven", "Cracks", "Jet", "Prompt structure"])
    with tabs[0]:
        _diesel(result, params)
    with tabs[1]:
        _gasoline(result)
    with tabs[2]:
        _cracks(result)
    with tabs[3]:
        _jet(result)
    with tabs[4]:
        _structure(result)

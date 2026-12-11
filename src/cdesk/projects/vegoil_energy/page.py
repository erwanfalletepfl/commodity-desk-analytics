"""vegoil_energy tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.vegoil_energy import charts
from cdesk.projects.vegoil_energy.params import VegoilEnergyParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _pogo(r: ProjectResult) -> None:
    f = r.frames["pogo"]
    palm, gas = _col(f, "palm_usd_t"), _col(f, "gasoil")
    ui.chart_block(
        "ve-p1",
        ui.ts_chart(
            f,
            ["palm_usd_t", "gasoil"],
            title="Palm oil vs gasoil",
            y_title="USD/t",
            labels={"palm_usd_t": "Bursa CPO in USD", "gasoil": "ICE gasoil"},
        ),
        title="Palm oil vs gasoil, in the same unit",
        context="Palm oil can be turned into biodiesel and blended into diesel. Indonesia and Malaysia mandate some blending; beyond the mandate, blenders choose on price.",
        explanation="Bursa palm trades in ringgit per tonne. USDMYR is ringgits per dollar, so dividing gives USD/t, the unit ICE gasoil already uses. Both are now dollars per tonne of a liquid fuel feedstock and can be compared directly.",
        formulas=["palm_usd_t = palm / usdmyr"],
        insight=f"Palm is {palm.iloc[-1]:,.0f} and gasoil {gas.iloc[-1]:,.0f} USD/t."
        if len(palm) and len(gas)
        else "",
    )
    pogo = _col(f, "pogo")
    ui.chart_block(
        "ve-p2",
        ui.ts_chart(
            f,
            ["pogo"],
            title="POGO (palm − gasoil)",
            y_title="USD/t",
            zero_line=True,
            regime=f["pogo"] < 0,
            regime_labels=("palm blending pays", "palm blending does not pay"),
        ),
        title="POGO: palm oil minus gasoil",
        context="POGO is the single number palm traders watch to judge discretionary biodiesel demand.",
        explanation="If palm is cheaper than the gasoil it replaces (POGO < 0, green), blending beyond the mandate saves money and palm demand from the energy sector rises. When POGO is high, only mandates support biodiesel demand. The comparison ignores biodiesel processing cost and the energy-content difference, so read it as a direction, not an exact breakeven.",
        formulas=["pogo = palm_usd_t − gasoil"],
        insight=f"{mc.level(pogo, 'USD/t', 'POGO', 0)}. {mc.sign_history(pogo, 'positive (blending does not pay)', 'negative (blending pays)')}."
        if len(pogo)
        else "",
    )
    a = charts.pogo_attribution(r)
    ui.chart_block(
        "ve-p3",
        a.figure,
        title="What moved POGO over the last year",
        context="A POGO move can come from palm, from the ringgit or from gasoil. Each calls for a different trade.",
        explanation=(
            "Split the one-year change exactly. With `palm_usd = palm_myr / usdmyr`, the change in palm's dollar price is the palm move valued at the *old* FX rate, plus the FX effect on today's palm price: "
            "`Δpalm_usd = Δpalm_myr / usdmyr₀ + palm_myr₁ × (1/usdmyr₁ − 1/usdmyr₀)`. Then subtract the gasoil change. The three bars sum exactly to the POGO change; a rising gasoil price shows as a negative bar because it lowers POGO."
        ),
        insight=a.insight,
    )


def _boho(r: ProjectResult) -> None:
    f = r.frames["boho"]
    bo, ho = _col(f, "bo_c_gal"), _col(f, "ho")
    ui.chart_block(
        "ve-b1",
        ui.ts_chart(
            f,
            ["bo_c_gal", "ho"],
            title="Soybean oil vs heating oil",
            y_title="USc/gal",
            labels={"bo_c_gal": "soybean oil (× 7.5 lb/gal)", "ho": "heating oil"},
        ),
        title="Soybean oil vs heating oil, per gallon",
        context="US biodiesel and renewable-diesel plants buy soybean oil and sell a fuel priced off NY Harbor ULSD (HO).",
        explanation="CBOT soybean oil is quoted in cents per **pound**, HO in cents per **gallon**. A gallon of soybean oil weighs about 7.5 lb, so `bo × 7.5` puts it in cents per gallon, the unit HO uses.",
        formulas=["bo_c_gal = bo × soyoil_lb_per_gal"],
        insight=f"Soybean oil is {bo.iloc[-1]:,.1f} vs heating oil {ho.iloc[-1]:,.1f} USc/gal."
        if len(bo) and len(ho)
        else "",
    )
    boho = _col(f, "boho_usd_gal")
    ui.chart_block(
        "ve-b2",
        ui.ts_chart(
            f,
            ["boho_usd_gal"],
            title="BOHO (gross, before RIN/LCFS/45Z)",
            y_title="USD/gal",
            zero_line=True,
        ),
        title="BOHO: the feedstock premium",
        context="BOHO tells you how much subsidy US biofuel blending needs.",
        explanation="BOHO = soybean oil per gallon − heating oil, divided by 100 to get dollars. It is **gross**: credits (RINs under the RFS, California LCFS, the 45Z tax credit) are not deducted. So a positive BOHO is the credit value needed for blending to break even, and when credits are worth more than BOHO, blending margins are positive.",
        formulas=["boho_usd_gal = (bo × 7.5 − ho) / 100"],
        insight=f"{mc.level(boho, 'USD/gal', 'BOHO')}; {mc.change(boho, 365, 'USD/gal')}."
        if len(boho)
        else "",
    )
    b = charts.boho_build(r)
    ui.chart_block(
        "ve-b3",
        b.figure,
        title="BOHO on the latest date",
        context="The gross gap a blender has to cover with credits.",
        explanation="Soybean oil per gallon minus heating oil per gallon, in cents. The result, divided by 100, is the minimum credit value per gallon for blending to break even.",
        insight=b.insight,
    )


def _oils(r: ProjectResult) -> None:
    o = r.frames["oils"]
    sp, rc = _col(o, "soy_palm_usd_t"), _col(o, "rapeseed_canola_usd_t")
    ui.chart_block(
        "ve-o1",
        ui.ts_chart(
            o,
            ["soy_palm_usd_t", "rapeseed_canola_usd_t"],
            title="Oilseed spreads",
            y_title="USD/t",
            zero_line=True,
            labels={
                "soy_palm_usd_t": "CBOT soyoil − Bursa palm",
                "rapeseed_canola_usd_t": "MATIF rapeseed − ICE canola",
            },
        ),
        title="Vegetable-oil spreads",
        context="Vegetable oils substitute for each other in food and fuel, so their spreads tend to mean-revert unless policy or freight cuts one market off.",
        explanation=(
            "Each leg is converted to USD/t first: CBOT soybean oil `c/lb ÷ 100 × 2,204.62 lb/t`; palm `MYR ÷ USDMYR`; MATIF rapeseed `EUR × EURUSD` (dollars per euro, so multiply); ICE canola `CAD ÷ USDCAD` (Canadian dollars per US dollar, so divide). "
            "Soy–palm and rapeseed–canola compare close substitutes (soft oils vs palm; European vs Canadian rapeseed). The legs are delivered in different places, so the *level* includes freight and quality; the *percentile* is the relative-value signal."
        ),
        formulas=[
            "soy_palm_usd_t = bo / 100 × 2204.62262 − palm_usd_t",
            "rapeseed_canola_usd_t = rapeseed × eurusd − canola / usdcad",
        ],
        insight=f"Soy − palm is {mc.change(sp, 365, 'USD/t')}; rapeseed − canola is {mc.change(rc, 365, 'USD/t')}."
        if len(sp) and len(rc)
        else "",
    )
    b = charts.spreads_latest(r)
    ui.chart_block(
        "ve-o2",
        b.figure,
        title="Latest spreads side by side",
        context="Which spread is stretched today?",
        explanation="The latest value of each USD/t spread, with its percentile against its own history in the insight. A high percentile means the first oil is expensive versus its substitute, so buyers switch away from it.",
        insight=b.insight,
    )
    cn = _col(o, "cn_soy_olein_cny_t")
    ui.chart_block(
        "ve-o3",
        ui.ts_chart(
            o,
            ["cn_soy_olein_cny_t"],
            title="China: DCE soyoil − palm olein",
            y_title="CNY/t",
            zero_line=True,
        ),
        title="China: soybean oil vs palm olein",
        context="China is the largest importer of both oils; Dalian prices both in CNY, so no FX is needed.",
        explanation="Both legs are Dalian futures in CNY/t delivered in China, so this is the cleanest like-for-like spread on the page: it shows which oil Chinese food buyers should favour.",
        formulas=["cn_soy_olein_cny_t = cn_soyoil − cn_olein"],
        insight=f"{mc.level(cn, 'CNY/t', 'Soyoil − olein', 0)}." if len(cn) else "",
    )


def _ethanol(r: ProjectResult, p: VegoilEnergyParams) -> None:
    f = r.frames["ethanol"]
    e = _col(f, "ethanol_crush_usd_bu")
    ui.chart_block(
        "ve-e1",
        ui.ts_chart(
            f, ["ethanol_crush_usd_bu"], title="Ethanol crush", y_title="USD/bu", zero_line=True
        )
        if len(e)
        else None,
        title="Ethanol crush",
        context="A US dry mill turns corn into ethanol and distillers' grains, burning natural gas for heat.",
        explanation=(
            f"Work per bushel of corn. One bushel yields about {p.ethanol_gal_per_bu:g} gallons of ethanol (⚠), worth `{p.ethanol_gal_per_bu:g} × ethanol` in USD; add the DDGS credit (⚠ 0 by default: the co-product is not in the data); "
            f"subtract corn (cents per bushel, hence `/ 100`) and natural gas ({p.ng_mmbtu_per_bu:g} MMBtu per bushel ⚠ × Henry Hub). CBOT ethanol (DL1) stopped printing on 2025-04-03, so the series ends there."
        ),
        formulas=[
            "ethanol_crush_usd_bu = ethanol_gal_per_bu × ethanol + ddgs − corn / 100 − ng_mmbtu_per_bu × ng"
        ],
        insight=f"{mc.level(e, 'USD/bu', 'The last ethanol crush')}."
        if len(e)
        else "DL1 ethanol has no data.",
    )
    b = charts.ethanol_build(r, p)
    ui.chart_block(
        "ve-e2",
        b.figure,
        title="One bushel through a dry mill",
        context="Where does the revenue go?",
        explanation="Ethanol revenue (plus the DDGS credit) minus corn minus gas, all per bushel, on the last date DL1 printed.",
        insight=b.insight,
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """POGO, BOHO, oil spreads, ethanol crush."""
    assert isinstance(params, VegoilEnergyParams)
    tabs = st.tabs(["POGO", "BOHO", "Oil spreads", "Ethanol crush"])
    with tabs[0]:
        _pogo(result)
    with tabs[1]:
        _boho(result)
    with tabs[2]:
        _oils(result)
    with tabs[3]:
        _ethanol(result, params)

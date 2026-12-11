"""Physical constants and pure unit conversions (CLAUDE.md §5).

Every conversion used by a project goes through this module. Functions are written with
plain arithmetic so they work on floats, numpy arrays and pandas Series alike.
Density (bbl/t) is *not* a constant: it is a per-project parameter.
"""

from __future__ import annotations

from typing import Literal, TypeVar

import pandas as pd

X = TypeVar("X", float, pd.Series)  # also works on numpy arrays at runtime

# --- mass / volume -------------------------------------------------------------------
LB_PER_MT = 2204.62262  # pounds per metric tonne
ST_PER_MT = 1.10231131  # short tons per metric tonne
BU_PER_MT_SOY = 36.7437  # 60 lb bushels per tonne
BU_PER_MT_WHEAT = 36.7437  # 60 lb bushels per tonne
BU_PER_MT_CORN = 39.3679  # 56 lb bushels per tonne
GAL_PER_BBL = 42.0  # US gallons per barrel
LITRES_PER_M3 = 1000.0
CENTS_PER_DOLLAR = 100.0
PENCE_PER_POUND = 100.0

# --- energy --------------------------------------------------------------------------
MMBTU_PER_MWH = 3.41214  # MMBtu per MWh
MMBTU_PER_THERM = 0.1  # MMBtu per therm
API2_MWH_TH_PER_T = 6.978  # MWh thermal per tonne of 6,000 kcal/kg NAR coal
EF_COAL = 0.3406  # tCO2 per MWh thermal (hard coal)
EF_GAS = 0.2020  # tCO2 per MWh thermal (natural gas)

# --- rates / time --------------------------------------------------------------------
LIBOR_3M_FALLBACK_SPREAD = 0.26161  # % p.a., ISDA USD LIBOR 3M -> SOFR fallback spread
MONTHS_PER_YEAR = 12.0
AVG_DAYS_PER_MONTH = 30.4  # 365 / 12, used to scale daily costs to a month
PCT = 100.0

# --- CBOT board crush (per bushel of soybeans) ---------------------------------------
BOARD_CRUSH_MEAL_ST_PER_BU = 0.022  # 44 lb of 48% meal per bu = 0.022 short tons
BOARD_CRUSH_OIL_LB_PER_BU = 11.0  # lb of soybean oil per bu

Crop = Literal["soy", "wheat", "corn"]
_BU_PER_MT: dict[str, float] = {
    "soy": BU_PER_MT_SOY,
    "wheat": BU_PER_MT_WHEAT,
    "corn": BU_PER_MT_CORN,
}


def cents_lb_to_usd_t(x: X) -> X:
    """USc/lb -> USD/t:  x / 100 * LB_PER_MT."""
    return x / CENTS_PER_DOLLAR * LB_PER_MT


def usd_t_to_cents_lb(x: X) -> X:
    """USD/t -> USc/lb:  x * 100 / LB_PER_MT."""
    return x * CENTS_PER_DOLLAR / LB_PER_MT


def cents_bu_to_usd_t(x: X, crop: Crop) -> X:
    """USc/bu -> USD/t:  x / 100 * BU_PER_MT[crop]."""
    if crop not in _BU_PER_MT:
        raise ValueError(f"unknown crop {crop!r}; expected one of {sorted(_BU_PER_MT)}")
    return x / CENTS_PER_DOLLAR * _BU_PER_MT[crop]


def usd_st_to_usd_t(x: X) -> X:
    """USD/short ton -> USD/t:  x * ST_PER_MT."""
    return x * ST_PER_MT


def cents_gal_to_usd_bbl(x: X) -> X:
    """USc/gal -> USD/bbl:  x / 100 * 42 = x * 0.42."""
    return x / CENTS_PER_DOLLAR * GAL_PER_BBL


def usd_bbl_to_cents_gal(x: X) -> X:
    """USD/bbl -> USc/gal:  x * 100 / 42."""
    return x * CENTS_PER_DOLLAR / GAL_PER_BBL


def usd_t_to_usd_bbl(x: X, bbl_per_t: float) -> X:
    """USD/t -> USD/bbl:  x / bbl_per_t  (density is a parameter)."""
    if bbl_per_t <= 0:
        raise ValueError("bbl_per_t must be > 0")
    return x / bbl_per_t


def eur_mwh_to_usd_mmbtu(x: X, eurusd: X) -> X:
    """EUR/MWh -> USD/MMBtu:  x * eurusd / MMBTU_PER_MWH  (eurusd = USD per EUR)."""
    return x * eurusd / MMBTU_PER_MWH


def gbp_pence_therm_to_usd_mmbtu(x: X, gbpusd: X) -> X:
    """GBp/therm -> USD/MMBtu:  x / 100 * gbpusd / MMBTU_PER_THERM  (gbpusd = USD per GBP)."""
    return x / PENCE_PER_POUND * gbpusd / MMBTU_PER_THERM


def board_crush_usd_bu(meal_usd_st: X, oil_c_lb: X, soy_c_bu: X) -> X:
    """CBOT board crush, USD/bu:  meal*0.022 + oil*11/100 - soy/100.

    meal in USD/short ton, oil in USc/lb, soybeans in USc/bu.
    """
    oil_usd_bu = oil_c_lb * BOARD_CRUSH_OIL_LB_PER_BU / CENTS_PER_DOLLAR
    return meal_usd_st * BOARD_CRUSH_MEAL_ST_PER_BU + oil_usd_bu - soy_c_bu / CENTS_PER_DOLLAR


def ethanol_brl_m3_to_sugar_c_lb(eth_brl_m3: X, usdbrl: X, litres_per_t_sugar: float) -> X:
    """Hydrous-ethanol price expressed as sugar-equivalent USc/lb.

    usd_per_t_sugar_eq = eth_brl_m3 / 1000 * litres_per_t_sugar / usdbrl   (USD/t)
    result             = usd_t_to_cents_lb(usd_per_t_sugar_eq)
    `litres_per_t_sugar` = litres of hydrous ethanol produced from the TRS that yields one
    tonne of raw sugar (a parameter, CONSECANA factors). usdbrl = BRL per USD.
    """
    if litres_per_t_sugar <= 0:
        raise ValueError("litres_per_t_sugar must be > 0")
    return usd_t_to_cents_lb(eth_brl_m3 / LITRES_PER_M3 * litres_per_t_sugar / usdbrl)

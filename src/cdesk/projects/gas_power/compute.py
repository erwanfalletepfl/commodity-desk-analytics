"""gas_power compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.fx import from_usd
from cdesk.core.units import EF_COAL, EF_GAS, eur_mwh_to_usd_mmbtu, gbp_pence_therm_to_usd_mmbtu
from cdesk.data.catalog import Unit
from cdesk.projects.base import ProjectResult
from cdesk.projects.gas_power.params import GasPowerParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot

USD_MMBTU = "USD/MMBtu"
EUR_MWH_E = "EUR/MWh_e"

STATIC_WARNINGS = [
    "Front-month delivery periods differ across TTF, API2 coal and the EUA December contract.",
    "SA1 is a UK NBP *seasonal* contract while TZT1 is TTF month-ahead: NBP−TTF mixes tenors.",
]


def _lng(wb: Workbench, p: GasPowerParams) -> pd.DataFrame:
    f = wb.frame("variable_netback", "ttf", "eurusd", "hh")
    f["ttf_usd"] = eur_mwh_to_usd_mmbtu(f["ttf"], f["eurusd"])
    f["feedgas"] = p.hh_multiplier * f["hh"]
    f["delivered_cost"] = f["feedgas"] + p.shipping_usd_mmbtu + p.regas_usd_mmbtu
    f["variable_netback"] = f["ttf_usd"] - f["delivered_cost"]
    f["full_margin"] = f["variable_netback"] - p.tolling_usd_mmbtu
    if "variable_netback" in wb.windows:  # same inputs, same window
        wb.windows["full_margin"] = wb.windows["variable_netback"]
    return f


def _switching(wb: Workbench, p: GasPowerParams) -> pd.DataFrame:
    f = wb.frame("eua_gap", "ttf", "coal", "eurusd", "eua")
    coal_eur_t = from_usd(f["coal"], f["eurusd"], Unit.USD_PER_EUR, "EUR")
    f["coal_fuel"] = coal_eur_t / p.api2_mwh_per_t / p.coal_eff
    f["gas_fuel"] = f["ttf"] / p.gas_eff
    int_coal, int_gas = EF_COAL / p.coal_eff, EF_GAS / p.gas_eff
    f["srmc_coal"] = f["coal_fuel"] + f["eua"] * int_coal
    f["srmc_gas"] = f["gas_fuel"] + f["eua"] * int_gas
    f["switch_eua"] = (f["gas_fuel"] - f["coal_fuel"]) / (int_coal - int_gas)
    f["eua_gap"] = f["eua"] - f["switch_eua"]
    return f


def _spreads(wb: Workbench) -> pd.DataFrame:
    nbp = wb.frame("nbp_ttf", "nbp", "gbpusd", "ttf", "eurusd")
    out = pd.DataFrame(index=nbp.index)
    out["nbp_usd"] = gbp_pence_therm_to_usd_mmbtu(nbp["nbp"], nbp["gbpusd"])
    out["ttf_usd"] = eur_mwh_to_usd_mmbtu(nbp["ttf"], nbp["eurusd"])
    out["nbp_ttf"] = out["nbp_usd"] - out["ttf_usd"]
    t = wb.frame("ttf_m1_m2", "ttf", "ttf2")
    h = wb.frame("hh_m1_m2", "hh", "hh2")
    ph = wb.frame("ttf_phys_basis", "ttf_phys", "ttf")
    extra = pd.concat(
        [
            (t["ttf"] - t["ttf2"]).rename("ttf_m1_m2"),
            (h["hh"] - h["hh2"]).rename("hh_m1_m2"),
            (ph["ttf_phys"] - ph["ttf"]).rename("ttf_phys_basis"),
        ],
        axis=1,
        sort=True,
    )
    return out.join(extra, how="outer")


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "variable_netback":
            return sign_text(
                v,
                f"A US cargo into Europe clears its variable costs by {v:.2f} USD/MMBtu ({rank}): cargoes lift.",
                f"US cargoes to Europe are {-v:.2f} USD/MMBtu under water on variable costs ({rank}): cancellation zone.",
            )
        if metric == "full_margin":
            return sign_text(
                v,
                f"After tolling, US LNG to Europe earns {v:.2f} USD/MMBtu ({rank}).",
                f"After tolling, US LNG to Europe loses {-v:.2f} USD/MMBtu ({rank}); lifting still depends on the variable netback.",
            )
        if metric == "eua_gap":
            return sign_text(
                v,
                f"EUAs are {v:.1f} EUR/t above the coal-to-gas switching price ({rank}): gas runs ahead of coal.",
                f"EUAs are {-v:.1f} EUR/t below the switching price ({rank}): coal is cheaper to burn than gas.",
            )
        return sign_text(
            v,
            f"NBP trades {v:.2f} USD/MMBtu over TTF ({rank}): UK pulls gas from the Continent.",
            f"NBP trades {-v:.2f} USD/MMBtu under TTF ({rank}): UK exports gas to the Continent.",
        )

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """LNG netback, SRMC and switching, NBP−TTF and prompt spreads."""
    assert isinstance(params, GasPowerParams)
    p = params
    wb = Workbench(series)
    lng, sw, spreads = _lng(wb, p), _switching(wb, p), _spreads(wb)
    frames = {"lng": lng, "switching": sw, "spreads": spreads}
    where = {
        "variable_netback": ("lng", USD_MMBTU, "US LNG variable netback to Europe"),
        "full_margin": ("lng", USD_MMBTU, "US LNG full margin (after tolling)"),
        "eua_gap": ("switching", "EUR/t", "EUA vs coal-to-gas switching price"),
        "nbp_ttf": ("spreads", USD_MMBTU, "NBP − TTF"),
    }
    key, unit, headline = where[p.snapshot_metric]
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    kpis = [
        kpi("LNG variable netback", lng["variable_netback"], USD_MMBTU),
        kpi("LNG full margin", lng["full_margin"], USD_MMBTU),
        kpi("EUA − switching price", sw["eua_gap"], "EUR/t"),
        kpi("Clean spark − dark SRMC gap", sw["srmc_coal"] - sw["srmc_gas"], EUR_MWH_E),
        kpi("NBP − TTF", spreads["nbp_ttf"], USD_MMBTU),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, STATIC_WARNINGS)

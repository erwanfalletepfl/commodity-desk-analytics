# Bloomberg re-pull list

Things to fetch next time you are on the terminal. Pull `PX_LAST`, daily, full history, and
drop the result into `data/` as before; it gets converted into `standardized_data/` +
`config/tickers.json`. Last updated 2026-09-30 (dataset max date 2026-09-30).

## 1. Blocking: a calculation is cut short or hidden today

| What | Why | Pages affected |
|---|---|---|
| **TD3C FFA USD/MT** (M0, and M1 if available), refreshed past 2026-08-08 | Ends 2026-08-08. Also the Worldscale TD3C series rose ~19× in 2026 while USD/t rose ~2×: one of the two pulls is wrong, please check both | crude_flows: China arb, VLCC TCE, floating storage |
| **TC2 and TC14 in USD/MT** (Baltic/CME USD/t versions of the M1 FFAs) | Only Worldscale points are in the data and the flat rates are not public (see §4). A USD/t series removes the need for flat rates | products_arb: diesel arb, gasoline breakeven |
| **C5 FFA USD/MT M0** (W. Australia→Qingdao), refreshed | Ends 2026-08-07 | dry_bulk_iron: C3−C5 spread, Australia freight share |
| **SA1 / UK NBP**, refreshed, ideally a **month-ahead** NBP contract | Ends 2026-08-07; SA1 is a *seasonal* contract so NBP−TTF mixes tenors | gas_power: NBP−TTF |
| **TTFG1MON SONA Index**, refreshed | Ends 2026-08-07 | gas_power: TTF physical basis |
| **TD20 FFA (M0 and M1): check the unit** | Levels of 68–546 since 2023 (520 today) look like Worldscale points, not USD/t (a WAF→UKC rate is usually tens of USD/t). Shown only in the crude_flows freight panel | crude_flows: freight panel |
| **Continuous CBOT ethanol** (replacement for DL1) | DL1 stopped 2025-04-03; the Sep-26 single contract cannot replace a continuous series | vegoil_energy: ethanol crush |

No action needed: `US0003M Index` (LIBOR, discontinued, spliced into TSFR3M), `P8 FFA` (now a
comparison line only; Pmax Santos→N China is the freight input), `GX Very Low Sulphur Fuel
Oil…` (replaced by Singapore VLSFO Index), `US Gulf Coast Jet Fuel 54` spot/swap (replaced by
the USGC jet vs WTI crack).

## 2. Would replace ⚠ assumption parameters

| What | Replaces |
|---|---|
| Baltic TD3C TCE (USD/day) | VLCC voyage days, bunker use, port costs (crude_flows TCE) |
| USGC ULSD pipeline spot (Colonial) | `nyh_usgc_ulsd_diff_c_gal` (products_arb) |
| Eurobob oxy barges ARA | turns the gasoline breakeven into a real arb |
| LNG freight (Spark30 Atlantic or Baltic BLNG) | `shipping_usd_mmbtu` (gas_power) |
| DDGS price | `ddgs_credit_usd_bu` (vegoil_energy) |
| D4/D6 RINs, LCFS credit | makes BOHO net of credits |
| Warehouse / storage rates by commodity, if any exist as series | carry_monitor storage placeholders |

## 3. New analyses

| What | Enables |
|---|---|
| Platts JKM front month | US LNG netback to Asia vs Europe |
| German baseload power, front month | clean spark / dark spreads (today SRMC only) |
| QW2 (London white sugar 2nd month) | white premium on matched delivery months |
| SM2, BO2 | crush margin on deferred months |
| Continuous 65 % Fe iron ore | Vale grade premium in dry_bulk_iron |

## 4. Not on Bloomberg: user input

- **Worldscale flat rates for TC2 and TC14, 2023–2026** (USD/t at WS100), into
  `config/worldscale_flat_rates.yaml`. The official schedule is sold by the Worldscale
  Association and is not published on the open web; only percentage forecasts are public.
  Not needed if the USD/t series in §1 is pulled.

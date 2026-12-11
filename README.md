# Commodity Desk Analytics

**By Erwan Fallet**

A multi-page Streamlit app modelling the logic of a physical commodity trading desk: arbitrage
windows, processing margins, carry, regional premia and freight regimes. Every number carries its
unit, every assumption is flagged in the app, and every chart is explained where it is drawn.

## What's inside (13 monitors)

**Oil**
- **Crude arbs & floating storage**: WTI→Europe and WTI→China arbs, EFS, VLCC TCE, floating-storage margin.
- **Transatlantic products arb & cracks**: USGC→ARA diesel arb, gasoline breakeven, cracks, jet regrade.

**Gas & Power**
- **US LNG netback & EU fuel switching**: TTF vs Henry Hub netback, clean spark vs dark SRMC, coal-to-gas switching EUA.

**Ags & Softs**
- **China soy import crush vs US board crush**: Brazil-origin landed cost, buy windows, non-GMO premium.
- **Veg-oil ↔ energy nexus**: POGO, BOHO, soy/palm, ethanol crush.
- **Softs processing**: sugar white premium and refining margin, sugar vs ethanol parity, coffee and cocoa arbs.

**Cross-commodity**
- **Carry monitor**: % of full carry across 26 grain, softs and energy curve pairs.

**Metals & Freight**
- **Copper East-West arb**: SHFE-LME import arb, Yangshan premium lead-lag, US scrap-discount tightness.
- **Lithium conversion margin**: spodumene-to-carbonate converter P&L through the 2023-25 crash.
- **Aluminium premia & carry**: Rotterdam / US Midwest premia vs carry fair value, warehouse cash-and-carry.
- **Zinc smelter margin**: concentrate TC into a China custom-smelter margin cycle, acid-credit sensitivity.
- **Metals freight overlay**: Baltic vessel-class regimes as a scaler on the metals freight legs.
- **Iron ore freight**: Brazil (C3) vs Australia (C5) freight and FOB netbacks.

## Run it

```bash
uv sync
uv run streamlit run app/main.py
```

Or with pip: `pip install -r requirements.txt && streamlit run app/main.py`.

## Layout

- `app/main.py`: entry point, navigation.
- `src/cdesk/`: data layer, core conversions and statistics, the energy/ags/cross-commodity
  projects (auto-discovered plugins) and the UI kit.
- `src/cdesk/metals/`: the metals monitors (copper, lithium, aluminium, zinc, freight overlay).
- `standardized_data/`, `metals_data/`: Bloomberg exports, one CSV per ticker.
- `config/`: ticker catalog, data overrides, default parameters.
- `docs/`: metals methodology and assumptions, data to re-pull.

## Tests

```bash
uv run pytest
```

© Erwan Fallet

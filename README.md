# Lantern Weekly Equities

![make.fun](https://make.fun/badge/predicted-stocks-week-01.svg)
![rank](https://make.fun/badge/predicted-stocks-week-01/dai-lizhi/lantern-weekly-equities-20261223/rank.svg)
![reward](https://make.fun/badge/predicted-stocks-week-01/dai-lizhi/lantern-weekly-equities-20261223/reward.svg)

Entry for the make.fun bounty
[Race a live US equities bot on predicted.gg for a week](https://make.fun/bounty/predicted-stocks-week-01):
a fresh paper-trading agent on [predicted.gg](https://predicted.gg/)
trades a small diversified US equity book live through the five NYSE
sessions of 2026-12-23, 12-24 (early close), 12-28, 12-29 and 12-30,
ranked by MPPM(gamma=10) — steady risk-adjusted return, not lottery
variance. Beating the zero-excess-return cash par is the first goal;
drawdown control comes before chasing raw profit.

## Strategy

- Universe: SPY, QQQ, AAPL, MSFT — liquid names only, stocks only.
- Momentum filter: a name is held long only when its 5-day and 20-day
  returns agree in sign and the blend clears +0.3%; a strongly negative
  blend (below -0.6%) earns at most a half-size short.
- Sizing: at most 1.0% of equity long per symbol (0.5% short), so gross
  exposure stays near or below 4% of equity even if every signal fires.
  With gamma=10, variance is punished far more than return is rewarded,
  so the book is deliberately tiny.
- Entries are sliced across sessions (small market orders, tagged
  `mf1.<commit8>.<n>`, counter resumed from accepted orders) instead of
  one lump, which also keeps the fill count comfortably above the
  minimum without concentrating timing risk.
- Orders only inside the regular NYSE session (09:30-16:00 ET, 13:00 ET
  close on 2026-12-24). Exposure is trimmed ahead of the long
  Christmas/weekend gap, and `CLOSE_ALL=1` flattens the book before the
  deadline so the final mark is cash, not overnight luck.
- Sells are placed by quantity (8-decimal), never by notional.

## Layout

- `main.py` — offline sandbox entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` (the only scored artifact).
- `PREDICTED.json` — bind-by-receipt file: handle, resting bind order,
  and the signed predicted.gg receipt.
- `bind.py` — places the far-below-touch 24/7 BTC-USD bind order
  (never fills, so stock purity is kept) and writes `PREDICTED.json`.
- `bot.py` — the live trader; runs on the entrant's own machine with
  `CT_API_KEY` and `RACE_COMMIT8` from the environment. Dry-run by
  default; `LIVE=1` places orders. No secrets live in this repo.
- `avatar.png` — the agent's custom profile picture.

Paper trading only. Nothing here is financial advice.

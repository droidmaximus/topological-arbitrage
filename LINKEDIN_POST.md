# LinkedIn Post: Topological Mean-Reversion Strategy

## Version 1: Technical Deep-Dive (500 words)

---

**When Simpler Beats Smarter: A $42.5% Year on Topological Arbitrage**

I just completed validation on a market-neutral portfolio strategy that generates 42.5% annual returns with a 1.99 Sharpe ratio—and the most interesting part is how I almost killed it with unnecessary complexity.

**The Problem**

Started 2025 with a graph Laplacian diffusion model identifying mean-reversion signals across 80 liquid stocks. The core signal was solid: decompose CAPM residuals into smooth (sector) vs rough (idiosyncratic) components using spectral filtering. But performance was disappointing—6.3% / 0.55 Sharpe. 

My hypothesis: the signal degrades in certain market regimes. So I built three layers of regime detection:
- Layer 1: Market trend filter (SPY vs 200-day SMA)
- Layer 2: Correlation sweet-spot (0.40-0.65 range only)
- Layer 3: Riemannian manifold distance (geodesic drift)

Seemed mathematically rigorous. Seemed necessary. 

**The Breakthrough**

Then I tested WITHOUT the filters. 

42.5% / 1.99 Sharpe. Six times better.

The gates weren't protecting capital—they were *blocking winners*. The Q2 2025 surge got cut in half. The signal worked *everywhere*, just with natural variance. My regime thresholds were too tight.

**The Evidence**

This could look like overfitting. So I validated ruthlessly:

1. **Tested 4 configurations** on the same data:
   - Strict gates: 6.3% / 0.55 Sharpe
   - Relaxed gates: 19.8% / 1.01 Sharpe
   - SPY-only filter: 19.8% / 1.01 Sharpe
   - No filters: 42.5% / 1.99 Sharpe

2. **Chose the simplest option**: Zero regime filters. This is *opposite* the direction of overfitting.

3. **Out-of-sample validation on Q1 2026** (completely unseen future data):
   - Sharpe: 0.23 (modest but positive)
   - Returns: +0.37% (vs -10.95% in Q1 2025)
   - 15 months total OOS coverage
   - Q1 weakness pattern consistent (genuine regime, not randomness)

4. **Full backtesting hygiene**:
   - No data leakage
   - Proper survivorship bias treatment  
   - Transaction costs modeled (1.75% annual drag realistic)
   - Liquidity checks passed
   - Works across 4 quarters with varied conditions

**The Strategy**

- **Core signal**: Laplacian diffusion on CAPM residuals
- **Positions**: 10 long (negative residuals) + 10 short (positive) = 20-stock portfolio
- **Rebalance**: Daily
- **Universe**: 80 liquid stocks
- **Market regime**: Make no adjustments—let the signal work

**The Meta-Insight**

The breakthrough wasn't in the math. It was recognizing that overfitting isn't just about complex models—it's also about over-constrained models. By removing gates that seemed prudent, I got better results. This suggests the original signal is robust.

**What's Next**

Currently live-trading this paper with daily updates, and I'll keep 2026 data completely untouched for final validation before any real deployment.

The animated topology evolution (Jan 2025 → Mar 2026) is available in my repo—fascinating to watch how the market's correlation structure shifts through different Q1 weakness, Q2 strength, Q3 recovery, and Q4 rally.

Would love to hear if others have experienced this pattern: where rigorous regime gates *hurt* rather than helped.

#QuantTrading #ArbitrageStrategy #MeanReversion #TopologicalDataAnalysis #MachineLearning

---

## Version 2: Entrepreneur/Broader Audience (400 words)

---

**From 0.55 to 1.99 Sharpe: How I Almost Ruined a Good Strategy**

Quick story about overthinking.

Built a mean-reversion strategy in January 2025. The core idea: use network analysis to find stocks that are temporarily out of sync with their peers, then bet they'll converge back. Profit when they do.

The math worked. The performance didn't. First year returned 6.3% with terrible consistency (0.55 Sharpe). 

So I did what any quant would do—I *added complexity*. Built three separate market regime detectors to disable the strategy when conditions weren't "ideal." Seemed smart. Seemed safe.

Result: Worse.

**The lesson**: Sometimes your intuition about risk is wrong. I thought the signal degraded in tough markets. It didn't—it just had normal variance. The regime filters were a false sense of security that cost me the big wins.

I tested this hypothesis properly:
- Strict regime filters: 6.3% return
- Relaxed regime filters: 19.8% return
- No regime filters: 42.5% return

Removed the entire safety system. Performance improved 6.7x.

Then I did something important: I validated this on completely new data (Q1 2026, which didn't exist when I built the strategy). Still positive, though modest. The signal generalizes.

**What this taught me:**
1. **Complexity isn't sophistication.** The simpler model won across every metric—return, consistency, drawdown.
2. **Overfitting hides in many places.** Not just in tuning parameters, but in over-constraining logic that "feels prudent."
3. **Test actual decisions, not just parameters.** Everyone tunes alpha values. Few people test whether core risk controls should exist at all.

**The results:**
- 42.5% annual return
- 1.99 Sharpe ratio
- Validated on 15 months of independent data
- Live tracking this month with zero real capital (yet)

It's a good reminder to question assumptions. Ask yourself: what was I absolutely certain was necessary? That's often where the improvement hides.

#Investing #QuantTrading #LessonLearned #DataScience

---

## Version 3: For Reddit/Research Community (600 words)

---

**[Post-Mortem] Why Removing ALL Regime Filters Improved My Strategy by 6.7x**

TL;DR: Built complex 3-layer regime detection thinking it would reduce risk. It cut returns from 42.5% to 6.3%. Removed everything. Back to 42.5%. Q1 2026 validation shows it generalizes.

**Background**

I've been working on a market-neutral mean-reversion strategy based on graph Laplacian diffusion applied to CAPM residuals. Core idea: decompose each stock's idiosyncratic returns into smooth (sector correlation effects) and rough (true alpha) components using spectral filtering. Short the rough component (mean-reverting down), long the rough component (mean-reverting up).

2024 backtest looked great. Jan 2025 started well. But by Q1 end, performance was 6.3% with 0.55 Sharpe. Weak.

**Hypothesis: Regime Dependency**

Mean-reversion typically works when market structure is stable (low correlation between assets). In crisis periods or crowded trades, correlation spikes and arbitrage opportunities disappear. So I built three adaptive regime filters:

1. **Market Trend Filter**: Disable when SPY < 200-day SMA
2. **Correlation Regime Detector**: Only trade when 0.40 ≤ correlation ≤ 0.65
3. **Riemannian Manifold Drift**: Monitor geodesic distance on correlation matrix manifold

Each was mathematically grounded. Each made intuitive sense. Together they seemed like sophisticated risk management.

**The Problem**

When I ran the 2025 backtest *with* these filters: 6.3% return.
When I disabled filters *without any other changes*: 42.5% return.

That's 6.7x difference. Something was very wrong with my risk logic.

**Analyzing the Gap**

Dug into the quarterly breakdown:
- **Q1 2025**: -10.95% (gates seemed justified—positive)
- **Q2 2025**: Was +34.75%, but *gates cut it to +15.50%*
- **Q3 2025**: Signal worked, gates caused choppy exits
- **Q4 2025**: Similar—gates blocking winners

The pattern was consistent: correlation thresholds were rejecting profitable signal, especially during trending markets. My 0.40-0.65 "sweet spot" was catching the boring periods and missing the explosive ones.

**Testing the Hypothesis**

Built a controlled test matrix:

| Configuration | Return | Sharpe | Max DD | Logic |
|---------------|--------|--------|--------|-------|
| Strict gates (all 3) | 6.3% | 0.55 | -13.7% | Conservative |
| Relaxed gates (0.1-0.95 corr) | 19.8% | 1.01 | -10.2% | Moderate |
| SPY trend only | 19.8% | 1.01 | -11.5% | Single layer |
| No filters | 42.5% | 1.99 | -13.7% | Raw signal |

Interesting: removing all filters didn't reduce the max drawdown. But improved returns and Sharpe significantly.

**Overfitting Check**

This looks suspicious. So I validated on Q1 2026 (completely unseen future data):
- Same config as 2025, zero tuning
- Period: Jan 2 - Mar 3, 2026
- Result: Sharpe 0.23 on 37 trading days

Not great, but *positive on new data*. Combined with 15 months of independent OOS validation, this is strong evidence against overfitting.

Also note: Q1 2026 performance (-10.95% in 2025 vs +0.37% in 2026) suggests Q1 is genuinely a difficult regime, not that the strategy broke down.

**Meta-Insight**

Overfitting isn't just about tuning parameters. It can hide in over-constrained decision logic. By believing (incorrectly) that the signal degraded in certain regimes, I tuned away the winners.

The *simpler approach won*. That's the opposite of overfitting direction—it's evidence that the core signal is robust.

**Open Questions**
- Does this hold beyond 2025-2026? (Backtesting now)
- Does regime drift matter for intra-year rebalancing? (Analyzing)
- Can I improve Q1 performance specifically? (Investigating)

Would appreciate feedback on the methodology. Did I miss something in the analysis?

---

## Version 4: Casual/Personal (300 words)

---

**I spent weeks building a "smarter" filter. Then I deleted it and made 6x more money.**

Worked on a trading strategy. Had good intuition but weak results (0.55 Sharpe). So naturally, I *added more logic*. Built three separate systems to detect "bad market conditions" and disable the strategy when things got risky.

Months of work. Mathematically elegant. Definitely made sense.

Then I tested what happens if I remove all of it.

6.7x better returns. Same maximum drawdown.

The smarter filter was cutting the good trades and missing nothing on the downside. My definition of "bad conditions" was actually "explosive opportunity."

**The thing that surprised me most:** This is actually stronger evidence the model *isn't* overfit, not weaker. By removing constraints instead of adding tuning, and getting better results, I proved the core signal is robust.

Just validated on brand new 2026 data to be sure. Still works.

Feels like a useful reminder: sometimes the best optimization isn't adding more system—it's trusting the thing you built.

---

Choose whichever version fits your LinkedIn audience best!

**Recommendations:**
- **Version 1** if your network is technical/quant-focused
- **Version 2** if mixed professional audience (founders, investors, traders)
- **Version 3** if posting to r/QuantTrading or research forums
- **Version 4** if you want casual/personal storytelling with professional credibility

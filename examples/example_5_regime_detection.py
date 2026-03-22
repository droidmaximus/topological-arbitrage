"""
Example 5: Regime Detection Testing
====================================

See what the 3-layer regime detection system thinks about a specific date.
Just run: python examples/example_5_regime_detection.py
"""

from market_trend_filter import MarketTrendFilter
from correlation_regime import CorrelationRegimeDetector
from riemannian_regime import RiemannianRegimeDetector

# Test date: June 15, 2025 (during favorable Q2 period)
test_date = '2025-06-15'

print("\n" + "="*70)
print(f"REGIME DETECTION ANALYSIS: {test_date}")
print("="*70)

# Layer 1: Market Trend
print("\nLayer 1: MARKET TREND FILTER (SPY vs 200-day SMA)")
print("-"*70)
trend = MarketTrendFilter()
try:
    trend_result = trend.get_regime(reference_date=test_date)
    print(f"State:     {trend_result['state'].upper()}")
    print(f"SPY vs SMA200: {trend_result.get('distance_pct', 'N/A'):.2f}%")
    print(f"Long Exposure:  {trend_result.get('long', 'N/A'):>5.1%}")
    print(f"Short Exposure: {trend_result.get('short', 'N/A'):>5.1%}")
except Exception as e:
    print(f"Could not load trend data: {e}")

# Layer 2: Correlation Regime
print("\nLayer 2: CORRELATION REGIME (Sweet-Spot: 0.40-0.65)")
print("-"*70)
corr_detector = CorrelationRegimeDetector()
try:
    corr_result = corr_detector.get_regime(reference_date=test_date)
    print(f"Regime:           {corr_result.get('regime', 'N/A')}")
    print(f"Mean Correlation: {corr_result.get('mean_correlation', 'N/A'):.3f}")
    print(f"Long Exposure:    {corr_result.get('long', 'N/A'):>5.1%}")
    print(f"Short Exposure:   {corr_result.get('short', 'N/A'):>5.1%}")
except Exception as e:
    print(f"Could not load correlation data: {e}")

# Layer 3: Riemannian Drift
print("\nLayer 3: RIEMANNIAN MANIFOLD (Geodesic Drift)")
print("-"*70)
riem_detector = RiemannianRegimeDetector()
try:
    riem_result = riem_detector.get_regime(reference_date=test_date)
    print(f"Regime:         {riem_result.get('regime', 'N/A')}")
    print(f"Manifold Drift: {riem_result.get('drift', 'N/A'):.3f}")
    print(f"Long Exposure:  {riem_result.get('long', 'N/A'):>5.1%}")
    print(f"Short Exposure: {riem_result.get('short', 'N/A'):>5.1%}")
except Exception as e:
    print(f"Could not load Riemannian data: {e}")

# Combined
print("\nCOMBINED EXPOSURE (Multiply all three layers)")
print("-"*70)
try:
    combined_long = trend_result.get('long', 1) * corr_result.get('long', 1) * riem_result.get('long', 1)
    combined_short = trend_result.get('short', 1) * corr_result.get('short', 1) * riem_result.get('short', 1)
    print(f"Final Long Exposure:  {combined_long:>5.1%}")
    print(f"Final Short Exposure: {combined_short:>5.1%}")
    
    if combined_long == 0 or combined_short == 0:
        print("\n⚠️  At least one layer signals HOSTILE regime")
        print("    → Strategy would move to 100% CASH")
    else:
        print("\n✅ All layers agree: DEPLOY POSITIONS")
except Exception as e:
    print(f"Could not combine results: {e}")

print("="*70 + "\n")

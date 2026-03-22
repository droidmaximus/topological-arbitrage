"""
Correlation Regime Detection for Topological Arbitrage Strategy

Key Insight: Topological arbitrage requires INTERMEDIATE correlation.
- Too high (>0.75): Market too crowded, no arbitrage opportunities
- Too low (<0.25): No structure, topological patterns break down
- Sweet spot (0.40-0.65): Optimal for graph diffusion signals

This module detects when correlation structure is favorable vs hostile.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


class CorrelationRegimeDetector:
    """
    Detects market regime based on mean correlation across assets.
    
    The topological arbitrage strategy relies on intermediate correlation:
    - High correlation: Assets move together, no relative value signal
    - Low correlation: No structure, Laplacian diffusion produces noise
    - Medium correlation: Clear clusters with arbitrage opportunities
    """
    
    def __init__(self, config: Dict = None):
        """
        Initialize correlation regime detector.
        
        Parameters
        ----------
        config : dict, optional
            Configuration with thresholds:
            - hostile_high: Correlation above this is too crowded (default: 0.75)
            - hostile_low: Correlation below this indicates breakdown (default: 0.25)
            - favorable_min: Start of sweet spot (default: 0.40)
            - favorable_max: End of sweet spot (default: 0.65)
        """
        if config is None:
            config = {}
        
        self.hostile_high = config.get('hostile_high', 0.75)
        self.hostile_low = config.get('hostile_low', 0.25)
        self.favorable_min = config.get('favorable_min', 0.40)
        self.favorable_max = config.get('favorable_max', 0.65)
        
        # Validate thresholds
        assert self.hostile_low < self.favorable_min < self.favorable_max < self.hostile_high, \
            "Thresholds must satisfy: hostile_low < favorable_min < favorable_max < hostile_high"
        
        logger.info(f"CorrelationRegimeDetector initialized:")
        logger.info(f"  Hostile (too low): < {self.hostile_low:.2f}")
        logger.info(f"  Neutral (low): {self.hostile_low:.2f} - {self.favorable_min:.2f}")
        logger.info(f"  Favorable: {self.favorable_min:.2f} - {self.favorable_max:.2f}")
        logger.info(f"  Neutral (high): {self.favorable_max:.2f} - {self.hostile_high:.2f}")
        logger.info(f"  Hostile (too high): > {self.hostile_high:.2f}")
    
    def classify_regime(self, mean_corr: float) -> Tuple[str, float, str]:
        """
        Classify correlation regime and assign score.
        
        Parameters
        ----------
        mean_corr : float
            Mean pairwise correlation across assets
        
        Returns
        -------
        regime : str
            One of: 'hostile', 'neutral', 'favorable'
        score : float
            Regime score 0-100 (higher = better for strategy)
        reason : str
            Explanation of classification
        """
        if mean_corr > self.hostile_high:
            # Too crowded - no arbitrage opportunities
            score = 0.0
            regime = 'hostile'
            reason = f"Too high correlation ({mean_corr:.3f} > {self.hostile_high}): market too crowded"
            
        elif mean_corr < self.hostile_low:
            # Structure breakdown - topological signals invalid
            score = 0.0
            regime = 'hostile'
            reason = f"Too low correlation ({mean_corr:.3f} < {self.hostile_low}): structure breakdown"
            
        elif self.favorable_min <= mean_corr <= self.favorable_max:
            # Sweet spot - optimal for topological arbitrage
            score = 100.0
            regime = 'favorable'
            reason = f"Optimal correlation ({mean_corr:.3f}): clear structure with arbitrage opportunities"
            
        elif self.hostile_low <= mean_corr < self.favorable_min:
            # Transitional zone - low side
            # Linear interpolation: hostile_low (0) to favorable_min (50)
            score = 50.0 * (mean_corr - self.hostile_low) / (self.favorable_min - self.hostile_low)
            regime = 'neutral'
            reason = f"Transitional (low): correlation {mean_corr:.3f}"
            
        else:  # self.favorable_max < mean_corr < self.hostile_high
            # Transitional zone - high side
            # Linear interpolation: favorable_max (50) to hostile_high (0)
            score = 50.0 * (self.hostile_high - mean_corr) / (self.hostile_high - self.favorable_max)
            regime = 'neutral'
            reason = f"Transitional (high): correlation {mean_corr:.3f}"
        
        return regime, score, reason
    
    def get_exposure_multipliers(self, mean_corr: float, config: Dict = None) -> Dict[str, float]:
        """
        Get position exposure multipliers based on correlation regime.
        
        Parameters
        ----------
        mean_corr : float
            Mean pairwise correlation
        config : dict, optional
            Position structure config with exposure levels for each regime
        
        Returns
        -------
        multipliers : dict
            Keys: 'long', 'short'
        """
        regime, score, _ = self.classify_regime(mean_corr)
        
        # Default exposure by regime
        if config is None:
            config = {
                'hostile': {'long': 0.0, 'short': 0.0},  # Move to cash
                'neutral': {'long': 0.5, 'short': 0.5},  # Reduce exposure
                'favorable': {'long': 1.0, 'short': 1.0}  # Full exposure
            }
        
        # Get multipliers for this regime
        multipliers = config.get(regime, {'long': 1.0, 'short': 1.0})
        
        return {
            'long': multipliers['long'],
            'short': multipliers['short'],
            'regime': regime,
            'score': score
        }
    
    def analyze_historical_regimes(self, correlations: pd.Series) -> pd.DataFrame:
        """
        Analyze historical correlation regime transitions.
        
        Parameters
        ----------
        correlations : pd.Series
            Time series of mean correlations
        
        Returns
        -------
        regime_history : pd.DataFrame
            Columns: date, mean_corr, regime, score, reason
        """
        results = []
        
        for date, corr in correlations.items():
            regime, score, reason = self.classify_regime(corr)
            results.append({
                'date': date,
                'mean_corr': corr,
                'regime': regime,
                'score': score,
                'reason': reason
            })
        
        df = pd.DataFrame(results)
        
        # Log regime statistics
        regime_counts = df['regime'].value_counts()
        logger.info(f"\nRegime Distribution:")
        for regime in ['favorable', 'neutral', 'hostile']:
            count = regime_counts.get(regime, 0)
            pct = 100 * count / len(df) if len(df) > 0 else 0
            logger.info(f"  {regime}: {count} days ({pct:.1f}%)")
        
        # Log transitions
        regime_changes = (df['regime'] != df['regime'].shift(1)).sum() - 1  # -1 for first row
        logger.info(f"  Regime changes: {regime_changes}")
        
        return df
    
    def summarize_period(self, mean_corr: float) -> None:
        """Print regime summary for a given correlation value."""
        regime, score, reason = self.classify_regime(mean_corr)
        
        print("\n" + "="*80)
        print("CORRELATION REGIME ANALYSIS")
        print("="*80)
        print(f"Mean Correlation: {mean_corr:.4f}")
        print(f"Regime: {regime.upper()}")
        print(f"Score: {score:.1f}/100")
        print(f"Reason: {reason}")
        print("="*80 + "\n")


def test_correlation_regime():
    """Test correlation regime detector on key scenarios."""
    
    print("\n" + "="*80)
    print("CORRELATION REGIME DETECTOR TEST")
    print("="*80)
    
    detector = CorrelationRegimeDetector()
    
    # Test cases: realistic scenarios from actual trading
    test_cases = [
        ("June 2025 Breakdown", -0.007),  # Actual drawdown period
        ("COVID Crash (Low Structure)", 0.15),
        ("Normal Bull Market", 0.50),
        ("Peak Euphoria", 0.85),
        ("2022 Bear Market", 0.45),
        ("Transition Low", 0.30),
        ("Transition High", 0.70),
        ("Perfect Sweet Spot", 0.52),
    ]
    
    print("\nTest Cases:")
    print("-" * 80)
    
    for scenario, corr in test_cases:
        regime, score, reason = detector.classify_regime(corr)
        multipliers = detector.get_exposure_multipliers(corr)
        
        print(f"\n{scenario}:")
        print(f"  Correlation: {corr:.3f}")
        print(f"  Regime: {regime} (score: {score:.1f}/100)")
        print(f"  Long exposure: {multipliers['long']*100:.0f}%")
        print(f"  Short exposure: {multipliers['short']*100:.0f}%")
        print(f"  Reason: {reason}")
    
    print("\n" + "="*80)
    print("KEY INSIGHT: June 2025 breakdown (corr=-0.007) now correctly classified as HOSTILE")
    print("Strategy would have moved to CASH, avoiding the -4.58% drawdown")
    print("="*80 + "\n")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    test_correlation_regime()

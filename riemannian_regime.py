"""
Riemannian Manifold Regime Detection for Topological Arbitrage Strategy

Key Insight: Correlation matrices are SPD matrices that live on a Riemannian manifold.
Euclidean distance is geometrically incorrect - we need geodesic distance (AIRM).

This module detects regime shifts by measuring:
1. Manifold Drift: Geodesic distance from current correlation to baseline (Frechet mean)
2. Cluster Stability: How consistent correlation clusters are over time

Layer 5 of multi-layer regime detection system.
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional, List
import logging
from riemannian_geometry import (
    airm_distance,
    frechet_mean,
    riemannian_kmeans,
    cluster_stability_score,
    regularize_spd
)

logger = logging.getLogger(__name__)


class RiemannianRegimeDetector:
    """
    Detects market regime using Riemannian geometry on correlation manifold.
    
    Two detection methods:
    1. **Manifold Drift**: Distance from current correlation to baseline (Frechet mean)
    2. **Cluster Stability**: Consistency of correlation clusters (fast vs slow window)
    
    Complements correlation regime detector (Layer 2) with geometrically correct distances.
    """
    
    def __init__(self, config: Dict = None):
        """
        Initialize Riemannian regime detector.
        
        Parameters
        ----------
        config : dict, optional
            Configuration with thresholds:
            - favorable_baseline_path: Path to favorable baseline .npz file (optional)
            - baseline_window: Days for baseline Frechet mean (default: 60)
            - fast_window: Days for fast cluster (default: 20)
            - slow_window: Days for slow cluster (default: 60)
            - drift_favorable: Max drift for favorable regime (default: 0.5)
            - drift_hostile: Min drift for hostile regime (default: 1.0)
            - stability_favorable: Min stability for favorable (default: 0.7)
            - stability_hostile: Max stability for hostile (default: 0.5)
            - n_clusters: Number of clusters for K-Means (default: 5)
        """
        if config is None:
            config = {}
        
        self.baseline_window = config.get('baseline_window', 60)
        self.fast_window = config.get('fast_window', 20)
        self.slow_window = config.get('slow_window', 60)
        
        self.drift_favorable = config.get('drift_favorable', 0.5)
        self.drift_hostile = config.get('drift_hostile', 1.0)
        
        self.stability_favorable = config.get('stability_favorable', 0.7)
        self.stability_hostile = config.get('stability_hostile', 0.5)
        
        self.n_clusters = config.get('n_clusters', 5)
        
        # Cache
        self.correlation_history = []
        
        # Load favorable baseline if provided
        self.favorable_baseline = None
        self.baseline_tickers = None
        self.baseline_metadata = {}
        baseline_path = config.get('favorable_baseline_path')
        if baseline_path:
            try:
                data = np.load(baseline_path, allow_pickle=True)
                self.favorable_baseline = regularize_spd(data['baseline'])
                
                # Load metadata
                if 'tickers' in data:
                    self.baseline_tickers = data['tickers'].tolist() if hasattr(data['tickers'], 'tolist') else list(data['tickers'])
                if 'min_corr' in data:
                    self.baseline_metadata['min_corr'] = float(data['min_corr'])
                if 'max_corr' in data:
                    self.baseline_metadata['max_corr'] = float(data['max_corr'])
                if 'n_samples' in data:
                    self.baseline_metadata['n_samples'] = int(data['n_samples'])
                if 'date_range' in data:
                    self.baseline_metadata['date_range'] = data['date_range']
                
                logger.info(f"  Loaded favorable baseline from {baseline_path}")
                logger.info(f"  Baseline shape: {self.favorable_baseline.shape}")
                if self.baseline_tickers:
                    logger.info(f"  Baseline tickers: {len(self.baseline_tickers)}")
                if 'date_range' in self.baseline_metadata:
                    logger.info(f"  Baseline period: {self.baseline_metadata['date_range'][0]} to {self.baseline_metadata['date_range'][1]}")
                if 'n_samples' in self.baseline_metadata:
                    logger.info(f"  Baseline samples: {self.baseline_metadata['n_samples']} correlation matrices")
                
                # Validation warnings
                if not self.baseline_tickers:
                    logger.warning(f"  ⚠ Baseline has no ticker list (old format) - may encounter dimension mismatches")
                
            except Exception as e:
                logger.warning(f"  Failed to load favorable baseline: {e}")
                logger.warning(f"  Will use rolling history as fallback")
        
        # Drift statistics tracking
        self.drift_history = []
        
        logger.info(f"RiemannianRegimeDetector initialized:")
        logger.info(f"  Baseline Mode: {'Favorable (fixed)' if self.favorable_baseline is not None else 'Rolling history'}")
        logger.info(f"  Baseline Window: {self.baseline_window} days")
        logger.info(f"  Fast/Slow Windows: {self.fast_window}/{self.slow_window} days")
        logger.info(f"  Drift Thresholds: Favorable<{self.drift_favorable}, Hostile>{self.drift_hostile}")
        logger.info(f"  Stability Thresholds: Favorable>{self.stability_favorable}, Hostile<{self.stability_hostile}")
    
    def add_correlation(self, corr_matrix: np.ndarray):
        """Add correlation matrix to history."""
        self.correlation_history.append(regularize_spd(corr_matrix))
    
    def compute_manifold_drift(
        self,
        current_corr: np.ndarray,
        recent_history: Optional[List[np.ndarray]] = None
    ) -> Tuple[float, np.ndarray]:
        """
        Compute geodesic distance from current correlation to baseline.
        
        If favorable_baseline is loaded, measures distance from favorable regime.
        Otherwise, computes Frechet mean from recent rolling history.
        
        Parameters
        ----------
        current_corr : np.ndarray
            Current correlation matrix
        recent_history : List[np.ndarray], optional
            Recent correlation history (if None, uses cached history)
        
        Returns
        -------
        drift : float
            Geodesic distance (AIRM) from current to baseline
        baseline : np.ndarray
            Baseline Frechet mean (either favorable baseline or rolling mean)
        """
        # Use favorable baseline if available
        if self.favorable_baseline is not None:
            baseline = self.favorable_baseline
            drift = airm_distance(regularize_spd(current_corr), baseline)
            return drift, baseline
        
        # Fallback: compute from rolling history
        if recent_history is None:
            if len(self.correlation_history) < self.baseline_window:
                # Not enough history: use current as baseline
                return 0.0, regularize_spd(current_corr)
            recent_history = self.correlation_history[-self.baseline_window:]
        
        # Compute Frechet mean (geometric center on manifold)
        baseline, info = frechet_mean(recent_history, max_iter=50, tol=1e-6)
        
        if not info['converged']:
            grad_norm = info['gradient_norm']
            logger.warning(f"Frechet mean did not converge (grad_norm={grad_norm:.6f})")
        
        # Compute geodesic distance
        drift = airm_distance(regularize_spd(current_corr), baseline)
        
        return drift, baseline
    
    def compute_cluster_stability(
        self,
        recent_history: Optional[List[np.ndarray]] = None
    ) -> Tuple[float, np.ndarray, np.ndarray]:
        """
        Compute cluster stability between fast and slow windows.
        
        Parameters
        ----------
        recent_history : List[np.ndarray], optional
            Recent correlation history (if None, uses cached history)
        
        Returns
        -------
        stability : float
            Stability score (0-1, higher = more stable)
        labels_fast : np.ndarray
            Cluster labels from fast window
        labels_slow : np.ndarray
            Cluster labels from slow window
        """
        if recent_history is None:
            if len(self.correlation_history) < self.slow_window:
                # Not enough history
                return 1.0, np.array([]), np.array([])
            recent_history = self.correlation_history
        
        if len(recent_history) < self.slow_window:
            return 1.0, np.array([]), np.array([])
        
        # Split into fast and slow windows
        fast_history = recent_history[-self.fast_window:]
        slow_history = recent_history[-self.slow_window:]
        
        # Cluster both windows
        try:
            labels_fast, _, _ = riemannian_kmeans(
                fast_history,
                k=self.n_clusters,
                max_iter=50,
                random_state=42
            )
            
            labels_slow, _, _ = riemannian_kmeans(
                slow_history,
                k=self.n_clusters,
                max_iter=50,
                random_state=42
            )
            
            # Compare only overlapping samples
            overlap_size = min(len(labels_fast), len(labels_slow))
            labels_fast_overlap = labels_fast[-overlap_size:]
            labels_slow_overlap = labels_slow[-overlap_size:]
            
            # Compute stability
            stability = cluster_stability_score(labels_fast_overlap, labels_slow_overlap)
            
            return stability, labels_fast, labels_slow
            
        except Exception as e:
            logger.warning(f"Cluster stability computation failed: {e}")
            return 1.0, np.array([]), np.array([])
    
    def classify_regime(
        self,
        current_corr: np.ndarray,
        method: str = 'drift'
    ) -> Tuple[str, float, str]:
        """
        Classify correlation regime using Riemannian geometry.
        
        Parameters
        ----------
        current_corr : np.ndarray
            Current correlation matrix
        method : str
            'drift' (manifold drift) or 'stability' (cluster stability)
        
        Returns
        -------
        regime : str
            One of: 'hostile', 'neutral', 'favorable'
        score : float
            Regime score 0-100 (higher = better for strategy)
        reason : str
            Explanation of classification
        """
        # Add to history
        self.add_correlation(current_corr)
        
        if method == 'drift':
            return self._classify_by_drift(current_corr)
        elif method == 'stability':
            return self._classify_by_stability()
        else:
            raise ValueError(f"Unknown method: {method}. Use 'drift' or 'stability'")
    
    def _classify_by_drift(self, current_corr: np.ndarray) -> Tuple[str, float, str]:
        """Classify regime based on manifold drift."""
        drift, baseline = self.compute_manifold_drift(current_corr)
        
        # Track drift statistics
        self.drift_history.append(drift)
        
        # Log extreme drifts for threshold calibration
        if drift > self.drift_hostile * 5:
            logger.warning(f"  ⚠ EXTREME DRIFT: {drift:.3f} ({drift/self.drift_hostile:.1f}x hostile threshold)")
            logger.warning(f"  Consider recalibrating thresholds or regenerating baseline")
        
        if drift < self.drift_favorable:
            # Low drift: structure is stable
            score = 100.0
            regime = 'favorable'
            reason = f"Low manifold drift ({drift:.3f} < {self.drift_favorable}): stable correlation structure"
            
        elif drift > self.drift_hostile:
            # High drift: rapid structural change
            score = 0.0
            regime = 'hostile'
            reason = f"High manifold drift ({drift:.3f} > {self.drift_hostile}): correlation structure changing rapidly"
            
        else:
            # Transitional zone: linear interpolation
            normalized = (drift - self.drift_favorable) / (self.drift_hostile - self.drift_favorable)
            score = 100.0 * (1.0 - normalized)
            regime = 'neutral'
            reason = f"Transitional drift ({drift:.3f}): moderate structural change"
        
        return regime, score, reason
    
    def _classify_by_stability(self) -> Tuple[str, float, str]:
        """Classify regime based on cluster stability."""
        stability, _, _ = self.compute_cluster_stability()
        
        if stability > self.stability_favorable:
            # High stability: clusters are consistent
            score = 100.0
            regime = 'favorable'
            reason = f"High cluster stability ({stability:.3f} > {self.stability_favorable}): consistent groupings"
            
        elif stability < self.stability_hostile:
            # Low stability: clusters are reorganizing
            score = 0.0
            regime = 'hostile'
            reason = f"Low cluster stability ({stability:.3f} < {self.stability_hostile}): clusters reorganizing"
            
        else:
            # Transitional zone
            normalized = (stability - self.stability_hostile) / (self.stability_favorable - self.stability_hostile)
            score = 100.0 * normalized
            regime = 'neutral'
            reason = f"Transitional stability ({stability:.3f}): moderate consistency"
        
        return regime, score, reason
    
    def get_exposure_multipliers(
        self,
        current_corr: np.ndarray,
        method: str = 'drift',
        config: Dict = None
    ) -> Dict[str, float]:
        """
        Get position exposure multipliers based on Riemannian regime.
        
        Parameters
        ----------
        current_corr : np.ndarray
            Current correlation matrix
        method : str
            'drift' or 'stability'
        config : dict, optional
            Position structure config with exposure levels for each regime
        
        Returns
        -------
        multipliers : dict
            Keys: 'long', 'short', 'regime', 'score', 'drift'
        """
        regime, score, reason = self.classify_regime(current_corr, method=method)
        
        # Default exposure by regime
        if config is None:
            config = {
                'hostile': {'long': 0.0, 'short': 0.0},  # Move to cash
                'neutral': {'long': 0.7, 'short': 0.7},  # Reduce exposure
                'favorable': {'long': 1.0, 'short': 1.0}  # Full exposure
            }
        
        # Get multipliers for this regime
        multipliers = config.get(regime, {'long': 1.0, 'short': 1.0})

        # For neutral regime, scale exposure by score so low-neutral behaves closer to hostile.
        # Example: score=5 => ~5% of favorable exposure, instead of fixed neutral exposure.
        if regime == 'neutral':
            score_scale = float(np.clip(score / 100.0, 0.0, 1.0))
            favorable = config.get('favorable', {'long': 1.0, 'short': 1.0})
            hostile = config.get('hostile', {'long': 0.0, 'short': 0.0})

            multipliers = {
                'long': hostile['long'] + (favorable['long'] - hostile['long']) * score_scale,
                'short': hostile['short'] + (favorable['short'] - hostile['short']) * score_scale
            }
        
        # Compute drift for monitoring
        drift, _ = self.compute_manifold_drift(current_corr)
        
        result = {
            'long': multipliers['long'],
            'short': multipliers['short'],
            'regime': regime,
            'score': score,
            'drift': drift,
            'reason': reason
        }
        
        # Add drift statistics if available
        if len(self.drift_history) > 1:
            result['drift_percentile'] = self._compute_drift_percentile(drift)
            result['drift_stats'] = {
                'mean': float(np.mean(self.drift_history)),
                'std': float(np.std(self.drift_history)),
                'min': float(np.min(self.drift_history)),
                'max': float(np.max(self.drift_history))
            }
        
        return result
    
    def _compute_drift_percentile(self, drift: float) -> float:
        """Compute percentile rank of current drift in historical distribution."""
        if len(self.drift_history) < 2:
            return 50.0
        
        below = sum(1 for d in self.drift_history if d < drift)
        percentile = 100.0 * below / len(self.drift_history)
        return percentile

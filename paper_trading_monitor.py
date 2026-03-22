"""
Paper Trading Monitor
=====================
Monitoring classes for paper trading simulation performance and signals.
"""

import numpy as np


class PerformanceMonitor:
    """Monitor portfolio performance and generate alerts."""
    
    def __init__(self):
        self.alerts = []
    
    def check_performance_alerts(self, stats, daily_returns):
        """Check for performance-related alerts."""
        return []
    
    def check_turnover_alerts(self, rebalance_history):
        """Check for turnover-related alerts."""
        return []


class SignalMonitor:
    """Monitor signal quality and regime indicators."""
    
    def __init__(self):
        self.signal_history = []
    
    def analyze_signals(self, capm_window, rough_signal, smooth_signal):
        """
        Analyze signal metrics.
        
        Parameters
        ----------
        capm_window : pd.DataFrame
            CAPM residuals window
        rough_signal : pd.DataFrame
            Rough (idiosyncratic) component from diffusion
        smooth_signal : pd.DataFrame
            Smooth (sector-level) component from diffusion
            
        Returns
        -------
        dict
            Signal quality metrics
        """
        metrics = {
            'signal_strength': np.abs(rough_signal.mean()).mean(),
            'signal_consistency': rough_signal.std().mean(),
            'rough_smooth_ratio': rough_signal.std().mean() / (smooth_signal.std().mean() + 1e-8)
        }
        
        return metrics

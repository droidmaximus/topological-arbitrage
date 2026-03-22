"""
PAPER TRADING ENGINE
====================
Simulates live trading with the optimized topological arbitrage strategy.
Tracks positions, executes trades, logs everything for monitoring.
"""

import numpy as np
import pandas as pd
import json
from datetime import datetime, timedelta
from pathlib import Path
import logging

from paper_trading_config import (
    STRATEGY_PARAMS, ACCOUNT_CONFIG, REPORTING_CONFIG,
    POSITION_LIMITS, ALERT_THRESHOLDS, EXPECTED_PERFORMANCE
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PaperTradingEngine:
    """
    Paper trading engine that simulates strategy execution.
    """
    
    def __init__(self, initial_capital=None, start_date=None):
        """Initialize paper trading engine."""
        self.initial_capital = initial_capital or ACCOUNT_CONFIG['initial_capital']
        self.start_date = start_date or pd.Timestamp(ACCOUNT_CONFIG['start_date'])
        
        # Portfolio state
        self.cash = self.initial_capital
        self.positions = {}  # {ticker: quantity}
        self.position_values = {}  # {ticker: market_value}
        self.portfolio_value = self.initial_capital
        
        # History tracking
        self.portfolio_history = []
        self.trade_history = []
        self.position_history = []
        self.rebalance_history = []
        
        # Performance metrics
        self.daily_returns = []
        self.cumulative_returns = []
        self.drawdowns = []
        self.sharpe_ratios = []
        
        # State
        self.current_date = self.start_date
        self.days_since_rebalance = 0
        self.rebalance_count = 0
        
        # Setup directories
        self._setup_directories()
        
        logger.info(f"Paper trading engine initialized")
        logger.info(f"  Initial capital: ${self.initial_capital:,.0f}")
        logger.info(f"  Start date: {self.start_date.date()}")
    
    def _setup_directories(self):
        """Create necessary directories for logging and reporting."""
        Path(REPORTING_CONFIG['report_dir']).mkdir(exist_ok=True)
        Path(REPORTING_CONFIG['log_dir']).mkdir(exist_ok=True)
    
    def update_portfolio_value(self, prices_current):
        """
        Update portfolio value based on current prices.
        
        Args:
            prices_current: Dict of {ticker: price}
        """
        total_value = self.cash
        
        for ticker, quantity in self.positions.items():
            if ticker in prices_current:
                market_value = quantity * prices_current[ticker]
                self.position_values[ticker] = market_value
                total_value += market_value
            else:
                logger.warning(f"Price not available for {ticker}, using last known value")
                if ticker in self.position_values:
                    total_value += self.position_values[ticker]
        
        prev_value = self.portfolio_value
        self.portfolio_value = total_value
        
        # Calculate daily return
        if prev_value > 0:
            daily_return = (self.portfolio_value / prev_value - 1) * 100
            self.daily_returns.append(daily_return)
            
            cum_return = (self.portfolio_value / self.initial_capital - 1) * 100
            self.cumulative_returns.append(cum_return)
    
    def execute_trade(self, ticker, quantity, price, trade_type='rebalance'):
        """
        Execute a simulated trade.
        
        Args:
            ticker: Stock ticker
            quantity: Shares to trade (positive=buy, negative=sell)
            price: Execution price
            trade_type: 'rebalance', 'stop_loss', etc.
        """
        # Calculate cost including slippage and commission
        notional = abs(quantity * price)
        slippage_cost = notional * (ACCOUNT_CONFIG['slippage_bps'] / 10000)
        commission = notional * (STRATEGY_PARAMS['transaction_cost_bps'] / 10000)
        total_cost = slippage_cost + commission
        
        # Update positions
        if ticker in self.positions:
            self.positions[ticker] += quantity
        else:
            self.positions[ticker] = quantity
        
        # Remove if position closed
        if abs(self.positions[ticker]) < 0.01:
            del self.positions[ticker]
        
        # Update cash
        self.cash -= quantity * price + total_cost
        
        # Log trade
        trade_record = {
            'date': self.current_date,
            'ticker': ticker,
            'quantity': quantity,
            'price': price,
            'notional': notional,
            'slippage': slippage_cost,
            'commission': commission,
            'total_cost': total_cost,
            'trade_type': trade_type,
            'cash_after': self.cash
        }
        self.trade_history.append(trade_record)
        
        logger.info(f"  Trade: {quantity:+.0f} {ticker} @ ${price:.2f} (cost: ${total_cost:.2f})")
    
    def rebalance(self, target_positions, prices_current, signal_data=None):
        """
        Rebalance portfolio to target positions.
        
        Args:
            target_positions: Dict of {ticker: target_weight}
            prices_current: Dict of {ticker: price}
            signal_data: Optional dict with signal metrics for logging
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"REBALANCING - Day {self.days_since_rebalance} since last rebalance")
        logger.info(f"{'='*80}")
        
        self.rebalance_count += 1
        self.days_since_rebalance = 0
        
        # Calculate target dollar amounts
        target_amounts = {
            ticker: weight * self.portfolio_value
            for ticker, weight in target_positions.items()
        }
        
        # Calculate current dollar amounts
        current_amounts = {}
        for ticker in set(list(self.positions.keys()) + list(target_amounts.keys())):
            if ticker in self.positions:
                if ticker in prices_current:
                    current_amounts[ticker] = self.positions[ticker] * prices_current[ticker]
                else:
                    current_amounts[ticker] = self.position_values.get(ticker, 0)
            else:
                current_amounts[ticker] = 0
        
        # Calculate required trades
        trades_needed = []
        total_turnover = 0
        
        for ticker in set(list(current_amounts.keys()) + list(target_amounts.keys())):
            current_amt = current_amounts.get(ticker, 0)
            target_amt = target_amounts.get(ticker, 0)
            trade_amt = target_amt - current_amt
            
            if abs(trade_amt) > 1.0:  # Only trade if > $1
                if ticker in prices_current:
                    quantity = trade_amt / prices_current[ticker]
                    trades_needed.append((ticker, quantity, prices_current[ticker]))
                    total_turnover += abs(trade_amt)
        
        # Execute trades
        logger.info(f"\nExecuting {len(trades_needed)} trades...")
        for ticker, quantity, price in trades_needed:
            self.execute_trade(ticker, quantity, price, trade_type='rebalance')
        
        # Calculate turnover metric
        turnover_pct = total_turnover / self.portfolio_value if self.portfolio_value > 0 else 0
        
        # Log rebalance event
        rebalance_record = {
            'date': self.current_date,
            'rebalance_num': self.rebalance_count,
            'portfolio_value': self.portfolio_value,
            'num_trades': len(trades_needed),
            'turnover': turnover_pct,
            'num_longs': sum(1 for w in target_positions.values() if w > 0),
            'num_shorts': sum(1 for w in target_positions.values() if w < 0),
            'signal_data': signal_data or {}
        }
        self.rebalance_history.append(rebalance_record)
        
        logger.info(f"\nRebalance complete:")
        logger.info(f"  Turnover: {turnover_pct:.1%}")
        logger.info(f"  Positions: {len([w for w in target_positions.values() if w > 0])} longs, "
                   f"{len([w for w in target_positions.values() if w < 0])} shorts")
        logger.info(f"  Cash remaining: ${self.cash:,.0f}")
    
    def check_stop_loss(self):
        """Check if any stop-loss conditions are triggered."""
        # Calculate current drawdown
        if len(self.cumulative_returns) > 0:
            peak_return = max([0.0] + self.cumulative_returns)  # Peak cumulative return (%)
            current_return = self.cumulative_returns[-1]  # Current cumulative return (%)
            drawdown = current_return - peak_return  # Drawdown as percentage
        else:
            drawdown = 0.0
        
        # Check drawdown limit
        if drawdown < -ALERT_THRESHOLDS['drawdown_critical']:
            logger.critical(f"STOP-LOSS TRIGGERED: Drawdown {drawdown:.1f}% exceeds limit")
            return True, 'max_drawdown'
        
        # Check daily loss limit
        if self.daily_returns and self.daily_returns[-1] < -EXPECTED_PERFORMANCE['daily_loss_limit']:
            logger.warning(f"Daily loss limit breached: {self.daily_returns[-1]:.1f}%")
            return True, 'daily_loss'
        
        return False, None
    
    def save_state(self):
        """Save current state to disk."""
        state = {
            'date': str(self.current_date.date()),
            'portfolio_value': self.portfolio_value,
            'cash': self.cash,
            'positions': self.positions,
            'days_since_rebalance': self.days_since_rebalance,
            'rebalance_count': self.rebalance_count
        }
        
        state_file = Path(REPORTING_CONFIG['log_dir']) / 'engine_state.json'
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
    
    def save_trade_log(self):
        """Save trade history to CSV."""
        if self.trade_history:
            df = pd.DataFrame(self.trade_history)
            log_file = Path(REPORTING_CONFIG['log_dir']) / REPORTING_CONFIG['trade_log_file']
            df.to_csv(log_file, index=False)
            logger.info(f"Trade log saved: {log_file}")
    
    def save_performance_log(self):
        """Save performance metrics to CSV."""
        if len(self.daily_returns) > 0:
            dates = pd.date_range(
                start=self.start_date + timedelta(days=1),
                periods=len(self.daily_returns),
                freq='D'
            )
            
            df = pd.DataFrame({
                'date': dates,
                'portfolio_value': [self.initial_capital * (1 + r/100) for r in self.cumulative_returns],
                'daily_return': self.daily_returns,
                'cumulative_return': self.cumulative_returns
            })
            
            log_file = Path(REPORTING_CONFIG['log_dir']) / REPORTING_CONFIG['performance_log_file']
            df.to_csv(log_file, index=False)
            logger.info(f"Performance log saved: {log_file}")
    
    def get_summary_stats(self):
        """Calculate summary statistics."""
        if len(self.daily_returns) == 0:
            return {}
        
        returns_array = np.array(self.daily_returns) / 100  # Convert to decimal
        
        # Calculate metrics
        total_return = (self.portfolio_value / self.initial_capital - 1) * 100
        sharpe = returns_array.mean() / (returns_array.std() + 1e-8) * np.sqrt(252)
        
        # Drawdown calculation
        cumulative_wealth = np.cumprod(1 + returns_array)
        running_max = np.maximum.accumulate(cumulative_wealth)
        drawdowns = (cumulative_wealth / running_max - 1) * 100
        max_drawdown = np.min(drawdowns)
        
        # Volatility
        annual_vol = returns_array.std() * np.sqrt(252) * 100
        
        return {
            'total_return': total_return,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_drawdown,
            'annual_volatility': annual_vol,
            'num_trades': len(self.trade_history),
            'num_rebalances': self.rebalance_count,
            'days_tracked': len(self.daily_returns)
        }


if __name__ == "__main__":
    # Test initialization
    engine = PaperTradingEngine()
    print("\n✅ Paper trading engine initialized successfully")
    print(f"   Initial capital: ${engine.initial_capital:,.0f}")
    print(f"   Start date: {engine.start_date.date()}")

#!/usr/bin/env python3
"""
SQLite Database Manager Demo
Demonstrates the new unified SQLite save/load system for SpikeTrade

This replaces the old JSON/Excel export system with a standard file-based
SQLite database that can be saved, loaded, and exported like any computer file.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.database_manager import DatabaseManager
from src.trade_tracker import Trade
from datetime import datetime

def main():
    print("=" * 70)
    print("  SpikeTrade SQLite Database Manager - Demo")
    print("=" * 70)
    print()
    
    # Initialize database manager
    print("1. Creating database manager...")
    db = DatabaseManager("demo_spiketrade.db")
    print(f"   ✓ Database created: demo_spiketrade.db")
    print()
    
    # Create sample trades
    print("2. Creating sample trade data...")
    sample_trades = [
        Trade(
            trade_id="AAPL_20251028_100000_1",
            symbol="AAPL",
            entry_time="2025-10-28T10:00:00",
            entry_price=175.50,
            entry_signal="Price ROC spike + RSI divergence",
            exit_time="2025-10-28T14:30:00",
            exit_price=178.25,
            exit_signal="Fibonacci 5% target",
            profit_loss_pct=1.57,
            profit_loss_dollar=27.50,
            shares=10.0,
            status="CLOSED",
            settings_snapshot={"timeframe_minutes": 5, "rsi_period_minutes": 14}
        ),
        Trade(
            trade_id="GOOGL_20251028_110000_2",
            symbol="GOOGL",
            entry_time="2025-10-28T11:00:00",
            entry_price=140.00,
            entry_signal="Volume spike + Bollinger breakout",
            exit_time=None,
            exit_price=None,
            exit_signal=None,
            profit_loss_pct=None,
            profit_loss_dollar=None,
            shares=5.0,
            status="OPEN",
            settings_snapshot={"timeframe_minutes": 5, "bb_period_minutes": 20}
        )
    ]
    print(f"   ✓ Created {len(sample_trades)} sample trades")
    print()
    
    # Save trades to database
    print("3. Saving trades to SQLite database...")
    success = db.save_trades(sample_trades)
    print(f"   {'✓' if success else '✗'} Trades saved")
    print()
    
    # Load trades from database
    print("4. Loading trades from SQLite database...")
    loaded_trades = db.load_trades()
    print(f"   ✓ Loaded {len(loaded_trades)} trades")
    print()
    
    # Display loaded trades
    print("5. Trade Details:")
    for trade_dict in loaded_trades:
        print(f"   - {trade_dict['trade_id']}")
        print(f"     Symbol: {trade_dict['symbol']}")
        print(f"     Entry: ${trade_dict['entry_price']:.2f} @ {trade_dict['entry_time']}")
        print(f"     Status: {trade_dict['status']}")
        if trade_dict['status'] == 'CLOSED':
            print(f"     Exit: ${trade_dict['exit_price']:.2f}")
            print(f"     P/L: {trade_dict['profit_loss_pct']:.2f}%")
        print()
    
    # Save sample backtest result
    print("6. Saving sample backtest result...")
    backtest_result = {
        'symbol': 'AAPL',
        'start_date': '2025-10-01',
        'end_date': '2025-10-28',
        'total_trades': 25,
        'winning_trades': 16,
        'losing_trades': 9,
        'win_rate': 64.0,
        'total_profit_pct': 12.5,
        'avg_profit_pct': 0.5,
        'max_drawdown_pct': -3.2,
        'sharpe_ratio': 1.8,
        'initial_equity': 10000.0,
        'final_equity': 11250.0,
        'trades': [],
        'equity_curve': [],
        'settings': {'timeframe_minutes': 5},
        'metadata': {'strategy': 'momentum'}
    }
    success = db.save_backtest_result("October_Backtest", backtest_result)
    print(f"   {'✓' if success else '✗'} Backtest result saved")
    print()
    
    # Save sample optimization result
    print("7. Saving sample optimization result...")
    optimization_result = {
        'optimized_params': {
            'timeframe_minutes': 5,
            'spike_price_roc_z_threshold': 2.5,
            'rsi_period_minutes': 14
        },
        'parameter_importance': {
            'timeframe_minutes': 0.35,
            'spike_price_roc_z_threshold': 0.42,
            'rsi_period_minutes': 0.23
        },
        'signal_rule_patterns': [
            {'rule': 'price_roc + rsi_condition', 'confidence': 0.85}
        ],
        'confidence_score': 0.78,
        'expected_improvement_pct': 15.2,
        'sample_size': 150,
        'cv_score': 0.82,
        'strategy_type': 'momentum',
        'overfitting_risk': 'low',
        'train_score': 0.85,
        'test_score': 0.78,
        'performance_degradation_pct': 8.2,
        'total_trades_before_filter': 200,
        'profit_threshold_pct': 1.0,
        'created_at': datetime.now().isoformat()
    }
    success = db.save_optimization_result("October_Optimization", optimization_result)
    print(f"   {'✓' if success else '✗'} Optimization result saved")
    print()
    
    # Get database info
    print("8. Database Summary:")
    info = db.get_database_info()
    for key, value in info.items():
        print(f"   - {key.replace('_', ' ').title()}: {value}")
    print()
    
    # Export database to file
    print("9. Exporting database to file...")
    export_path = "exported_spiketrade.db"
    success = db.export_to_file(export_path)
    print(f"   {'✓' if success else '✗'} Database exported to: {export_path}")
    print()
    
    print("=" * 70)
    print("  DEMO COMPLETE")
    print("=" * 70)
    print()
    print("Key Features:")
    print("  ✓ Single SQLite database for all data")
    print("  ✓ Standard save/load file operations")
    print("  ✓ Export/import entire database")
    print("  ✓ Individual table access (trades, backtest, optimization)")
    print("  ✓ Thread-safe operations")
    print("  ✓ Automatic schema creation")
    print()
    print("Integration:")
    print("  - TradeTracker: Auto-saves to SQLite (configurable)")
    print("  - TradeOptimizer: save_optimization() / load_optimization()")
    print("  - BacktestResults: save_backtest_result()")
    print("  - Analytics: save_spike_records()")
    print()
    print("Usage in Application:")
    print("  1. All components share the same DatabaseManager instance")
    print("  2. One-click save saves everything")
    print("  3. Individual components can be loaded separately")
    print("  4. Export creates a portable .db file")
    print()

if __name__ == "__main__":
    main()

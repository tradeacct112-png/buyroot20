# SQLite Database System - Complete Guide

## Overview

SpikeTrade now uses a **unified SQLite database** for all data storage, replacing the previous fragmented JSON/Excel system. This provides a standard desktop application experience with familiar Save/Load/Export/Import operations.

## What Changed?

### Before (Old System)
- ❌ JSON files for trades (`trade_history.json`)
- ❌ Separate CSV exports for backtest results
- ❌ Separate JSON files for optimization results
- ❌ No analytics/spike data persistence
- ❌ Manual file management for each component

### After (New SQLite System)
- ✅ **Single database file**: `spiketrade_data.db`
- ✅ **Unified save operation**: One button saves everything
- ✅ **Individual loading**: Load specific data types as needed
- ✅ **Standard file operations**: Save As, Load From, Export, Import
- ✅ **Automatic persistence**: All changes auto-save
- ✅ **Thread-safe**: Safe for concurrent operations

## Database Structure

The SQLite database contains **4 main tables**:

### 1. `trades` Table
Stores complete trade history with entry/exit data.

**Columns:**
- `trade_id`, `symbol`, `entry_time`, `entry_price`, `entry_signal`
- `exit_time`, `exit_price`, `exit_signal`
- `profit_loss_pct`, `profit_loss_dollar`, `shares`, `status`
- `settings_snapshot` (JSON) - Parameters used for this trade

### 2. `spike_records` Table
Stores analytics and spike detection data.

**Columns:**
- `symbol`, `spike_type`, `timestamp`, `magnitude`, `duration`
- All 8 ROC indicators: `price_roc`, `rsi_roc`, `obv_roc`, `mfi_roc`, etc.
- ML scores: `quality_score`, `buy_spike_score`, `combination_score`

### 3. `backtest_results` Table
Stores backtesting results and equity curves.

**Columns:**
- `name`, `run_date`, `symbol`, `start_date`, `end_date`
- Performance metrics: `win_rate`, `total_profit_pct`, `sharpe_ratio`, etc.
- `trades_data` (JSON), `equity_curve` (JSON), `settings_used` (JSON)

### 4. `optimization_results` Table
Stores ML optimization results and parameter importance.

**Columns:**
- `name`, `run_date`
- `optimized_params` (JSON), `parameter_importance` (JSON)
- `signal_rule_patterns` (JSON)
- Validation scores: `cv_score`, `train_score`, `test_score`

## How to Use

### 1. Initialize Database Manager

```python
from src.database_manager import DatabaseManager

# Create/open database
db = DatabaseManager("spiketrade_data.db")
```

### 2. Save Data

#### Save Trades
```python
from src.trade_tracker import TradeTracker

# TradeTracker auto-saves to SQLite by default
tracker = TradeTracker(use_sqlite=True, db_manager=db)

# Open trade (auto-saves)
trade_id = tracker.open_trade(
    symbol="AAPL",
    entry_price=175.50,
    entry_signal="Price ROC spike + RSI divergence",
    shares=10.0
)

# Close trade (auto-saves)
tracker.close_trade(trade_id, 178.25, "Fibonacci 5% target")
```

#### Save Backtest Results
```python
backtest_result = {
    'symbol': 'AAPL',
    'total_trades': 25,
    'win_rate': 64.0,
    'total_profit_pct': 12.5,
    # ... other metrics
}

db.save_backtest_result("October_Backtest_AAPL", backtest_result)
```

#### Save Optimization Results
```python
from src.trade_optimizer import TradeOptimizer

optimizer = TradeOptimizer()
# ... run optimization ...

# Save to SQLite
optimizer.save_optimization(
    name="October_Optimization",
    use_sqlite=True,
    db_manager=db
)
```

### 3. Load Data

#### Load Trades
```python
# Load all trades
trades = db.load_trades()

# Use with TradeTracker
tracker = TradeTracker(use_sqlite=True, db_manager=db)
# Trades automatically loaded on init
```

#### Load Backtest Results
```python
# Load last 10 backtest results (most recent first)
backtests = db.load_backtest_results(limit=10)

for backtest in backtests:
    print(f"{backtest['name']}: {backtest['win_rate']}% win rate")
```

#### Load Optimization Results
```python
# Load most recent optimization
optimizer = TradeOptimizer()
result = optimizer.load_optimization(use_sqlite=True, db_manager=db)

if result:
    print(f"Optimized params: {result.optimized_params}")
```

### 4. Export/Import Database

#### Export (Backup)
```python
# Export entire database to new file
db.export_to_file("backup_2025_10_28.db")
```

#### Import (Restore)
```python
# Import database from file (replaces current)
db.import_from_file("backup_2025_10_28.db")
```

### 5. Get Database Information

```python
# Get summary statistics
info = db.get_database_info()

print(f"Total trades: {info['total_trades']}")
print(f"Open trades: {info['open_trades']}")
print(f"Backtest results: {info['total_backtest_results']}")
print(f"Optimization results: {info['total_optimization_results']}")
```

## Integration with Application UI

The SQLite system is designed to integrate seamlessly with the desktop GUI:

### Unified Save Button
One button that saves all active data:

```python
def save_all_data(self):
    """Save all application data to SQLite"""
    results = self.db_manager.save_all(
        trades=self.trade_tracker.trades,
        spike_records=self.spike_analyzer.spike_history,
        backtest_results=[(name, result) for name, result in self.backtest_results.items()],
        optimization_results=[(name, result) for name, result in self.optimization_results.items()]
    )
    
    # Show confirmation
    success_count = sum(1 for v in results.values() if v)
    messagebox.showinfo("Save Complete", f"Saved {success_count} data sections")
```

### File Dialogs for Save/Load

```python
from tkinter import filedialog

def save_database_as(self):
    """Save As dialog for database"""
    filepath = filedialog.asksaveasfilename(
        defaultextension=".db",
        filetypes=[("SQLite Database", "*.db"), ("All files", "*.*")],
        initialfile=f"spiketrade_{datetime.now().strftime('%Y%m%d')}.db"
    )
    
    if filepath:
        self.db_manager.export_to_file(filepath)
        messagebox.showinfo("Export Successful", f"Database saved to:\n{filepath}")

def load_database_from(self):
    """Load From dialog for database"""
    filepath = filedialog.askopenfilename(
        filetypes=[("SQLite Database", "*.db"), ("All files", "*.*")]
    )
    
    if filepath:
        self.db_manager.import_from_file(filepath)
        # Reload all components
        self.trade_tracker.load_trades()
        messagebox.showinfo("Import Successful", "Database loaded successfully")
```

## Best Practices

### 1. Single DatabaseManager Instance
Share one `DatabaseManager` instance across all components:

```python
# Initialize once
db = DatabaseManager("spiketrade_data.db")

# Share with all components
trade_tracker = TradeTracker(use_sqlite=True, db_manager=db)
trade_optimizer = TradeOptimizer()
# ... optimization ...
trade_optimizer.save_optimization(use_sqlite=True, db_manager=db)
```

### 2. Auto-Save for Critical Operations
TradeTracker already auto-saves on every trade open/close. For other components, save after significant operations:

```python
# After backtest
db.save_backtest_result("Backtest_Name", backtest_result)

# After optimization
optimizer.save_optimization(name="Optimization_Name", db_manager=db)
```

### 3. Regular Backups
Export database regularly:

```python
# Daily backup
from datetime import datetime
backup_name = f"backup_{datetime.now().strftime('%Y%m%d')}.db"
db.export_to_file(backup_name)
```

### 4. Thread Safety
The database manager is thread-safe, but for best performance:

```python
# Use locks for bulk operations
with threading.Lock():
    db.save_all(trades=trades, spike_records=spikes)
```

## Migration from JSON

The system maintains **backward compatibility** with JSON files:

### Option 1: Automatic (Fallback)
If SQLite fails, TradeTracker automatically falls back to JSON:

```python
tracker = TradeTracker(use_sqlite=True)  # Will use JSON if SQLite fails
```

### Option 2: Manual JSON Mode
Explicitly use JSON:

```python
tracker = TradeTracker(use_sqlite=False, save_path="trade_history.json")
```

### Option 3: Migrate JSON to SQLite
Load from JSON and save to SQLite:

```python
# Initialize with JSON
tracker_json = TradeTracker(use_sqlite=False, save_path="trade_history.json")

# Save to SQLite
db = DatabaseManager("spiketrade_data.db")
db.save_trades(tracker_json.trades)
```

## Troubleshooting

### Database File Not Found
Database is auto-created on first use. If issues occur:

```python
# Force database initialization
db = DatabaseManager("spiketrade_data.db")
db._init_database()  # Recreate schema
```

### Corrupted Database
Import from backup:

```python
db.import_from_file("backup_2025_10_28.db")
```

### Performance Issues
For large datasets (10,000+ records), consider:

1. **Batch operations**: Save multiple records at once
2. **Indexes**: Already created for common queries
3. **Limit queries**: Use `limit` parameter in load functions

## Demo Script

Run `sqlite_demo.py` for a complete demonstration:

```bash
python sqlite_demo.py
```

This creates a sample database with trades, backtests, and optimization results, demonstrating all key features.

## Summary

The SQLite database system provides:

✅ **Unified Storage** - One file for everything  
✅ **Standard Operations** - Familiar Save/Load/Export/Import  
✅ **Automatic Persistence** - Changes auto-save  
✅ **Thread-Safe** - Safe for concurrent operations  
✅ **Backward Compatible** - JSON still supported  
✅ **Portable** - Export database to share/backup  

For questions or issues, refer to the demo script or database manager source code.

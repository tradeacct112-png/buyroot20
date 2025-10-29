# SpikeTrade Desktop Trading Application

Advanced spike detection trading application with machine learning-powered signal analysis.

## 🚀 Key Features

### ✅ NEWLY IMPLEMENTED
- **SQLite Database System** - Unified database for all data (trades, analytics, backtest, optimization)
- **Standard Save/Load Interface** - File-based database operations like any desktop application
- **Automatic Data Persistence** - All components auto-save to SQLite with optional JSON legacy support
- **MFI (Money Flow Index) Spike Detection** - Volume-weighted RSI indicator (0-100 scale)
- **MFI ROC Integration** - Rate of change tracking for acceleration signals
- **Intelligent Data Retrieval** - Smart yfinance period selection based on interval
- **8-Indicator Signal System** - Complete probability calculation with all indicators

### Core Capabilities
- Real-time spike detection and analysis
- Machine learning classification (quality, root, combination)
- Backtesting with up to 1 year of historical data
- Live trading with Questrade integration
- yfinance fallback for data reliability
- Advanced indicator analysis (RSI, OBV, MFI, VWAP, Bollinger Bands, Volume)

## 📊 Indicator System (8 Total)

| Indicator | Weight | Description |
|-----------|--------|-------------|
| Price ROC | 20% | Rate of change in price |
| RSI ROC | 15% | Acceleration of RSI |
| OBV ROC | 15% | On-balance volume momentum |
| **MFI ROC** | **15%** | **Money flow acceleration (NEW)** |
| BB Position ROC | 10% | Bollinger Band position change |
| Percent B ROC | 10% | %B indicator momentum |
| VWAP ROC | 10% | Volume-weighted average price change |
| Volume ROC | 5% | Volume momentum |

**Total**: 100% weighted probability calculation

## 🎯 Current Status

### ✅ Production Ready
- All dependencies installed and verified
- All modules loading successfully
- MFI calculation validated with test data
- Validation workflow passing all tests
- Architect-reviewed and approved

### 📈 Data Retrieval Limits (yfinance)
The system intelligently selects the maximum safe period based on interval:
- **1-minute data**: Last 30 days
- **5-minute data**: Last 60 days
- **Hourly data**: Last 730 days (2 years)
- **Daily data**: Last 3650 days (10 years)

## 🏃 How to Launch

### Windows (Recommended)
```cmd
launch.bat
```

### All Platforms
```bash
python launch.py
```

or directly:
```bash
python main.py
```

## 📝 Configuration & Data

### Settings
Settings are stored in `trading_settings.json` and can be modified through the UI:
- Trading symbols
- Risk parameters
- Indicator weights
- Spike detection thresholds
- Backtesting parameters

### Data Storage
All application data (trades, analytics, backtests, optimizations) is stored in:
- **SQLite Database** (default): `spiketrade_data.db`
- **Legacy JSON** (optional): `trade_history.json`

Use **File → Save/Load** in the application to manage database files.

## 🔧 Validation

Run the validation script to verify all dependencies:
```bash
python validate.py
```

This checks:
- ✓ Core Python libraries
- ✓ Scientific libraries (NumPy, Pandas, Scikit-learn)
- ✓ Data libraries (Requests, yfinance)
- ✓ Plotting libraries (Matplotlib)
- ✓ All custom modules
- ✓ MFI calculation correctness

## 💾 Data Storage & Persistence

### SQLite Database System (NEW)
SpikeTrade now uses a unified SQLite database for all data storage:

- **Single Database File**: `spiketrade_data.db` stores everything
- **Standard File Operations**: Save, Load, Export, Import like any desktop app
- **Four Main Tables**:
  - `trades` - Complete trade history with entry/exit data
  - `spike_records` - Analytics and spike detection data
  - `backtest_results` - Backtesting results and equity curves
  - `optimization_results` - ML optimization results and parameters

### Key Features
- ✅ **Automatic Saving**: All components auto-save on changes
- ✅ **Individual Loading**: Load specific data types independently  
- ✅ **Export/Import**: Create portable `.db` files
- ✅ **Thread-Safe**: Safe for concurrent operations
- ✅ **Legacy Support**: Optional JSON/CSV export still available

### Usage
```python
from src.database_manager import DatabaseManager

# Initialize database
db = DatabaseManager("spiketrade_data.db")

# Save trades
db.save_trades(trade_list)

# Load trades
trades = db.load_trades()

# Export entire database
db.export_to_file("backup_2025.db")

# Get database stats
info = db.get_database_info()
```

See `sqlite_demo.py` for complete examples.

## 📦 Dependencies

- Python 3.11
- matplotlib - Charting and visualization
- numpy - Numerical computing
- pandas - Data analysis
- requests - HTTP requests
- scikit-learn - Machine learning
- yfinance - Market data retrieval
- sqlite3 - Database storage (built-in to Python)

All dependencies are managed via `uv` package manager.

## 🛠️ Future Enhancements

See `IMPLEMENTATION_SCHEDULE.md` for detailed roadmap:
- ML model persistence (save/load trained models)
- Enhanced settings persistence
- UI theme updates (grey/blue scheme)
- Backtest equity configuration improvements

## 📄 Project Structure

```
SpikeTrade/
├── main.py                    # Main application entry point
├── launch.py                  # Cross-platform launcher
├── launch.bat                 # Windows launcher
├── validate.py                # Dependency validation script
├── sqlite_demo.py             # SQLite feature demonstration
├── trading_settings.json      # Configuration file
├── spiketrade_data.db         # SQLite database (auto-created)
├── src/                       # Source modules
│   ├── database_manager.py    # SQLite database operations (NEW)
│   ├── questrade_client.py    # Trading API client
│   ├── spike_analyzer.py      # Spike detection & ML
│   ├── spike_labeler.py       # Automatic spike labeling
│   ├── trade_tracker.py       # Trade tracking & P/L (SQLite enabled)
│   ├── trade_optimizer.py     # ML parameter optimization (SQLite enabled)
│   └── config_validator.py    # Configuration validation
├── README.md                  # This file
└── IMPLEMENTATION_SCHEDULE.md # Development roadmap
```

## ⚠️ Important Notes

- This is a desktop application requiring a display server for the GUI
- In cloud/headless environments, use the validation script to verify setup
- MFI spike detection is the core feature - now fully functional
- The application uses tkinter for the GUI interface

## 🎓 Technical Details

### MFI Calculation
```
Typical Price = (High + Low + Close) / 3
Raw Money Flow = Typical Price × Volume
Money Flow Ratio = (Sum of Positive Money Flow) / (Sum of Negative Money Flow)
MFI = 100 - (100 / (1 + Money Flow Ratio))
```

MFI ranges from 0 to 100, with:
- MFI > 80: Overbought (potential selling pressure)
- MFI < 20: Oversold (potential buying opportunity)

### Signal Probability
Buy signal probability is calculated by:
1. Computing ROC (rate of change) for each of the 8 indicators
2. Calculating z-scores for each ROC
3. Weighting z-scores according to the table above
4. Normalizing to 0-100% probability

---

**Last Updated**: 2025-10-25  
**Version**: 1.0 (MFI Implementation Complete)  
**Status**: Production Ready ✅

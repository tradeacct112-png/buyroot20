# SpikeTrade - Sophisticated Spike Trading Application

## Overview
SpikeTrade is a machine learning-powered trading signal analysis system designed to identify and act on market spikes. Its core purpose is to generate intelligent trading signals by filtering out noise and preventing multiple trades from the same market event through a standard deviation-based cooldown override. The application aims to provide a robust, configurable, and performance-optimized platform for both day trading and swing trading strategies. The business vision is to provide a powerful tool for traders seeking to capitalize on market volatility with machine learning enhanced decision-making, offering significant market potential for both individual and institutional investors looking for advanced algorithmic trading solutions.

## User Preferences
- Conservative approach to spike filtering (avoid false positives)
- Comprehensive logging for debugging and analysis
- Configuration-driven behavior (avoid hard-coded values)
- Machine learning enhanced when training data available
- Compact, efficient UI with minimal resource usage
- Only show relevant indicators based on 8-indicator ROC system

## Recent Fixes (October 2025)
- **Spike Detection Configuration Bug**: Fixed incomplete signal presets (spike_only, mean_reversion, etc.) that were missing spike type enable flags, causing 0 spikes detected during backtests. Added auto-correction in config_validator.py to prevent conflicting settings.
- **Database Manager Initialization**: Fixed missing DatabaseManager import and initialization in main.py, which caused "database manager has not been initialized" error when saving database. Also restructured backtest_results storage from single object to dictionary for proper persistence.

## System Architecture

### UI/UX Decisions
The application features a Tkinter GUI with a modern popup-style interface for the Analytics tab. Metrics are clickable, leading to detailed dialogs. Data is presented in TreeViews with color-coding (e.g., green for high-quality spikes, red for low). UI components like buttons are minimalist for performance. GUI performance has been optimized by reducing update frequencies, simplifying styling, and throttling chart updates. The application is designed to run locally on Windows with Python 3.11+ using Tkinter for the GUI.

### Technical Implementations
- **SQLite Database System**: The `DatabaseManager` class provides unified data persistence with separate tables for trades, spike analytics, backtest results, and optimization results. It supports thread-safe operations, automatic schema creation, and export/import functionality.
- **ML Model Persistence**: The `ModelRepository` handles saving and loading trained RandomForest classifiers and StandardScaler models using `joblib`, storing them in `data/models/`.
- **Backtest ML Training**: A system labels spikes during backtests using historical data, enabling ML model training without live trading, handling mixed timezone data and evaluation windows for all timeframes.
- **AI Integration Layer**: A `GeminiAdvisor` service stub is in place for future integration with the Google Gemini API (Firebase AI Logic) for AI-powered settings optimization.
- **Performance Optimizations**: Includes reduced GUI update frequencies, optimized chart rendering, data structure migration to NumPy-backed `CircularBuffer`, and incremental TreeView updates.
- **Day Trading Mode**: Provides aggressive intraday settings with adaptive `spike_window`, reduced warmup, 1-min candles, tight risk management, short cooldowns, relaxed spike thresholds, and focused indicators.
- **Spike Detection & Filtering**: Requires positive price momentum (`price_roc > 0`) and utilizes RandomForest ML models. Configurable parameters prevent re-trading the same spike using a standard deviation threshold.
- **AI-Powered Settings Optimizer**: A comprehensive ML-based parameter optimization system that uses backtest results, Random Forest for parameter importance, Bayesian Optimization for exploration, and Association Rule Mining for signal rules, considering multiple objectives and overfitting protection.
- **Configuration System**: `config_validator.py` handles validation, type safety, range validation, legacy parameter migration, and logical consistency checks. Auto-corrects conflicting spike detection settings (e.g., `require_buy_spike` without `require_spike_quality`, or spike quality enabled but all spike types disabled).

### Feature Specifications
- **Trading Signal Analysis**: Uses machine learning to analyze market spikes for trading signals.
- **Intelligent Spike Filtering**: Prevents over-trading on market spikes with user-configurable 6-spike-type filters.
- **Day/Swing Trading Modes**: Supports different trading styles with optimized parameter sets.
- **Comprehensive Notifications**: Provides detailed signal information including 8 ROC metrics and raw indicator values in Windows toast notifications.
- **Intra-Day Backtesting**: Allows backtesting within a single day using near real-time data including extended hours trading.
- **ML Training from Backtests**: Generates labeled training data from historical backtests to enable ML models without live trading.

### System Design Choices
- **Modularity**: Core components include `config_validator`, `spike_analyzer`, `questrade_client`, `spike_labeler`, and `trade_tracker`.
- **Configuration-Driven**: All critical trading parameters are externalized in `trading_settings.json`.
- **ML Integration**: RandomForest classifiers are used for spike detection and quality gating.

## External Dependencies
- **Python Libraries**: `numpy`, `pandas`, `scikit-learn`, `matplotlib`, `requests`, `yfinance`, `Pillow`, `joblib`, `bayesian-optimization`, `scikit-optimize`, `mlxtend`, `sqlite3`
- **Package Manager**: `uv`
- **Database**: SQLite 3 for data persistence
- **Broker API**: Questrade (`questrade_client.py`)
- **Future Integrations**: Google Gemini API / Firebase AI Logic (placeholder in `src/gemini_advisor.py`)
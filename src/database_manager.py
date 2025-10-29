"""
SQLite Database Manager for SpikeTrade Application

Unified database management for:
- Trade History
- Analytics/Spike Data
- Backtest Results
- Optimization Results

Provides standard file-based save/load interface with separate tables for each component.
"""

import sqlite3
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import pickle
import base64


class DatabaseManager:
    """
    Unified SQLite database manager for all SpikeTrade data.
    
    Features:
    - Single database file with multiple tables
    - Thread-safe operations
    - Standard save/load file dialogs
    - Export/import individual sections
    - Automatic schema creation
    """
    
    def __init__(self, db_path: str = "spiketrade_data.db"):
        """
        Initialize database manager.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)
        self.connection = None
        
        # Initialize database schema
        self._init_database()
    
    def _init_database(self):
        """Create database tables if they don't exist"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Trade History Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    trade_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    entry_time TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    entry_signal TEXT,
                    exit_time TEXT,
                    exit_price REAL,
                    exit_signal TEXT,
                    profit_loss_pct REAL,
                    profit_loss_dollar REAL,
                    shares REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'OPEN',
                    settings_snapshot TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Analytics/Spike Data Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS spike_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    spike_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    magnitude REAL,
                    duration INTEGER,
                    price_at_spike REAL,
                    volume_at_spike REAL,
                    rsi_at_spike REAL,
                    bollinger_position REAL,
                    market_volatility REAL,
                    time_of_day INTEGER,
                    day_of_week INTEGER,
                    obv_at_spike REAL,
                    price_roc REAL,
                    rsi_roc REAL,
                    obv_roc REAL,
                    mfi_roc REAL,
                    bb_pos_roc REAL,
                    percent_b_roc REAL,
                    vwap_roc REAL,
                    volume_roc REAL,
                    quality_score REAL,
                    buy_spike_score REAL,
                    combination_score REAL,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Backtest Results Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backtest_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    run_date TEXT NOT NULL,
                    symbol TEXT,
                    start_date TEXT,
                    end_date TEXT,
                    total_trades INTEGER,
                    winning_trades INTEGER,
                    losing_trades INTEGER,
                    win_rate REAL,
                    total_profit_pct REAL,
                    avg_profit_pct REAL,
                    max_drawdown_pct REAL,
                    sharpe_ratio REAL,
                    initial_equity REAL,
                    final_equity REAL,
                    trades_data TEXT,
                    equity_curve TEXT,
                    settings_used TEXT,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Optimization Results Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS optimization_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    run_date TEXT NOT NULL,
                    optimized_params TEXT NOT NULL,
                    parameter_importance TEXT,
                    signal_rule_patterns TEXT,
                    confidence_score REAL,
                    expected_improvement_pct REAL,
                    sample_size INTEGER,
                    cv_score REAL,
                    strategy_type TEXT,
                    overfitting_risk TEXT,
                    train_score REAL,
                    test_score REAL,
                    performance_degradation_pct REAL,
                    total_trades_before_filter INTEGER,
                    profit_threshold_pct REAL,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes for faster queries
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_spike_symbol ON spike_records(symbol)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_spike_type ON spike_records(spike_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_backtest_date ON backtest_results(run_date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_optimization_date ON optimization_results(run_date)")
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"✅ Database initialized: {self.db_path}")
            
        except Exception as e:
            self.logger.error(f"❌ Error initializing database: {e}")
            raise
    
    # ============================================================================
    # TRADE HISTORY OPERATIONS
    # ============================================================================
    
    def save_trades(self, trades: List[Any]) -> bool:
        """
        Save trade history to database.
        
        Args:
            trades: List of Trade objects
            
        Returns:
            bool: Success status
        """
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Clear existing trades
            cursor.execute("DELETE FROM trades")
            
            # Insert all trades
            for trade in trades:
                settings_json = json.dumps(trade.settings_snapshot) if trade.settings_snapshot else None
                
                cursor.execute("""
                    INSERT INTO trades (
                        trade_id, symbol, entry_time, entry_price, entry_signal,
                        exit_time, exit_price, exit_signal, profit_loss_pct,
                        profit_loss_dollar, shares, status, settings_snapshot
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    trade.trade_id,
                    trade.symbol,
                    trade.entry_time,
                    trade.entry_price,
                    trade.entry_signal,
                    trade.exit_time,
                    trade.exit_price,
                    trade.exit_signal,
                    trade.profit_loss_pct,
                    trade.profit_loss_dollar,
                    trade.shares,
                    trade.status,
                    settings_json
                ))
            
            conn.commit()
            self.logger.info(f"✅ Saved {len(trades)} trades to database")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving trades: {e}")
            if conn:
                conn.rollback()
            raise  # Propagate exception instead of silently returning False
        finally:
            if conn:
                conn.close()
    
    def load_trades(self) -> List[Dict]:
        """
        Load trade history from database.
        
        Returns:
            List of trade dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM trades ORDER BY entry_time")
            rows = cursor.fetchall()
            
            trades = []
            for row in rows:
                trade_dict = dict(row)
                
                # Parse settings_snapshot JSON
                if trade_dict['settings_snapshot']:
                    trade_dict['settings_snapshot'] = json.loads(trade_dict['settings_snapshot'])
                
                trades.append(trade_dict)
            
            conn.close()
            
            self.logger.info(f"✅ Loaded {len(trades)} trades from database")
            return trades
            
        except Exception as e:
            self.logger.error(f"❌ Error loading trades: {e}")
            return []
    
    # ============================================================================
    # SPIKE/ANALYTICS DATA OPERATIONS
    # ============================================================================
    
    def save_spike_records(self, spike_records: List[Any]) -> bool:
        """
        Save spike/analytics data to database.
        
        Args:
            spike_records: List of SpikeRecord objects or dictionaries
            
        Returns:
            bool: Success status
        """
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Clear existing spike records
            cursor.execute("DELETE FROM spike_records")
            
            # Insert all spike records
            for record in spike_records:
                # Convert to dict if it's an object
                if hasattr(record, '__dict__'):
                    record_dict = record.__dict__
                elif isinstance(record, dict):
                    record_dict = record
                else:
                    continue
                
                cursor.execute("""
                    INSERT INTO spike_records (
                        symbol, spike_type, timestamp, magnitude, duration,
                        price_at_spike, volume_at_spike, rsi_at_spike,
                        bollinger_position, market_volatility, time_of_day,
                        day_of_week, obv_at_spike, price_roc, rsi_roc,
                        obv_roc, mfi_roc, bb_pos_roc, percent_b_roc,
                        vwap_roc, volume_roc, quality_score, buy_spike_score,
                        combination_score, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    record_dict.get('symbol'),
                    record_dict.get('spike_type'),
                    record_dict.get('timestamp', datetime.now().isoformat()),
                    record_dict.get('magnitude'),
                    record_dict.get('duration'),
                    record_dict.get('price_at_spike'),
                    record_dict.get('volume_at_spike'),
                    record_dict.get('rsi_at_spike'),
                    record_dict.get('bollinger_position'),
                    record_dict.get('market_volatility'),
                    record_dict.get('time_of_day'),
                    record_dict.get('day_of_week'),
                    record_dict.get('obv_at_spike'),
                    record_dict.get('price_roc'),
                    record_dict.get('rsi_roc'),
                    record_dict.get('obv_roc'),
                    record_dict.get('mfi_roc'),
                    record_dict.get('bb_pos_roc'),
                    record_dict.get('percent_b_roc'),
                    record_dict.get('vwap_roc'),
                    record_dict.get('volume_roc'),
                    record_dict.get('quality_score'),
                    record_dict.get('buy_spike_score'),
                    record_dict.get('combination_score'),
                    json.dumps(record_dict.get('metadata', {}))
                ))
            
            conn.commit()
            self.logger.info(f"✅ Saved {len(spike_records)} spike records to database")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving spike records: {e}")
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    def load_spike_records(self) -> List[Dict]:
        """
        Load spike/analytics data from database.
        
        Returns:
            List of spike record dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM spike_records ORDER BY timestamp")
            rows = cursor.fetchall()
            
            records = []
            for row in rows:
                record_dict = dict(row)
                
                # Parse metadata JSON
                if record_dict['metadata']:
                    record_dict['metadata'] = json.loads(record_dict['metadata'])
                
                records.append(record_dict)
            
            conn.close()
            
            self.logger.info(f"✅ Loaded {len(records)} spike records from database")
            return records
            
        except Exception as e:
            self.logger.error(f"❌ Error loading spike records: {e}")
            return []
    
    # ============================================================================
    # BACKTEST RESULTS OPERATIONS
    # ============================================================================
    
    def save_backtest_result(self, name: str, backtest_result: Any) -> bool:
        """
        Save backtest result to database.
        
        Args:
            name: Name for this backtest run
            backtest_result: BacktestResult object or dictionary
            
        Returns:
            bool: Success status
        """
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Convert to dict if it's an object
            if hasattr(backtest_result, '__dict__'):
                result_dict = backtest_result.__dict__
            elif isinstance(backtest_result, dict):
                result_dict = backtest_result
            else:
                raise ValueError("Invalid backtest_result type")
            
            cursor.execute("""
                INSERT INTO backtest_results (
                    name, run_date, symbol, start_date, end_date,
                    total_trades, winning_trades, losing_trades, win_rate,
                    total_profit_pct, avg_profit_pct, max_drawdown_pct,
                    sharpe_ratio, initial_equity, final_equity,
                    trades_data, equity_curve, settings_used, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                name,
                datetime.now().isoformat(),
                result_dict.get('symbol'),
                result_dict.get('start_date'),
                result_dict.get('end_date'),
                result_dict.get('total_trades', 0),
                result_dict.get('winning_trades', 0),
                result_dict.get('losing_trades', 0),
                result_dict.get('win_rate', 0.0),
                result_dict.get('total_profit_pct', 0.0),
                result_dict.get('avg_profit_pct', 0.0),
                result_dict.get('max_drawdown_pct', 0.0),
                result_dict.get('sharpe_ratio', 0.0),
                result_dict.get('initial_equity', 0.0),
                result_dict.get('final_equity', 0.0),
                json.dumps(result_dict.get('trades', [])),
                json.dumps(result_dict.get('equity_curve', [])),
                json.dumps(result_dict.get('settings', {})),
                json.dumps(result_dict.get('metadata', {}))
            ))
            
            conn.commit()
            self.logger.info(f"✅ Saved backtest result '{name}' to database")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving backtest result: {e}")
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    def load_backtest_results(self, limit: int = 100) -> List[Dict]:
        """
        Load backtest results from database.
        
        Args:
            limit: Maximum number of results to load (most recent first)
            
        Returns:
            List of backtest result dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM backtest_results 
                ORDER BY run_date DESC 
                LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                result_dict = dict(row)
                
                # Parse JSON fields
                if result_dict['trades_data']:
                    result_dict['trades'] = json.loads(result_dict['trades_data'])
                if result_dict['equity_curve']:
                    result_dict['equity_curve'] = json.loads(result_dict['equity_curve'])
                if result_dict['settings_used']:
                    result_dict['settings'] = json.loads(result_dict['settings_used'])
                if result_dict['metadata']:
                    result_dict['metadata'] = json.loads(result_dict['metadata'])
                
                results.append(result_dict)
            
            conn.close()
            
            self.logger.info(f"✅ Loaded {len(results)} backtest results from database")
            return results
            
        except Exception as e:
            self.logger.error(f"❌ Error loading backtest results: {e}")
            return []
    
    # ============================================================================
    # OPTIMIZATION RESULTS OPERATIONS
    # ============================================================================
    
    def save_optimization_result(self, name: str, optimization_result: Any) -> bool:
        """
        Save optimization result to database.
        
        Args:
            name: Name for this optimization run
            optimization_result: OptimizationResult object or dictionary
            
        Returns:
            bool: Success status
        """
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Convert to dict if it's an object
            if hasattr(optimization_result, 'to_dict'):
                result_dict = optimization_result.to_dict()
            elif hasattr(optimization_result, '__dict__'):
                result_dict = optimization_result.__dict__
            elif isinstance(optimization_result, dict):
                result_dict = optimization_result
            else:
                raise ValueError("Invalid optimization_result type")
            
            cursor.execute("""
                INSERT INTO optimization_results (
                    name, run_date, optimized_params, parameter_importance,
                    signal_rule_patterns, confidence_score, expected_improvement_pct,
                    sample_size, cv_score, strategy_type, overfitting_risk,
                    train_score, test_score, performance_degradation_pct,
                    total_trades_before_filter, profit_threshold_pct, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                name,
                datetime.now().isoformat(),
                json.dumps(result_dict.get('optimized_params', {})),
                json.dumps(result_dict.get('parameter_importance', {})),
                json.dumps(result_dict.get('signal_rule_patterns', [])),
                result_dict.get('confidence_score', 0.0),
                result_dict.get('expected_improvement_pct', 0.0),
                result_dict.get('sample_size', 0),
                result_dict.get('cv_score', 0.0),
                result_dict.get('strategy_type', 'unknown'),
                result_dict.get('overfitting_risk', 'unknown'),
                result_dict.get('train_score', 0.0),
                result_dict.get('test_score', 0.0),
                result_dict.get('performance_degradation_pct', 0.0),
                result_dict.get('total_trades_before_filter', 0),
                result_dict.get('profit_threshold_pct', 0.0),
                json.dumps(result_dict.get('metadata', {}))
            ))
            
            conn.commit()
            self.logger.info(f"✅ Saved optimization result '{name}' to database")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving optimization result: {e}")
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    def load_optimization_results(self, limit: int = 100) -> List[Dict]:
        """
        Load optimization results from database.
        
        Args:
            limit: Maximum number of results to load (most recent first)
            
        Returns:
            List of optimization result dictionaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM optimization_results 
                ORDER BY run_date DESC 
                LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                result_dict = dict(row)
                
                # Parse JSON fields
                if result_dict['optimized_params']:
                    result_dict['optimized_params'] = json.loads(result_dict['optimized_params'])
                if result_dict['parameter_importance']:
                    result_dict['parameter_importance'] = json.loads(result_dict['parameter_importance'])
                if result_dict['signal_rule_patterns']:
                    result_dict['signal_rule_patterns'] = json.loads(result_dict['signal_rule_patterns'])
                if result_dict['metadata']:
                    result_dict['metadata'] = json.loads(result_dict['metadata'])
                
                results.append(result_dict)
            
            conn.close()
            
            self.logger.info(f"✅ Loaded {len(results)} optimization results from database")
            return results
            
        except Exception as e:
            self.logger.error(f"❌ Error loading optimization results: {e}")
            return []
    
    # ============================================================================
    # UNIFIED SAVE/LOAD OPERATIONS
    # ============================================================================
    
    def save_all(self, trades=None, spike_records=None, backtest_results=None, 
                 optimization_results=None) -> Dict[str, bool]:
        """
        Save all data types in one operation.
        
        Args:
            trades: List of Trade objects (optional)
            spike_records: List of SpikeRecord objects (optional)
            backtest_results: List of (name, BacktestResult) tuples (optional)
            optimization_results: List of (name, OptimizationResult) tuples (optional)
            
        Returns:
            Dictionary with success status for each component
        """
        results = {}
        
        if trades is not None:
            try:
                results['trades'] = self.save_trades(trades)
            except Exception as e:
                self.logger.error(f"Failed to save trades in save_all: {e}")
                results['trades'] = False
        
        if spike_records is not None:
            try:
                results['spike_records'] = self.save_spike_records(spike_records)
            except Exception as e:
                self.logger.error(f"Failed to save spike records in save_all: {e}")
                results['spike_records'] = False
        
        if backtest_results is not None:
            for name, result in backtest_results:
                try:
                    results[f'backtest_{name}'] = self.save_backtest_result(name, result)
                except Exception as e:
                    self.logger.error(f"Failed to save backtest result '{name}' in save_all: {e}")
                    results[f'backtest_{name}'] = False
        
        if optimization_results is not None:
            for name, result in optimization_results:
                try:
                    results[f'optimization_{name}'] = self.save_optimization_result(name, result)
                except Exception as e:
                    self.logger.error(f"Failed to save optimization result '{name}' in save_all: {e}")
                    results[f'optimization_{name}'] = False
        
        self.logger.info(f"✅ Unified save completed: {results}")
        return results
    
    def export_to_file(self, filepath: str) -> bool:
        """
        Export entire database to a new file.
        
        Args:
            filepath: Destination file path
            
        Returns:
            bool: Success status
        """
        try:
            import shutil
            shutil.copy2(self.db_path, filepath)
            self.logger.info(f"✅ Database exported to: {filepath}")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error exporting database: {e}")
            return False
    
    def import_from_file(self, filepath: str) -> bool:
        """
        Import database from file (replaces current database).
        
        Args:
            filepath: Source file path
            
        Returns:
            bool: Success status
        """
        try:
            import shutil
            shutil.copy2(filepath, self.db_path)
            self.logger.info(f"✅ Database imported from: {filepath}")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error importing database: {e}")
            return False
    
    def get_database_info(self) -> Dict[str, Any]:
        """
        Get summary information about database contents.
        
        Returns:
            Dictionary with record counts and statistics
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            info = {}
            
            # Count trades
            cursor.execute("SELECT COUNT(*) FROM trades")
            info['total_trades'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'OPEN'")
            info['open_trades'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM trades WHERE status = 'CLOSED'")
            info['closed_trades'] = cursor.fetchone()[0]
            
            # Count spike records
            cursor.execute("SELECT COUNT(*) FROM spike_records")
            info['total_spike_records'] = cursor.fetchone()[0]
            
            # Count backtest results
            cursor.execute("SELECT COUNT(*) FROM backtest_results")
            info['total_backtest_results'] = cursor.fetchone()[0]
            
            # Count optimization results
            cursor.execute("SELECT COUNT(*) FROM optimization_results")
            info['total_optimization_results'] = cursor.fetchone()[0]
            
            conn.close()
            
            return info
            
        except Exception as e:
            self.logger.error(f"❌ Error getting database info: {e}")
            return {}

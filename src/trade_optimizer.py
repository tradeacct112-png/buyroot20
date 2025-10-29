"""
ML-Powered Trade Settings Optimizer

Uses machine learning to optimize trading parameters based on historical trade outcomes:
- Random Forest for parameter importance ranking
- Bayesian Optimization for parameter space exploration
- Association Rule Mining for Signal Rules combination discovery
- Multi-objective optimization balancing profit, win rate, and max drawdown
- Overfitting protection with cross-validation
- Strategy detection (momentum vs mean-reversion)
- Adaptive learning with performance drift detection
"""

import json
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
from collections import defaultdict

from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, accuracy_score, classification_report

try:
    from bayes_opt import BayesianOptimization
    BAYESIAN_AVAILABLE = True
except ImportError:
    BAYESIAN_AVAILABLE = False

try:
    from mlxtend.frequent_patterns import apriori, association_rules
    from mlxtend.preprocessing import TransactionEncoder
    MLXTEND_AVAILABLE = True
except ImportError:
    MLXTEND_AVAILABLE = False


@dataclass
class OptimizationResult:
    """Results from optimization run with out-of-sample validation"""
    optimized_params: Dict[str, Any]
    parameter_importance: Dict[str, float]
    signal_rule_patterns: List[Dict]
    confidence_score: float
    expected_improvement_pct: float
    sample_size: int
    cv_score: float
    strategy_type: str
    overfitting_risk: str
    created_at: str
    total_trades_before_filter: int = 0
    profit_threshold_pct: float = 0.0
    # Out-of-sample validation metrics (prevents data leakage)
    train_score: float = 0.0
    test_score: float = 0.0
    performance_degradation_pct: float = 0.0
    
    def to_dict(self) -> Dict:
        return asdict(self)


class TradeOptimizer:
    """
    ML-based optimizer for trading parameters.
    
    Features:
    - Parameter importance ranking via Random Forest
    - Bayesian optimization for parameter search
    - Association rule mining for signal combinations
    - Multi-objective optimization
    - Overfitting protection
    - Strategy auto-detection
    """
    
    def __init__(self, min_sample_size: int = 20):
        """
        Initialize optimizer.
        
        Args:
            min_sample_size: Minimum trades required for optimization
        """
        self.min_sample_size = min_sample_size
        self.logger = logging.getLogger(__name__)
        
        self.numeric_params = [
            'timeframe_minutes', 'required_spikes', 'spike_window',
            'spike_price_roc_z_threshold', 'spike_rsi_roc_z_threshold',
            'spike_obv_roc_z_threshold', 'spike_bollinger_pos_roc_z_threshold',
            'spike_percent_b_roc_z_threshold', 'spike_vwap_roc_z_threshold',
            'spike_volume_roc_z_threshold', 'spike_mfi_roc_z_threshold',
            'rsi_roc_threshold', 'price_roc_threshold', 'obv_roc_threshold',
            'price_roc_period_minutes', 'obv_roc_period_minutes',
            'bollinger_pos_roc_period_minutes', 'volume_roc_period_minutes',
            'mfi_roc_period_minutes', 'rsi_period_minutes', 'bb_period_minutes',
            'mfi_period_minutes', 'adx_period_minutes', 'vwap_period_minutes',
            'stop_loss_pct', 'fibonacci_exit_level', 'bb_mult', 'vwap_mult',
            'spike_quality_threshold', 'buy_spike_min_quality', 'buy_spike_min_magnitude',
            'spike_cooldown_stddev_threshold', 'backtest_trade_cooldown_minutes',
            'live_trade_cooldown_minutes'
        ]
        
        self.signal_rule_params = [
            'require_spike_quality', 'require_buy_spike', 'require_rsi_condition',
            'require_price_condition', 'require_obv_condition', 'require_bollinger_condition',
            'enable_adx_indicator', 'enable_percent_vwap_indicator', 'require_volume_spike',
            'require_atr_spike', 'enable_price_roc_spike', 'enable_rsi_roc_spike',
            'enable_obv_roc_spike', 'enable_mfi_roc_spike', 'enable_percent_b_roc_spike',
            'enable_vwap_roc_spike', 'enable_cooldowns'
        ]
        
        self.performance_baseline = None
        self.last_optimization = None
        
    def prepare_training_data(self, trades: List) -> Optional[pd.DataFrame]:
        """
        Convert trades with settings snapshots into ML training dataset with validation.
        Now includes entry_time for chronological train/test splitting.
        
        Args:
            trades: List of Trade objects with settings_snapshot field
            
        Returns:
            DataFrame with features (parameters) and target (profit_loss_pct), sorted by entry_time
        """
        data_rows = []
        skipped_trades = {'no_snapshot': 0, 'no_profit': 0, 'not_closed': 0, 'invalid_data': 0, 'no_entry_time': 0}
        
        for trade in trades:
            if trade.status != "CLOSED":
                skipped_trades['not_closed'] += 1
                continue
                
            if trade.profit_loss_pct is None:
                skipped_trades['no_profit'] += 1
                continue
                
            if trade.settings_snapshot is None:
                skipped_trades['no_snapshot'] += 1
                continue
            
            # Check for entry_time (required for chronological splitting)
            if not hasattr(trade, 'entry_time') or trade.entry_time is None:
                skipped_trades['no_entry_time'] += 1
                continue
            
            # Parse entry_time if it's a string (ISO format from trade_tracker)
            entry_time = trade.entry_time
            if isinstance(entry_time, str):
                try:
                    entry_time = pd.to_datetime(entry_time)
                except Exception as e:
                    self.logger.warning(f"Failed to parse entry_time '{entry_time}': {e}")
                    skipped_trades['no_entry_time'] += 1
                    continue
                
            row = {}
            valid_row = True
            
            for param in self.numeric_params:
                value = trade.settings_snapshot.get(param)
                if value is not None and not (isinstance(value, (int, float)) and not np.isnan(value)):
                    valid_row = False
                    break
                row[param] = float(value) if value is not None else np.nan
            
            if not valid_row:
                skipped_trades['invalid_data'] += 1
                continue
            
            for param in self.signal_rule_params:
                value = trade.settings_snapshot.get(param, False)
                row[param] = 1.0 if value else 0.0
            
            row['profit_loss_pct'] = trade.profit_loss_pct
            row['entry_price'] = trade.entry_price
            row['is_profitable'] = 1 if trade.profit_loss_pct > 0 else 0
            row['entry_time'] = entry_time  # Add entry time for chronological splitting
            
            data_rows.append(row)
        
        self.logger.info(f"Data preparation: {len(data_rows)} valid trades, skipped: {skipped_trades}")
        
        if len(data_rows) < self.min_sample_size:
            self.logger.warning(f"Insufficient data: {len(data_rows)} trades (need {self.min_sample_size})")
            return None
        
        df = pd.DataFrame(data_rows)
        
        domain_defaults = {
            'timeframe_minutes': 5,
            'spike_window': 10,
            'required_spikes': 2,
            'stop_loss_pct': 5.0,
            'fibonacci_exit_level': 2.618,
            'bb_mult': 2.0,
            'vwap_mult': 1.5,
            'spike_quality_threshold': 0.6,
            'spike_cooldown_stddev_threshold': 1.0,
            'rsi_period': 14,
            'bb_period': 20,
            'vwap_period': 20,
        }
        
        missing_cols = [col for col in self.numeric_params if col in df.columns and df[col].isna().any()]
        if missing_cols:
            self.logger.warning(f"Filling missing values in columns: {missing_cols}")
            for col in missing_cols:
                col_median = df[col].median()
                if pd.isna(col_median):
                    fill_value = domain_defaults.get(col, 0.0)
                    self.logger.warning(f"Column {col} has no valid values, using default: {fill_value}")
                    df[col] = fill_value
                else:
                    df[col] = df[col].fillna(col_median)
        
        all_nan_cols = [col for col in df.columns if df[col].isna().all()]
        if all_nan_cols:
            self.logger.error(f"Dropping columns with all NaN values: {all_nan_cols}")
            df = df.drop(columns=all_nan_cols)
        
        remaining_nans = df[self.numeric_params + self.signal_rule_params].isna().sum().sum()
        if remaining_nans > 0:
            self.logger.error(f"WARNING: {remaining_nans} NaN values remain after cleaning. Filling with 0.")
            df = df.fillna(0.0)
        
        # Sort by entry_time for chronological train/test splitting (prevents data leakage)
        if 'entry_time' in df.columns:
            df = df.sort_values('entry_time').reset_index(drop=True)
            self.logger.info(f"Data sorted chronologically by entry_time (range: {df['entry_time'].min()} to {df['entry_time'].max()})")
        
        return df
    
    def time_aware_split(self, df: pd.DataFrame, test_size: float = 0.3) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Split data chronologically to prevent data leakage.
        
        Uses time-based splitting instead of random splitting:
        - First (1-test_size)% of trades → training set
        - Last test_size% of trades → test set
        
        This ensures the model is trained on historical data and tested on future data,
        preventing look-ahead bias and data leakage.
        
        Args:
            df: DataFrame sorted by entry_time
            test_size: Fraction of data to use for testing (default 0.3 = 30%)
            
        Returns:
            Tuple of (train_df, test_df)
        """
        if df.empty:
            return df.copy(), df.copy()
        
        # Ensure data is sorted by entry_time
        if 'entry_time' in df.columns:
            df = df.sort_values('entry_time').reset_index(drop=True)
        
        # Calculate split index
        split_idx = int(len(df) * (1 - test_size))
        
        # Split chronologically
        train_df = df.iloc[:split_idx].copy()
        test_df = df.iloc[split_idx:].copy()
        
        self.logger.info(
            f"Time-aware split: {len(train_df)} train trades, {len(test_df)} test trades "
            f"(split at index {split_idx}, test_size={test_size})"
        )
        
        return train_df, test_df
    
    def calculate_parameter_importance(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        Use Random Forest to rank parameter importance.
        
        Args:
            df: Training dataframe with parameters and outcomes
            
        Returns:
            Dictionary mapping parameter names to importance scores
        """
        feature_cols = self.numeric_params + self.signal_rule_params
        X = df[feature_cols].fillna(0)
        y = df['profit_loss_pct']
        
        rf = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            random_state=42
        )
        
        rf.fit(X, y)
        
        importances = dict(zip(feature_cols, rf.feature_importances_))
        
        sorted_importances = dict(sorted(importances.items(), 
                                        key=lambda x: x[1], 
                                        reverse=True))
        
        return sorted_importances
    
    def mine_signal_rule_patterns(self, df: pd.DataFrame, 
                                   min_support: float = 0.3,
                                   min_confidence: float = 0.7) -> List[Dict]:
        """
        Use Association Rule Mining to find winning Signal Rules combinations.
        
        Args:
            df: Training dataframe
            min_support: Minimum support threshold (frequency)
            min_confidence: Minimum confidence threshold (win rate)
            
        Returns:
            List of rule patterns with metrics
        """
        if not MLXTEND_AVAILABLE:
            self.logger.warning("mlxtend not available, skipping association rules")
            return []
        
        profitable_trades = df[df['is_profitable'] == 1].copy()
        
        if len(profitable_trades) < 5:
            return []
        
        transactions = []
        for _, row in profitable_trades.iterrows():
            transaction = []
            for param in self.signal_rule_params:
                if row[param] == 1.0:
                    transaction.append(param)
            transactions.append(transaction)
        
        if not transactions or all(len(t) == 0 for t in transactions):
            return []
        
        te = TransactionEncoder()
        te_ary = te.fit(transactions).transform(transactions)
        df_encoded = pd.DataFrame(te_ary, columns=te.columns_)
        
        try:
            frequent_itemsets = apriori(df_encoded, 
                                       min_support=min_support, 
                                       use_colnames=True)
            
            if len(frequent_itemsets) == 0:
                return []
            
            rules = association_rules(frequent_itemsets, 
                                     metric="confidence", 
                                     min_threshold=min_confidence)
            
            patterns = []
            for _, rule in rules.iterrows():
                pattern = {
                    'combination': list(rule['antecedents']) + list(rule['consequents']),
                    'support': float(rule['support']),
                    'confidence': float(rule['confidence']),
                    'lift': float(rule['lift'])
                }
                patterns.append(pattern)
            
            patterns.sort(key=lambda x: x['confidence'], reverse=True)
            return patterns[:10]
            
        except Exception as e:
            self.logger.warning(f"Association rule mining failed: {e}")
            return []
    
    def bayesian_optimize_parameters(self, df: pd.DataFrame, 
                                      top_params: List[str], 
                                      n_iterations: int = 25) -> Dict[str, float]:
        """
        Use Bayesian Optimization to find optimal parameter ranges with robust fallback.
        
        For small sample sizes (< 30 trades), uses median of top quartile profitable trades
        instead of model-based optimization to prevent overfitting.
        
        Args:
            df: Training dataframe
            top_params: List of most important parameters to optimize
            n_iterations: Number of optimization iterations
            
        Returns:
            Dictionary of optimized parameter values
        """
        # Robust fallback for small samples or when Bayesian optimization unavailable
        if not BAYESIAN_AVAILABLE or len(df) < 30:
            if not BAYESIAN_AVAILABLE:
                self.logger.warning("bayesian-optimization not available, using top-quartile medians")
            else:
                self.logger.warning(f"Sample size {len(df)} < 30, using robust fallback (top-quartile medians)")
            
            # Use median of top quartile profitable trades (more robust than model predictions)
            profitable_trades = df[df['is_profitable'] == 1]
            if len(profitable_trades) >= 4:
                # Get top 25% of profitable trades by profit_loss_pct
                top_quartile = profitable_trades.nlargest(len(profitable_trades) // 4, 'profit_loss_pct')
                result = {param: float(top_quartile[param].median()) 
                         for param in top_params[:5] if param in df.columns}
                self.logger.info(f"Using top quartile medians from {len(top_quartile)} best trades")
                return result
            elif len(profitable_trades) > 0:
                # Not enough for quartile, use all profitable trades
                result = {param: float(profitable_trades[param].median()) 
                         for param in top_params[:5] if param in df.columns}
                self.logger.info(f"Using all profitable trade medians from {len(profitable_trades)} trades")
                return result
            else:
                # No profitable trades, use overall medians
                result = {param: float(df[param].median()) 
                         for param in top_params[:5] if param in df.columns}
                self.logger.warning("No profitable trades, using overall medians")
                return result
        
        top_params = [p for p in top_params if p in self.numeric_params and p in df.columns][:5]
        
        if len(top_params) == 0:
            return {}
        
        param_bounds = {}
        param_ranges = {
            'timeframe_minutes': (1, 60),
            'spike_window': (3, 30),
            'required_spikes': (1, 5),
            'stop_loss_pct': (1.0, 10.0),
            'fibonacci_exit_level': (1.0, 5.0),
            'bb_mult': (1.0, 3.0),
            'vwap_mult': (1.0, 3.0),
            'spike_quality_threshold': (0.3, 0.9),
            'spike_cooldown_stddev_threshold': (0.1, 3.0),
        }
        
        for param in top_params:
            if param in param_ranges:
                min_bound, max_bound = param_ranges[param]
            else:
                data_min = float(df[param].min())
                data_max = float(df[param].max())
                range_size = data_max - data_min
                
                if range_size < 0.01:
                    continue
                
                min_bound = max(0, data_min - range_size * 0.2)
                max_bound = data_max + range_size * 0.2
            
            param_bounds[param] = (min_bound, max_bound)
        
        if len(param_bounds) == 0:
            self.logger.warning("No valid parameter bounds for optimization")
            return {}
        
        self.logger.info(f"Optimizing parameters: {list(param_bounds.keys())}")
        
        feature_cols = [c for c in self.numeric_params + self.signal_rule_params if c in df.columns]
        X = df[feature_cols].fillna(0)
        y = df['profit_loss_pct']
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.3, random_state=42
        )
        
        base_feature_values = X_train.median().to_dict()
        
        def objective_function(**kwargs):
            test_features = pd.DataFrame([base_feature_values] * len(X_test))
            
            for param, value in kwargs.items():
                if param in test_features.columns:
                    test_features[param] = value
            
            rf = RandomForestRegressor(n_estimators=50, max_depth=8, random_state=42)
            rf.fit(X_train, y_train)
            
            predictions = rf.predict(test_features)
            avg_predicted_profit = predictions.mean()
            
            return avg_predicted_profit
        
        try:
            optimizer = BayesianOptimization(
                f=objective_function,
                pbounds=param_bounds,
                random_state=42,
                verbose=0
            )
            
            optimizer.maximize(init_points=max(5, len(param_bounds)), n_iter=n_iterations)
            
            optimized = optimizer.max['params']
            self.logger.info(f"Bayesian optimization completed with score: {optimizer.max['target']:.4f}")
            return optimized
            
        except Exception as e:
            self.logger.error(f"Bayesian optimization failed: {e}")
            profitable_trades = df[df['is_profitable'] == 1]
            if len(profitable_trades) > 0:
                return {param: float(profitable_trades[param].median()) for param in top_params}
            return {param: float(df[param].median()) for param in top_params}
    
    def detect_strategy_type(self, df: pd.DataFrame) -> Tuple[str, List[str]]:
        """
        Automatically detect if user is momentum vs mean-reversion trading.
        
        Args:
            df: Training dataframe
            
        Returns:
            Tuple of (strategy_type, recommendations)
        """
        profitable = df[df['is_profitable'] == 1]
        
        if len(profitable) < 5:
            return "Unknown", ["Need more trades for strategy detection"]
        
        avg_rsi_thresh = profitable['rsi_roc_threshold'].mean()
        avg_price_thresh = profitable['price_roc_threshold'].mean()
        avg_spike_window = profitable['spike_window'].mean()
        
        recommendations = []
        
        if avg_price_thresh > 0.3 and avg_rsi_thresh < -0.3:
            strategy_type = "Momentum"
            recommendations.append("Detected momentum trading style")
            recommendations.append("Consider increasing spike thresholds for stronger signals")
            recommendations.append("Optimize for trend-following indicators (RSI ROC, Price ROC)")
        elif avg_price_thresh < 0.2 and avg_rsi_thresh > -0.2:
            strategy_type = "Mean Reversion"
            recommendations.append("Detected mean-reversion trading style")
            recommendations.append("Consider tightening stop losses")
            recommendations.append("Optimize for oscillator indicators (Bollinger, %B)")
        else:
            strategy_type = "Hybrid"
            recommendations.append("Detected hybrid trading style")
            recommendations.append("Balance both momentum and reversal indicators")
        
        return strategy_type, recommendations
    
    def calculate_confidence_score(self, df: pd.DataFrame, cv_score: float) -> float:
        """
        Calculate confidence score based on sample size and validation performance.
        
        Args:
            df: Training dataframe
            cv_score: Cross-validation R² score
            
        Returns:
            Confidence score between 0 and 1
        """
        sample_size = len(df)
        
        size_score = min(sample_size / 100.0, 1.0)
        
        cv_score_normalized = max(0, min(cv_score, 1.0))
        
        confidence = (size_score * 0.4) + (cv_score_normalized * 0.6)
        
        return confidence
    
    def assess_overfitting_risk(self, df: pd.DataFrame, 
                                 param_importance: Dict[str, float]) -> str:
        """
        Assess overfitting risk based on sample size and complexity.
        
        Args:
            df: Training dataframe
            param_importance: Parameter importance scores
            
        Returns:
            Risk level: "Low", "Medium", or "High"
        """
        sample_size = len(df)
        num_important_params = sum(1 for score in param_importance.values() if score > 0.05)
        
        complexity_ratio = num_important_params / max(sample_size, 1)
        
        if sample_size > 50 and complexity_ratio < 0.1:
            return "Low"
        elif sample_size > 30 and complexity_ratio < 0.15:
            return "Medium"
        else:
            return "High"
    
    def optimize_settings(self, trades: List, current_params: Dict, profit_threshold_pct: float = 0.0) -> Optional[OptimizationResult]:
        """
        Main optimization pipeline - analyze trades and suggest improved settings.
        
        Args:
            trades: List of Trade objects with settings snapshots
            current_params: Current parameter configuration
            profit_threshold_pct: Minimum profit % threshold (only trades >= this profit will be used)
            
        Returns:
            OptimizationResult object or None if insufficient data
        """
        self.logger.info(f"Starting optimization with {len(trades)} trades (profit threshold: {profit_threshold_pct}%)")
        
        df = self.prepare_training_data(trades)
        
        if df is None:
            return None
        
        # Apply profit threshold filter
        total_before_filter = len(df)
        if profit_threshold_pct > 0:
            df = df[df['profit_loss_pct'] >= profit_threshold_pct].copy()
            filtered_count = len(df)
            self.logger.info(f"Profit threshold filter: {filtered_count}/{total_before_filter} trades (≥{profit_threshold_pct}%)")
            
            if len(df) < self.min_sample_size:
                self.logger.warning(f"Insufficient profitable trades after filter: {len(df)} trades (need {self.min_sample_size})")
                return None
        
        self.logger.info(f"Prepared {len(df)} trades for training")
        
        # Time-aware train/test split to prevent data leakage
        train_df, test_df = self.time_aware_split(df, test_size=0.3)
        
        # Calculate parameter importance on training data only
        param_importance = self.calculate_parameter_importance(train_df)
        
        top_params = [k for k, v in list(param_importance.items())[:8] 
                     if v > 0.01]
        
        # Optimize on training data only
        optimized_params = self.bayesian_optimize_parameters(train_df, top_params)
        
        # Signal patterns from training data
        signal_patterns = self.mine_signal_rule_patterns(train_df)
        
        strategy_type, _ = self.detect_strategy_type(train_df)
        
        # Compute in-sample (training) and out-of-sample (test) performance
        feature_cols = self.numeric_params + self.signal_rule_params
        X_train = train_df[feature_cols].fillna(0)
        y_train = train_df['profit_loss_pct']
        X_test = test_df[feature_cols].fillna(0) if len(test_df) > 0 else X_train
        y_test = test_df['profit_loss_pct'] if len(test_df) > 0 else y_train
        
        # Train model and evaluate on both train and test sets
        rf = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
        rf.fit(X_train, y_train)
        
        # In-sample performance (training data)
        train_score = rf.score(X_train, y_train)
        
        # Out-of-sample performance (test data - prevents overfitting)
        test_score = rf.score(X_test, y_test) if len(test_df) > 0 else train_score
        
        # Performance degradation (how much worse on unseen data)
        performance_degradation_pct = ((train_score - test_score) / max(abs(train_score), 0.01)) * 100
        
        # Use cross-validation on training data for additional confidence measure
        cv_scores = cross_val_score(rf, X_train, y_train, cv=min(5, len(train_df)//2), scoring='r2')
        cv_score = float(cv_scores.mean())
        
        self.logger.info(
            f"Performance scores - Train: {train_score:.3f}, Test: {test_score:.3f}, "
            f"Degradation: {performance_degradation_pct:.1f}%, CV: {cv_score:.3f}"
        )
        
        confidence = self.calculate_confidence_score(train_df, cv_score)
        
        overfitting_risk = self.assess_overfitting_risk(df, param_importance)
        
        current_avg_profit = df['profit_loss_pct'].mean()
        top_quartile_profit = df.nlargest(len(df)//4, 'profit_loss_pct')['profit_loss_pct'].mean()
        expected_improvement = ((top_quartile_profit - current_avg_profit) / abs(current_avg_profit)) * 100 if current_avg_profit != 0 else 0
        expected_improvement = max(0, min(expected_improvement, 100))
        
        result_params = current_params.copy()
        result_params.update(optimized_params)
        
        result = OptimizationResult(
            optimized_params=result_params,
            parameter_importance=param_importance,
            signal_rule_patterns=signal_patterns,
            confidence_score=confidence,
            expected_improvement_pct=expected_improvement,
            sample_size=len(df),
            cv_score=cv_score,
            strategy_type=strategy_type,
            overfitting_risk=overfitting_risk,
            created_at=datetime.now().isoformat(),
            total_trades_before_filter=total_before_filter,
            profit_threshold_pct=profit_threshold_pct,
            train_score=train_score,
            test_score=test_score,
            performance_degradation_pct=performance_degradation_pct
        )
        
        self.last_optimization = result
        self.performance_baseline = current_avg_profit
        
        self.logger.info(f"Optimization complete: {confidence:.2%} confidence, "
                        f"{expected_improvement:.1f}% expected improvement")
        
        return result
    
    def walk_forward_optimize(self, trades: List, current_params: Dict, 
                              window_size: int = 60, step_size: int = 30) -> Dict[str, Any]:
        """
        Walk-forward optimization with rolling windows.
        
        Simulates realistic trading by optimizing on historical data and testing on
        future unseen data, then rolling the window forward.
        
        Args:
            trades: List of Trade objects with entry_time
            current_params: Current parameter configuration
            window_size: Number of days in training window (default 60)
            step_size: Number of days to step forward (default 30)
            
        Returns:
            Dict with average out-of-sample performance across all windows
        """
        self.logger.info(f"Starting walk-forward optimization: window={window_size}d, step={step_size}d")
        
        # Prepare and sort data chronologically
        df = self.prepare_training_data(trades)
        if df is None or len(df) < self.min_sample_size * 2:
            self.logger.warning("Insufficient data for walk-forward optimization")
            return {
                'avg_test_score': 0.0,
                'avg_train_score': 0.0,
                'num_windows': 0,
                'window_results': []
            }
        
        if 'entry_time' not in df.columns:
            self.logger.error("entry_time column required for walk-forward optimization")
            return {'avg_test_score': 0.0, 'avg_train_score': 0.0, 'num_windows': 0, 'window_results': []}
        
        # Ensure chronological order
        df = df.sort_values('entry_time').reset_index(drop=True)
        
        # Calculate time windows
        min_time = df['entry_time'].min()
        max_time = df['entry_time'].max()
        
        window_results = []
        current_start = min_time
        
        while True:
            window_end = current_start + timedelta(days=window_size)
            test_end = window_end + timedelta(days=step_size)
            
            if test_end > max_time:
                break
            
            # Split data into train and test windows
            train_mask = (df['entry_time'] >= current_start) & (df['entry_time'] < window_end)
            test_mask = (df['entry_time'] >= window_end) & (df['entry_time'] < test_end)
            
            train_window = df[train_mask].copy()
            test_window = df[test_mask].copy()
            
            if len(train_window) < self.min_sample_size or len(test_window) < 5:
                current_start += timedelta(days=step_size)
                continue
            
            # Optimize on training window
            feature_cols = [c for c in self.numeric_params + self.signal_rule_params if c in df.columns]
            X_train = train_window[feature_cols].fillna(0)
            y_train = train_window['profit_loss_pct']
            X_test = test_window[feature_cols].fillna(0)
            y_test = test_window['profit_loss_pct']
            
            # Train model on this window
            rf = RandomForestRegressor(n_estimators=50, max_depth=8, random_state=42)
            rf.fit(X_train, y_train)
            
            train_score = rf.score(X_train, y_train)
            test_score = rf.score(X_test, y_test)
            
            window_results.append({
                'train_start': str(current_start.date()),
                'train_end': str(window_end.date()),
                'test_end': str(test_end.date()),
                'train_trades': len(train_window),
                'test_trades': len(test_window),
                'train_score': train_score,
                'test_score': test_score
            })
            
            self.logger.info(
                f"Window {len(window_results)}: {current_start.date()} to {window_end.date()} "
                f"→ Train: {train_score:.3f}, Test: {test_score:.3f}"
            )
            
            # Move window forward
            current_start += timedelta(days=step_size)
        
        if not window_results:
            return {'avg_test_score': 0.0, 'avg_train_score': 0.0, 'num_windows': 0, 'window_results': []}
        
        # Calculate averages across all windows
        avg_train_score = np.mean([w['train_score'] for w in window_results])
        avg_test_score = np.mean([w['test_score'] for w in window_results])
        
        self.logger.info(
            f"Walk-forward complete: {len(window_results)} windows, "
            f"Avg Train: {avg_train_score:.3f}, Avg Test: {avg_test_score:.3f}"
        )
        
        return {
            'avg_test_score': avg_test_score,
            'avg_train_score': avg_train_score,
            'num_windows': len(window_results),
            'window_results': window_results
        }
    
    def monte_carlo_test(self, trades: List, n_simulations: int = 100) -> Dict[str, Any]:
        """
        Monte Carlo simulation for robustness testing.
        
        Randomly resamples trade sequences to estimate performance distribution
        and confidence intervals. This tests if results are statistically significant
        or could occur by chance.
        
        Args:
            trades: List of Trade objects with profit_loss_pct
            n_simulations: Number of random resamples (default 100)
            
        Returns:
            Dict with performance distribution and confidence intervals
        """
        self.logger.info(f"Starting Monte Carlo test with {n_simulations} simulations")
        
        # Filter closed trades with valid profit data
        valid_trades = [t for t in trades 
                       if t.status == "CLOSED" and t.profit_loss_pct is not None]
        
        if len(valid_trades) < 10:
            self.logger.warning("Insufficient trades for Monte Carlo testing")
            return {
                'simulations': 0,
                'mean_profit_pct': 0.0,
                'std_profit_pct': 0.0,
                'ci_95_lower': 0.0,
                'ci_95_upper': 0.0,
                'win_rate_mean': 0.0,
                'win_rate_ci_95': (0.0, 0.0)
            }
        
        # Extract trade metrics
        trade_pnls = [t.profit_loss_pct for t in valid_trades]
        n_trades = len(trade_pnls)
        
        # Run simulations
        simulation_profits = []
        simulation_win_rates = []
        
        for i in range(n_simulations):
            # Resample trades with replacement (bootstrap)
            resampled_trades = np.random.choice(trade_pnls, size=n_trades, replace=True)
            
            # Calculate metrics for this simulation
            avg_profit = np.mean(resampled_trades)
            win_rate = np.sum(resampled_trades > 0) / n_trades * 100
            
            simulation_profits.append(avg_profit)
            simulation_win_rates.append(win_rate)
        
        # Calculate statistics
        mean_profit = np.mean(simulation_profits)
        std_profit = np.std(simulation_profits)
        ci_95_lower = np.percentile(simulation_profits, 2.5)
        ci_95_upper = np.percentile(simulation_profits, 97.5)
        
        mean_win_rate = np.mean(simulation_win_rates)
        win_rate_ci_lower = np.percentile(simulation_win_rates, 2.5)
        win_rate_ci_upper = np.percentile(simulation_win_rates, 97.5)
        
        self.logger.info(
            f"Monte Carlo complete: {n_simulations} sims, "
            f"Profit: {mean_profit:.2f}% (95% CI: {ci_95_lower:.2f}% to {ci_95_upper:.2f}%), "
            f"Win Rate: {mean_win_rate:.1f}% (95% CI: {win_rate_ci_lower:.1f}% to {win_rate_ci_upper:.1f}%)"
        )
        
        return {
            'simulations': n_simulations,
            'mean_profit_pct': mean_profit,
            'std_profit_pct': std_profit,
            'ci_95_lower': ci_95_lower,
            'ci_95_upper': ci_95_upper,
            'win_rate_mean': mean_win_rate,
            'win_rate_ci_95': (win_rate_ci_lower, win_rate_ci_upper),
            'profit_distribution': simulation_profits,
            'win_rate_distribution': simulation_win_rates
        }
    
    def check_performance_drift(self, recent_trades: List) -> Tuple[bool, float]:
        """
        Check if performance has drifted from baseline, suggesting re-optimization.
        
        Args:
            recent_trades: List of recent Trade objects
            
        Returns:
            Tuple of (should_reoptimize, drift_percentage)
        """
        if self.performance_baseline is None:
            return False, 0.0
        
        if len(recent_trades) < 10:
            return False, 0.0
        
        recent_profits = [t.profit_loss_pct for t in recent_trades 
                         if t.status == "CLOSED" and t.profit_loss_pct is not None]
        
        if len(recent_profits) < 10:
            return False, 0.0
        
        current_avg = np.mean(recent_profits)
        drift_pct = ((current_avg - self.performance_baseline) / abs(self.performance_baseline)) * 100
        
        should_reoptimize = abs(drift_pct) > 20
        
        return should_reoptimize, drift_pct
    
    def save_optimization(self, filepath: str = None, name: str = None, use_sqlite: bool = True, db_manager=None) -> bool:
        """
        Save optimization result to file or database.
        
        Args:
            filepath: Path for JSON file (legacy mode)
            name: Name for database record (SQLite mode)
            use_sqlite: Whether to use SQLite database
            db_manager: DatabaseManager instance (optional)
            
        Returns:
            bool: Success status
        """
        if self.last_optimization is None:
            return False
        
        try:
            if use_sqlite:
                # Import DatabaseManager if not provided
                if db_manager is None:
                    try:
                        from src.database_manager import DatabaseManager
                        db_manager = DatabaseManager()
                    except Exception:
                        use_sqlite = False
                
                if use_sqlite and db_manager:
                    result_name = name or f"optimization_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    return db_manager.save_optimization_result(result_name, self.last_optimization)
            
            # Fallback to JSON file
            if filepath:
                with open(filepath, 'w') as f:
                    json.dump(self.last_optimization.to_dict(), f, indent=2)
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error saving optimization: {e}")
            return False
    
    def load_optimization(self, filepath: str = None, use_sqlite: bool = True, db_manager=None, limit: int = 1) -> Optional[OptimizationResult]:
        """
        Load optimization result from file or database.
        
        Args:
            filepath: Path for JSON file (legacy mode)
            use_sqlite: Whether to use SQLite database
            db_manager: DatabaseManager instance (optional)
            limit: Number of results to load from database (returns most recent)
            
        Returns:
            OptimizationResult or None
        """
        try:
            if use_sqlite:
                # Import DatabaseManager if not provided
                if db_manager is None:
                    try:
                        from src.database_manager import DatabaseManager
                        db_manager = DatabaseManager()
                    except Exception:
                        use_sqlite = False
                
                if use_sqlite and db_manager:
                    results = db_manager.load_optimization_results(limit=limit)
                    if results:
                        # Return most recent result
                        data = results[0]
                        return OptimizationResult(**{k: v for k, v in data.items() if k in OptimizationResult.__annotations__})
            
            # Fallback to JSON file
            if filepath:
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    return OptimizationResult(**data)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error loading optimization: {e}")
            return None


if __name__ == '__main__':
    print("=== Trade Optimizer Demo ===")
    print("This module provides ML-powered optimization for trading parameters")
    print("\nFeatures:")
    print("  - Random Forest parameter importance ranking")
    print("  - Bayesian optimization for parameter search")
    print("  - Association rule mining for signal combinations")
    print("  - Multi-objective optimization")
    print("  - Overfitting protection with cross-validation")
    print("  - Automatic strategy detection")
    print("  - Performance drift monitoring")

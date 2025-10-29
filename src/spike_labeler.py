"""
Automatic Spike Labeling System for Machine Learning Training
FIX TASK 3: Labels spikes with outcomes after evaluation period in real-time

This module runs in the background and automatically labels spikes 
based on price movement after detection, enabling continuous ML training.
"""

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List
import logging

class AutomaticSpikeLabeler:
    """Automatically labels spikes with outcomes for ML training"""
    
    def __init__(self, spike_analyzer, questrade_client, evaluation_period_minutes=1):
        self.spike_analyzer = spike_analyzer
        self.questrade_client = questrade_client
        self.evaluation_period_minutes = evaluation_period_minutes
        self.logger = logging.getLogger(__name__)
        
        # Track pending spikes waiting for evaluation
        self.pending_spikes = []  # List of (spike_record, symbol, entry_price, entry_time)
        
        # FIX: Thread safety - protect pending_spikes from concurrent access
        self.pending_spikes_lock = threading.Lock()
        
        # Labeling thread
        self.labeling_active = False
        self.labeling_thread = None
        
    def start_labeling(self):
        """Start the automatic labeling background thread"""
        if self.labeling_active:
            return
        
        self.labeling_active = True
        self.labeling_thread = threading.Thread(
            target=self._labeling_worker,
            daemon=True
        )
        self.labeling_thread.start()
        self.logger.info("✓ Automatic spike labeling system started")
    
    def stop_labeling(self):
        """Stop the automatic labeling system"""
        self.labeling_active = False
        if self.labeling_thread:
            self.labeling_thread.join(timeout=5)
        self.logger.info("✓ Automatic spike labeling system stopped")
    
    def register_spike(self, spike_record, symbol: str, current_price: float):
        """Register a new spike for future labeling - THREAD SAFE"""
        entry_time = datetime.now()
        spike_entry = {
            'spike_record': spike_record,
            'symbol': symbol,
            'entry_price': current_price,
            'entry_time': entry_time,
            'evaluation_time': entry_time + timedelta(minutes=self.evaluation_period_minutes)
        }
        
        # FIX: Thread-safe append using lock
        with self.pending_spikes_lock:
            self.pending_spikes.append(spike_entry)
        
        self.logger.debug(
            f"📝 Registered spike for labeling: {spike_record.spike_type.upper()} "
            f"on {symbol} @ ${current_price:.2f}, eval in {self.evaluation_period_minutes}min"
        )
    
    def _labeling_worker(self):
        """Background worker that labels spikes after evaluation period - THREAD SAFE"""
        while self.labeling_active:
            try:
                current_time = datetime.now()
                
                # FIX: Thread-safe spike list operations
                spikes_to_label = []
                
                with self.pending_spikes_lock:
                    # Find spikes ready for evaluation
                    remaining_spikes = []
                    
                    for pending in self.pending_spikes:
                        if current_time >= pending['evaluation_time']:
                            spikes_to_label.append(pending)
                        else:
                            remaining_spikes.append(pending)
                    
                    # Update list atomically
                    self.pending_spikes = remaining_spikes
                
                # Label each spike (outside lock to avoid blocking registrations)
                for pending in spikes_to_label:
                    self._label_spike(pending)
                
                # Sleep for 60 seconds before next check
                time.sleep(60)
                
            except Exception as e:
                self.logger.error(f"Spike labeling worker error: {e}")
                time.sleep(60)
    
    def _label_spike(self, pending: Dict):
        """Label a spike with its outcome"""
        try:
            spike_record = pending['spike_record']
            symbol = pending['symbol']
            entry_price = pending['entry_price']
            entry_time = pending['entry_time']
            
            # Get current price
            quote = self.questrade_client.get_quote(symbol)
            if not quote:
                self.logger.warning(f"Could not get quote for {symbol} - spike labeling skipped")
                return
            
            current_price = quote.get('lastTradePrice', entry_price)
            
            # Calculate profit percentage
            profit_pct = ((current_price - entry_price) / entry_price) * 100
            profitable = profit_pct > 0.5  # Profitable if > 0.5% gain
            
            # Update spike outcome
            self.spike_analyzer.update_spike_outcome(
                spike_record.timestamp,
                profitable,
                profit_pct
            )
            
            # Enhanced logging
            outcome_str = "✓ PROFITABLE" if profitable else "✗ LOSS"
            spike_quality = spike_record.spike_quality_score or 0.0
            spike_z = spike_record.statistical_z_score or 0.0
            
            self.logger.info(
                f"✅ SPIKE LABELED: {spike_record.spike_type.upper()} on {symbol} | "
                f"Entry: ${entry_price:.2f} → Exit: ${current_price:.2f} | "
                f"P/L: {profit_pct:+.2f}% {outcome_str} | "
                f"Quality={spike_quality:.3f}, Z={spike_z:.2f}"
            )
            
            # Check if we have enough labeled data for training
            labeled_count = len([s for s in self.spike_analyzer.spike_history 
                                if s.outcome_profitable is not None])
            total_count = len(self.spike_analyzer.spike_history)
            
            if labeled_count % 10 == 0 and labeled_count > 0:
                self.logger.info(
                    f"🎯 ML Training Data: {labeled_count}/{total_count} spikes labeled "
                    f"({labeled_count/total_count*100:.1f}%)"
                )
                
            # Trigger retraining if we have enough new labeled data
            if labeled_count >= 50 and labeled_count % 20 == 0:
                self.logger.info("🤖 Triggering ML model retraining with new labeled data...")
                self.spike_analyzer._retrain_models()
                
        except Exception as e:
            self.logger.error(f"Error labeling spike: {e}")
    
    def label_spikes_from_backtest(self, df, spikes_detected: List, symbol: str, timeframe_minutes: int = 1) -> Dict:
        """
        Label spikes using historical DataFrame data for backtest ML training.
        
        Args:
            df: DataFrame with historical OHLCV data and timestamp column
            spikes_detected: List of spike data dicts from detect_spikes()
            symbol: Symbol being backtested
            timeframe_minutes: Candle timeframe in minutes (default=1)
            
        Returns:
            Dict with labeling statistics
        """
        try:
            if df.empty or not spikes_detected:
                return {'labeled': 0, 'skipped': 0, 'total': 0}
            
            labeled_count = 0
            skipped_count = 0
            
            import pandas as pd
            import math
            df_reset = df.reset_index(drop=True).copy()
            
            df_reset['timestamp'] = pd.to_datetime(df_reset['timestamp'], utc=True).dt.tz_convert(None)
            
            for spike_data in spikes_detected:
                try:
                    spike_timestamp = pd.to_datetime(spike_data['timestamp'], utc=True).tz_convert(None)
                    entry_price = spike_data['price']
                    
                    time_diffs = (df_reset['timestamp'] - spike_timestamp).abs()
                    spike_idx = time_diffs.idxmin()
                    
                    if time_diffs.iloc[spike_idx].total_seconds() > 60:
                        skipped_count += 1
                        continue
                    
                    eval_bars_ahead = max(1, math.ceil(self.evaluation_period_minutes / timeframe_minutes))
                    exit_idx = spike_idx + eval_bars_ahead
                    
                    if exit_idx >= len(df_reset):
                        skipped_count += 1
                        continue
                    
                    exit_price = df_reset.iloc[exit_idx]['close']
                    
                    profit_pct = ((exit_price - entry_price) / entry_price) * 100
                    profitable = profit_pct > 0.5
                    
                    self.spike_analyzer.update_spike_outcome(
                        spike_timestamp,
                        profitable,
                        profit_pct
                    )
                    
                    labeled_count += 1
                    
                    if labeled_count <= 5:
                        outcome_str = "✓ PROFITABLE" if profitable else "✗ LOSS"
                        self.logger.debug(
                            f"📊 BACKTEST LABEL: {spike_data['spike_type'].upper()} on {symbol} | "
                            f"Entry: ${entry_price:.2f} → Exit: ${exit_price:.2f} | "
                            f"P/L: {profit_pct:+.2f}% {outcome_str}"
                        )
                    
                except Exception as e:
                    self.logger.debug(f"Error labeling individual spike: {e}")
                    skipped_count += 1
                    continue
            
            stats = {
                'labeled': labeled_count,
                'skipped': skipped_count,
                'total': len(spikes_detected)
            }
            
            if labeled_count > 0:
                self.logger.info(
                    f"✅ BACKTEST LABELING: {labeled_count}/{len(spikes_detected)} spikes labeled "
                    f"for {symbol} ({skipped_count} skipped)"
                )
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error in backtest spike labeling: {e}")
            return {'labeled': 0, 'skipped': 0, 'total': 0}

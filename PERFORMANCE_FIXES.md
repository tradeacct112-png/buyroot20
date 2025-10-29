# Performance Fixes Implementation Guide

## Fix 1: Unbound 'latest' Variable (Lines 3327-3335, 3231)

### Issue
Variable `latest` defined on line 3144 but used earlier on line 3231 and later on 3327-3335. If exception occurs before line 3144, crash will occur.

### Solution
Initialize `latest` to empty dict at start of try block:

```python
# Around line 3100 (start of streaming loop try block)
try:
    # Initialize latest to prevent unbound variable errors
    latest = {}
    
    # ... existing code ...
    
    # Line 3144 - this will override the empty dict
    latest = df.iloc[-1]
```

### Files to Modify
- `main.py` lines ~3100, ~7700 (two instances of the streaming function)

---

## Fix 2: Replace .iterrows() with Vectorized Operations (Line 1683)

### Issue
`.iterrows()` is 10-100x slower than vectorized pandas operations.

### Current Code (Line 1683-1800)
```python
for idx, row in df.iterrows():
    row_timestamp = row.get('timestamp', current_timestamp)
    # ... process each row ...
    
    if enable_price_roc_spike and z_spike_detected:
        spike = spike_base.copy()
        spike.update({'type': 'price_roc', ...})
        detected_spikes.append(spike)
```

### Optimized Approach
Use vectorized boolean masks and apply operations in batches:

```python
# Create boolean masks for each spike type
price_spike_mask = (df['price_roc_z'] > price_roc_z_threshold) if enable_price_roc_spike else pd.Series([False] * len(df))
rsi_spike_mask = (df['rsi_roc_z'] > rsi_roc_z_threshold) if enable_rsi_roc_spike else pd.Series([False] * len(df))
# ... etc for all spike types

# Combine masks
any_spike_mask = price_spike_mask | rsi_spike_mask | obv_spike_mask | ...

# Filter to rows with spikes
spike_rows = df[any_spike_mask].copy()

# Create spike records in batch
for idx in spike_rows.index:
    row = spike_rows.loc[idx]
    # ... create spike record (still need loop for dict creation, but much smaller)
```

**Expected improvement**: 10-50x faster for large DataFrames

### Files to Modify
- `main.py` line 1683-1800

---

## Fix 3: Reduce Unnecessary DataFrame .copy() Calls

### Issue
DataFrame copies are expensive - only copy when mutation is required.

### Locations
- Line 975: `df = df.copy()` in `calculate_indicators()`
- Line 1224: `df_temp = df.copy()` in spike detection

### Analysis Needed
For each `.copy()`:
1. Check if the original DataFrame is modified after copy
2. Check if the original DataFrame is used elsewhere concurrently
3. Only keep copy if necessary for data integrity

### Approach
```python
# Line 975 - Audit needed:
# If calculate_indicators modifies df in-place, keep the copy
# If it only reads df, remove the copy

# Line 1224 - Audit needed:
# If df_temp modifications shouldn't affect original, keep
# Otherwise remove
```

### Files to Modify
- `main.py` lines 975, 1224

---

## Fix 4: Cache Params Snapshots (15+ locations)

### Issue
`self.params.copy()` called 15+ times per update cycle

### Current Pattern
```python
# Called repeatedly:
snapshot = self.params.copy()
settings_snapshot = self.params.copy()
self.strategy_calculator.params = self.params.copy()
```

### Optimized Approach
Create a params caching system:

```python
class EnhancedTradingGUI:
    def __init__(self):
        # ... existing init ...
        self._params_snapshot = None
        self._params_dirty = True
    
    def _get_params_snapshot(self):
        """Get cached params snapshot, only copy when dirty"""
        if self._params_dirty or self._params_snapshot is None:
            self._params_snapshot = self.params.copy()
            self._params_dirty = False
        return self._params_snapshot
    
    def update_params(self, new_params):
        """Update params and mark snapshot as dirty"""
        self.params = new_params
        self._params_dirty = True
    
    # Replace all self.params.copy() with self._get_params_snapshot()
```

**Expected improvement**: 10-15% less overhead

### Files to Modify
- `main.py` - Add caching methods to __init__, replace 15+ `.copy()` calls

---

## Fix 5: Increase UI Update Intervals (Lines 4443, 4641, 4805, 7959)

### Issue
UI updates every 3000ms (3 seconds) - can be reduced to 5000ms (5 seconds)

### Changes
```python
# OLD:
self.root.after(3000, self._update_unified_ticker_cards)
self.root.after(2000, self._schedule_single_ticker_updates)

# NEW:
self.root.after(5000, self._update_unified_ticker_cards)  # 40% less frequent
self.root.after(3000, self._schedule_single_ticker_updates)  # 33% less frequent
```

**Expected improvement**: 30-40% less UI update CPU

### Files to Modify
- `main.py` lines 4443, 4641, 4805, 7959

---

## Implementation Order

1. **Fix 1** (Critical) - Initialize `latest` to prevent crashes
2. **Fix 5** (Easy) - Increase UI update intervals  
3. **Fix 3** (Medium) - Audit and remove unnecessary `.copy()` calls
4. **Fix 2** (Complex) - Replace `.iterrows()` with vectorized operations
5. **Fix 4** (Medium) - Implement params snapshot caching

## Testing After Each Fix

1. Run validation script: `python validate.py`
2. Check for new errors in logs
3. Verify application still functions correctly
4. Monitor performance metrics (if possible locally)

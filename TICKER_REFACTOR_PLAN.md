# Ticker Analysis UI Refactoring Plan

## Overview
The ticker analysis section currently shows many irrelevant indicators (MACD, ADX, ATR) that aren't part of the 8-indicator system used for signal probability. This document outlines the changes needed to create a lightweight, table-based interface that only shows relevant, user-selected indicators.

## Current Issues
1. **Too many irrelevant indicators**: MACD and MACD Signal are displayed but NOT part of the 8-indicator system
2. **RAM-heavy graphical interface**: Large boxes with unnecessary visual elements
3. **No filtering**: All indicators stream regardless of whether they're enabled in settings
4. **Inefficient updates**: 3-second refresh rate with no throttling

## The 8-Indicator System (from README.md)
The application uses these 8 indicators for signal probability calculation:
1. **Price ROC** (20%) - Rate of change in price
2. **RSI ROC** (15%) - Acceleration of RSI  
3. **OBV ROC** (15%) - On-balance volume momentum
4. **MFI ROC** (15%) - Money flow acceleration
5. **BB Position ROC** (10%) - Bollinger Band position change
6. **Percent B ROC** (10%) - %B indicator momentum
7. **VWAP ROC** (10%) - Volume-weighted average price change
8. **Volume ROC** (5%) - Volume momentum

## Indicators Currently Shown
### Part of 8-Indicator System (Always Show When Enabled)
- **RSI** ✅ Base for RSI ROC (15%) - `enable_rsi_roc_spike`
- **MFI** ✅ Base for MFI ROC (15%) - `enable_mfi_roc_spike`
- **OBV** ✅ Base for OBV ROC (15%) - `enable_obv_roc_spike`
- **Volume** ✅ Base for Volume ROC (5%) - Always shown
- **BB/Percent B** ✅ Base for BB Position ROC (10%) - `enable_percent_b_roc_spike`
- **VWAP** ✅ Base for VWAP ROC (10%) - `enable_vwap_roc_spike`
- **Price** ✅ Base for Price ROC (20%) - `enable_price_roc_spike`

### NOT in 8-Indicator System (Make Optional/Hideable)
- **ATR** ⚠️ Optional - controlled by `require_atr_spike` flag
- **ADX** ⚠️ Optional - controlled by `enable_adx_indicator` flag
- **MACD** ⚠️ Optional - NO FLAG EXISTS, hide by default but allow user toggle
- **MACD Signal** ⚠️ Optional - NO FLAG EXISTS, hide by default but allow user toggle

## Recommended Changes

### 1. Add Indicator Filtering Function
**Location**: Add before `_create_ticker_card()` method (around line 4470)

```python
def _get_active_indicators(self):
    """Get list of indicators to display based on settings
    
    Returns dict with indicator keys and metadata for dynamic UI creation.
    Only shows indicators that are:
    1. Part of the 8 ROC system AND enabled in settings
    2. Optional indicators (ATR, ADX, MACD) if explicitly enabled
    """
    indicators = {}
    
    # 8-Indicator System (check settings flags)
    if self.params.get('enable_price_roc_spike', True):
        indicators['price'] = {'label': 'Price', 'part_of_8': True}
    
    if self.params.get('enable_rsi_roc_spike', True):
        indicators['rsi'] = {'label': 'RSI', 'part_of_8': True}
    
    if self.params.get('enable_mfi_roc_spike', True):
        indicators['mfi'] = {'label': 'MFI', 'part_of_8': True}
    
    if self.params.get('enable_obv_roc_spike', True):
        indicators['obv'] = {'label': 'OBV', 'part_of_8': True}
    
    if self.params.get('enable_percent_b_roc_spike', True):
        indicators['bb'] = {'label': 'BB %', 'part_of_8': True}
    
    if self.params.get('enable_vwap_roc_spike', True):
        indicators['vwap'] = {'label': 'VWAP', 'part_of_8': True}
    
    # Volume always shown (part of 8-indicator system)
    indicators['volume'] = {'label': 'Volume', 'part_of_8': True}
    
    # Optional indicators (NOT part of 8-indicator system)
    # Only show if explicitly enabled in settings
    if self.params.get('require_atr_spike', False):
        indicators['atr'] = {'label': 'ATR', 'part_of_8': False}
    
    if self.params.get('enable_adx_indicator', False):
        indicators['adx'] = {'label': 'ADX', 'part_of_8': False}
    
    # MACD - hide by default (not in 8-indicator system, no setting flag)
    # Could add a new setting flag for this if user wants it
    show_macd = self.params.get('show_macd_indicator', False)
    if show_macd:
        indicators['macd'] = {'label': 'MACD', 'part_of_8': False}
    
    return indicators
```

### 2. Simplify Ticker Card Creation
**Location**: Refactor `_create_ticker_card()` method (lines 4470-4636)

**Changes**:
- Replace large two-column layout with compact single-row header + table
- Remove probability bar canvas (just show percentage)
- Use grid layout for indicators instead of multiple frames
- Only create labels for indicators returned by `_get_active_indicators()`
- Remove MACD, MACD Signal, ATR, ADX labels entirely

**Example structure**:
```
[Symbol] [Price: $X.XX] [Prob: XX%] [Position Info] [Remove]
─────────────────────────────────────────────────────
RSI: XX  |  MFI: XX  |  OBV: XXX  |  BB: XX%
VOL: XXX |  VWAP: +X.X%
```

### 3. Add Upstream Data Filtering 
**Location**: Modify `MultiTickerManager.start_ticker()` and data streaming (lines 2785-2820)

**Critical for RAM reduction**: Don't just hide UI elements - skip computation for inactive indicators upstream!

**Changes**:
- Pass active indicator list to data streaming thread
- Only calculate indicators that will be displayed
- Skip MACD/MACD Signal calculation if not in active list
- Skip ATR calculation if `require_atr_spike` is False
- Skip ADX calculation if `enable_adx_indicator` is False

**Example**:
```python
def _stream_ticker_data(self, symbol, active_indicators):
    """Stream ticker data - only calculate active indicators"""
    
    # Calculate base indicators (always needed)
    df = self._calculate_base_indicators(df)
    
    # Only calculate additional indicators if they'll be shown
    if 'atr' in active_indicators:
        df['atr'] = self._calculate_atr(df)
    
    if 'adx' in active_indicators:
        df['adx'] = self._calculate_adx(df)
    
    if 'macd' in active_indicators:
        df['macd'], df['macd_signal'] = self._calculate_macd(df)
    
    # This saves RAM and CPU cycles!
```

### 4. Optimize Update Function
**Location**: Modify `_update_unified_ticker_cards()` method (lines 4638-4805)

**Changes**:
- Increase update interval from 3000ms to 5000ms (line 4641, 4805)
- Only update indicators that exist in `active_indicators` dict
- Use dynamic iteration instead of hard-coded indicator updates

**Example**:
```python
# Get active indicators for this card
active_indicators = widgets.get('active_indicators', {})
indicator_labels = widgets.get('indicator_labels', {})

# Only update indicators that are active
for indicator_key, label_widget in indicator_labels.items():
    if indicator_key not in active_indicators:
        continue  # Skip inactive indicators
    
    if indicator_key == 'rsi':
        rsi = indicators.get('rsi', 0)
        color = self._get_rsi_color(rsi)
        label_widget.config(text=f"RSI: {rsi:.1f}", fg=color)
    # ... etc for each indicator type
```

### 5. Increase Update Throttle
**Location**: Lines 4641 and 4805

**Change**:
```python
# OLD: self.root.after(3000, self._update_unified_ticker_cards)
# NEW: self.root.after(5000, self._update_unified_ticker_cards)  # Reduced from 3s to 5s for lower RAM usage
```

### 6. Add User Setting for MACD Display
**Location**: Add to `trading_settings.json` and `src/config_validator.py`

Since MACD doesn't have a flag but some users might want it:

**In config_validator.py** (add to TradingParams class around line 98):
```python
show_macd_indicator: bool  # Show MACD in ticker analysis (not part of 8-indicator system)
```

**In default settings** (around line 418):
```python
'show_macd_indicator': False,  # Hide MACD by default (not in 8-indicator system)
```

## Implementation Steps (Priority Order)

1. **Add `show_macd_indicator` setting** to config_validator.py and defaults
2. **Add `_get_active_indicators()` helper function** before `_create_ticker_card()` 
3. **Modify upstream data streaming** in `MultiTickerManager._stream_ticker_data()` to skip inactive indicator calculations
4. **Refactor `_create_ticker_card()`** to:
   - Simplify layout (remove left/right column structure)
   - Create only active indicator labels dynamically
   - Store them in `indicator_labels` dict with `active_indicators` reference
5. **Refactor `_update_unified_ticker_cards()`** to:
   - Increase throttle to 5000ms
   - Only update active indicators (dynamic iteration)
   - Skip hard-coded MACD/ADX/ATR code
6. **Test** with multiple tickers:
   - Verify only enabled indicators show
   - Monitor RAM usage (should see 30-40% reduction)
   - Confirm CPU usage drops (less computation)
   - Test toggling ATR/ADX/MACD flags

## Expected Benefits
- **Smarter indicator display** - shows only the 8 ROC indicators by default
- **Fully configurable** - ATR, ADX, MACD can be toggled on/off via settings
- **30-40% RAM reduction** from:
  - Simplified UI layout (fewer labels, no large boxes)
  - Skipping computation for inactive indicators upstream
  - Fewer UI elements to update
- **Better UX** - only see indicators that are enabled in your strategy
- **Faster updates** - less processing per refresh cycle (5s instead of 3s)
- **Consistent with settings** - ticker display matches indicator configuration in other tabs

## Migration Notes
- Existing ticker cards will continue to work until next app restart
- No configuration file changes needed
- Backwards compatible with existing settings

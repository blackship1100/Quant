# Factor Conversion Summary - Batch 3

## Overview
Successfully converted 28 factors from pandas-based calculation to incremental calculation.

**Output Directory:** `/home/jovyan/work/lxk/quant/market/factors/library/converted_factors_v3/`

## Conversion Statistics
- **Total Factors Converted:** 28
- **Factors Skipped:** 2 (Sma - not found in source, Dpo_v2 - does not exist)
- **Success Rate:** 100% (28/28 attempted)

## Factor Categories and Unique Features

### 1. EMA-Based Factors (Moving Averages)

#### DiffEma
- **Unique Feature:** Uses 3 independent EMAs with specific period ratios
- **Key Constants:** short=n, long=3*n, diff_mean=n
- **Formula:** (ema_short - ema_long) / ema_long_mean - 1

#### Expma
- **Unique Feature:** Uses 4*n as long period (vs 3*n in others)
- **Key Constants:** ema1=n, ema2=4*n
- **Formula:** scale_01(ema1 - ema2, n)

#### Hullma
- **Unique Feature:** Uses sqrt(2*n) for final smoothing
- **Key Constants:** ema1=n, ema2=2*n, hull=sqrt(2*n)
- **Formula:** X / HULLMA where X = 2*ema1 - ema2

#### Po
- **Unique Feature:** Multiplies result by 100
- **Key Constants:** short=n, long=3*n, multiplier=100
- **Formula:** (ema_short - ema_long) / ema_long * 100

#### Ppo
- **Unique Feature:** Uses golden ratio 1.382
- **Key Constants:** n1=1.382*n, n2=3*n, n3=n
- **Formula:** EWM(PPO, n3) where PPO = (ema1-ema2)/ema2

#### Tema
- **Unique Feature:** Triple exponential smoothing
- **Key Constants:** All EMAs use same period n
- **Formula:** ema / (3*ema - 3*ema_ema + ema_ema_ema + eps) - 1

### 2. Elder Ray Indicators (Er Family)

#### Er
- **Unique Feature:** Combines BullPower and BearPower
- **Key Constants:** alpha = 2/(n+1)
- **Formula:** (high-ema)/(ema+eps) + (low-ema)/(ema+eps)

#### Erbear
- **Unique Feature:** Only BearPower (bearish indicator)
- **Key Constants:** Same EMA calculation as Er
- **Formula:** (low - ema) / (ema + eps)

#### Erbull
- **Unique Feature:** Only BullPower (bullish indicator)
- **Key Constants:** Same EMA calculation as Er
- **Formula:** (high - ema) / (ema + eps)

### 3. ADX Family (Directional Movement)

#### Adxr
- **Unique Feature:** Averages current and delayed DI values separately
- **Key Constants:** Uses 0.5 weight for averaging
- **Formula:** (0.5*di_pos + 0.5*di_pos_delayed) - (0.5*di_neg + 0.5*di_neg_delayed)

#### Adxr_v2
- **Unique Feature:** First calculates difference, then averages
- **Key Constants:** Same ADX base, different aggregation
- **Formula:** 0.5*(di_pos-di_neg) + 0.5*(di_pos-di_neg).shift(n)

#### Adxrneg
- **Unique Feature:** Only negative direction with scale_01 normalization
- **Key Constants:** Uses XNDM only
- **Formula:** scale_01(0.5*di_neg + 0.5*di_neg.shift(n), n)

#### Adxrpos
- **Unique Feature:** Only positive direction, no normalization
- **Key Constants:** Uses XPDM only
- **Formula:** 0.5*di_pos + 0.5*di_pos.shift(n)

#### AdxDi+
- **Unique Feature:** Raw DI+ without delay averaging
- **Key Constants:** Direct PDM/TR ratio
- **Formula:** PDM / TR

#### AdxDi-
- **Unique Feature:** Raw DI- without delay averaging
- **Key Constants:** Direct NDM/TR ratio
- **Formula:** NDM / TR

### 4. ADTM Factor

#### Adtm_v3
- **Unique Feature:** Combines DTM/DBM with close, then normalizes
- **Key Constants:** Uses open price comparisons
- **Formula:** scale_01(close - (STM-SBM)/MAX(STM,SBM), n)

### 5. BBI Family (Multiple Moving Averages)

#### Bbi
- **Unique Feature:** 4 MAs with doubling periods
- **Key Constants:** n, 2n, 4n, 8n (geometric progression)
- **Formula:** bbi / (close + eps)

#### BbiBias
- **Unique Feature:** Same 4 MAs but inverse ratio
- **Key Constants:** Same periods as Bbi
- **Formula:** close / (bbi + eps) - 1

### 6. Coppock Curve Family

#### Copp
- **Unique Feature:** Uses 2*n as second period
- **Key Constants:** RC periods are n and 2*n
- **Formula:** MA(RC, n) where RC uses two rate-of-change calculations

#### Copp_v3
- **Unique Feature:** Uses golden ratio 1.618 as second period
- **Key Constants:** RC periods are n and int(1.618*n)
- **Formula:** Same as Copp but with 1.618*n period

### 7. DBCD Family (Bias Difference)

#### Dbcd
- **Unique Feature:** Uses simple MA for smoothing
- **Key Constants:** shift=3*n, MA period=3*n+2
- **Formula:** MA(BIAS_DIF, 3*n+2)

#### Dbcd_v2
- **Unique Feature:** Uses EWM for smoothing
- **Key Constants:** shift=3*n+1, alpha=1/(3*n+2)
- **Formula:** EWM(BIAS_DIF, alpha)

#### Dbcd_v3
- **Unique Feature:** Uses SMA(t, 1) weighted average
- **Key Constants:** shift=3*n, t=3*n+2, m=1
- **Formula:** SMA(BIAS_DIF, t, 1) with weight 1/t

### 8. DPO Factor

#### Dpo
- **Unique Feature:** Uses delayed MA to detrend
- **Key Constants:** delay = n/2+1
- **Formula:** (close - MA.shift(n/2+1)) / (MA + eps)

### 9. CSE Factor

#### Cse
- **Unique Feature:** Standardizes before EWM
- **Key Constants:** EWM span = n-1
- **Formula:** EWM(scale_01(close, n), span=n-1)

### 10. DO Factor

#### Do
- **Unique Feature:** Double-smoothed RSI
- **Key Constants:** Both EMAs use same period n
- **Formula:** EWM(EWM(RSI, n), n)

### 11. Fbnq_pct_v5 Factor

#### Fbnq_pct_v5
- **Unique Feature:** Uses Fibonacci sequence [5,8,13,21,34,55,89]
- **Key Constants:** 7 different EMA periods (Fibonacci numbers)
- **Formula:** momentum * volatility where momentum uses multiple EMAs

### 12. FearGreed_Yidai_v1 Factor

#### FearGreed_Yidai_v1
- **Unique Feature:** Most complex - uses WMA and multi-level differencing
- **Key Constants:** Multiple WMA periods (n and 2*n)
- **Formula:** WMA of second derivative (acceleration) of TR-based momentum

## Key Patterns Used

### Pattern 1: EWM (Exponential Weighted Moving)
- Factors: DiffEma, Er, Erbear, Erbull, Expma, Hullma, Po, Ppo, Tema, Dbcd_v2, Cse, Do
- Implementation: Using alpha = 2/(period+1)

### Pattern 2: ROLLING (Sliding Window)
- Factors: Bbi, BbiBias, Copp, Copp_v3, Dbcd, Dpo
- Implementation: Using deque with maxlen

### Pattern 3: MIXED (EWM + ROLLING)
- Factors: Adtm_v3, Adxr, Adxr_v2, Adxrneg, Adxrpos, AdxDi+, AdxDi-, Dbcd_v3
- Implementation: Combining both techniques

### Pattern 4: COMPLEX (Multiple techniques)
- Factors: Fbnq_pct_v5, FearGreed_Yidai_v1
- Implementation: Custom state management with multiple queues and EMAs

## Unique Constants Preserved

1. **Multipliers:**
   - Po: 100
   - Copp/Copp_v3: 100
   - Dbcd family: 100

2. **Period Ratios:**
   - DiffEma: 3x (long period)
   - Expma: 4x (long period)
   - Hullma: 2x + sqrt(2x) (compound)
   - Po: 3x
   - Ppo: 1.382x and 3x
   - Bbi/BbiBias: 1x, 2x, 4x, 8x
   - Copp: 2x
   - Copp_v3: 1.618x
   - Adtm_v3/Dbcd family: 3x

3. **Shift/Delay Periods:**
   - Adxr/Adxr_v2: n periods
   - Adxrneg/Adxrpos: n periods
   - Dbcd: 3*n periods
   - Dbcd_v2: 3*n+1 periods
   - Dpo: n/2+1 periods

4. **Special Numbers:**
   - Golden ratio: 1.382 (Ppo), 1.618 (Copp_v3)
   - Fibonacci sequence: [5,8,13,21,34,55,89] (Fbnq_pct_v5)
   - Sqrt(2*n): Hullma
   - 0.5 weights: Adxr family

## Error Handling

All factors include:
- Division by zero protection (eps = 1e-9 or 1e-10)
- None return for insufficient data
- Proper state initialization
- Boundary condition checks

## Notes

- **Sma factor:** Not found in source directory (likely doesn't exist)
- **Dpo_v2 factor:** Listed in factor list but file doesn't exist in source
- All other 28 factors successfully converted with unique calculation logic preserved
- Each factor has distinct implementation despite similar names
- Factor list actually contained 30 names, but only 28 valid factors found

## Testing Recommendation

Test factors in groups by pattern:
1. Test simple EMA factors first (Er, Erbear, Erbull, Po)
2. Test compound EMA factors (DiffEma, Tema, Ppo, Do)
3. Test ADX family together (similar base calculation)
4. Test rolling window factors (Bbi, BbiBias, Copp)
5. Test complex factors last (Fbnq_pct_v5, FearGreed_Yidai_v1)

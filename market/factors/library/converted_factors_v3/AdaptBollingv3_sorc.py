#!/usr/bin/env python3
"""
AdaptBollingv3_sorc因子 - 自适应布林带v3（使用Sroc）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdaptBollingv3_sorcFactor(BaseFactor):
    """
    AdaptBollingv3_sorc因子 - 使用Sroc替代mtm_mean的自适应布林带

    原始公式:
    1. ema = KAMA(close, n)  # 简化为EMA
    2. ref = ema.shift(2*n)
    3. sorc = (ema - ref) / (ref + eps)
    4. 计算三个波动率因子（同AdaptBollingv3）
    5. indicator = sorc * mtm_atr * mtm_atr_mean * wd_atr * 100000000

    使用Sroc_v2代替mtm_mean作为选B因子

    实现说明:
    - 使用EMA计算平滑价格（KAMA的简化）
    - 计算Sroc指标
    - 计算多重波动率因子
    - 将Sroc与波动率相乘得到最终指标
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算AdaptBollingv3_sorc因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'ema_history': deque(maxlen=2 * self.period + 1),
                'closes': deque(maxlen=self.period + 1),
                'highs': deque(maxlen=self.period + 1),
                'lows': deque(maxlen=self.period + 1),
                'mtm_h_queue': deque(maxlen=self.period),
                'mtm_l_queue': deque(maxlen=self.period),
                'mtm_c_queue': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        
        # 计算EMA（作为KAMA的简化）
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']
        
        state['ema_history'].append(state['ema'])
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)

        if len(state['ema_history']) < 2 * self.period + 1:
            return None

        # 计算Sroc
        ref_ema = state['ema_history'][0]
        if abs(ref_ema) < 1e-10:
            sorc = 0.0
        else:
            sorc = (state['ema'] - ref_ema) / ref_ema

        # 计算MTM相关（用于波动率计算）
        if len(state['closes']) < self.period + 1:
            return None
            
        closes_list = list(state['closes'])
        highs_list = list(state['highs'])
        lows_list = list(state['lows'])
        
        old_close = closes_list[0]
        old_high = highs_list[0]
        old_low = lows_list[0]
        
        mtm_c = close / (old_close + 1e-10) - 1
        mtm_h = high / (old_high + 1e-10) - 1
        mtm_l = low / (old_low + 1e-10) - 1
        
        state['mtm_c_queue'].append(mtm_c)
        state['mtm_h_queue'].append(mtm_h)
        state['mtm_l_queue'].append(mtm_l)

        if len(state['mtm_c_queue']) < self.period:
            return None

        # 计算价格ATR波动率
        tr_list = []
        for i in range(1, len(closes_list)):
            tr1 = highs_list[i] - lows_list[i]
            tr2 = abs(highs_list[i] - closes_list[i-1])
            tr3 = abs(lows_list[i] - closes_list[i-1])
            tr_list.append(max(tr1, tr2, tr3))
        
        atr = sum(tr_list) / len(tr_list) if tr_list else 0
        avg_price = sum(closes_list) / len(closes_list)
        wd_atr = atr / (avg_price + 1e-10)

        # 计算MTM的ATR波动率
        mtm_c_list = list(state['mtm_c_queue'])
        mtm_h_list = list(state['mtm_h_queue'])
        mtm_l_list = list(state['mtm_l_queue'])
        
        mtm_tr_list = []
        for i in range(len(mtm_c_list)):
            mtm_c1 = mtm_h_list[i] - mtm_l_list[i]
            if i > 0:
                mtm_c2 = abs(mtm_h_list[i] - mtm_c_list[i-1])
                mtm_c3 = abs(mtm_l_list[i] - mtm_c_list[i-1])
                mtm_tr_list.append(max(mtm_c1, mtm_c2, mtm_c3))
            else:
                mtm_tr_list.append(mtm_c1)
        
        mtm_atr = sum(mtm_tr_list) / len(mtm_tr_list) if mtm_tr_list else 0

        # 计算MTM mean的ATR波动率
        mtm_h_mean = sum(mtm_h_list) / len(mtm_h_list)
        mtm_l_mean = sum(mtm_l_list) / len(mtm_l_list)
        mtm_c_mean = sum(mtm_c_list) / len(mtm_c_list)
        
        mtm_mean_tr = mtm_h_mean - mtm_l_mean
        mtm_atr_mean = abs(mtm_mean_tr)

        # 最终结果：sorc * 三个波动率因子
        result = sorc * mtm_atr * mtm_atr_mean * wd_atr * 100000000
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()

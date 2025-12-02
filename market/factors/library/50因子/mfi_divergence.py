#!/usr/bin/env python3
"""MFI背离版 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any, Deque
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MFIDivergenceFactor(BaseFactor):
    """MFI背离版 (Money Flow Index Divergence)

    原理:
    1. 计算MFI指标:
       - typical_price = (high + low + close) / 3
       - raw_money_flow = typical_price * volume
       - MFI = 100 - 100 / (1 + positive_flow/negative_flow)

    2. 检测MFI与价格的背离:
       - 牛市背离: 价格创新低，但MFI未创新低
       - 熊市背离: 价格创新高，但MFI未创新高
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.period = params.get('period', 14)
        self.lbL = params.get('lbL', 5)
        self.lbR = params.get('lbR', 1)
        self.range_lower = params.get('range_lower', 5)
        self.range_upper = params.get('range_upper', 60)

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + self.lbL + self.lbR + self.range_upper + 10

    def _calculate_sma(self, value: float, prev_sum: float, prev_count: int, period: int) -> tuple:
        """计算SMA，返回(sma, new_sum, new_count)"""
        new_sum = prev_sum + value
        new_count = prev_count + 1

        if new_count > period:
            # 移除最旧的值（近似）
            avg = prev_sum / prev_count if prev_count > 0 else 0
            new_sum = new_sum - avg
            new_count = period

        sma = new_sum / new_count if new_count > 0 else 0
        return sma, new_sum, new_count

    def _find_pivot_low(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot低点"""
        if len(values) < lbL + lbR + 1:
            return False

        center_idx = lbL
        center_val = values[center_idx]

        # 检查左侧是否都大于中心点
        for i in range(lbL):
            if values[i] <= center_val:
                return False

        # 检查右侧是否都大于中心点
        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] <= center_val:
                return False

        return True

    def _find_pivot_high(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot高点"""
        if len(values) < lbL + lbR + 1:
            return False

        center_idx = lbL
        center_val = values[center_idx]

        # 检查左侧是否都小于中心点
        for i in range(lbL):
            if values[i] >= center_val:
                return False

        # 检查右侧是否都小于中心点
        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] >= center_val:
                return False

        return True

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close
        current_volume = market_data.volume

        if symbol not in self._factor_states:
            max_history = self.lbL + self.lbR + self.range_upper + 10
            self._factor_states[symbol] = {
                'prev_hlc3': None,
                'positive_flow_sum': 0.0,
                'positive_flow_count': 0,
                'negative_flow_sum': 0.0,
                'negative_flow_count': 0,
                'mfi_history': deque(maxlen=max_history),
                'high_history': deque(maxlen=max_history),
                'low_history': deque(maxlen=max_history),
                'pivot_low_bars': [],
                'pivot_high_bars': [],
                'count': 0,
                'last_bull_signal': 0,
                'last_bear_signal': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 1. 计算MFI
        hlc3 = (current_high + current_low + current_close) / 3.0
        raw_money_flow = hlc3 * current_volume

        # 计算正负资金流
        if state['prev_hlc3'] is not None:
            if hlc3 > state['prev_hlc3']:
                # 正资金流
                pos_sma, state['positive_flow_sum'], state['positive_flow_count'] = \
                    self._calculate_sma(raw_money_flow, state['positive_flow_sum'],
                                      state['positive_flow_count'], self.period)
                neg_sma, state['negative_flow_sum'], state['negative_flow_count'] = \
                    self._calculate_sma(0, state['negative_flow_sum'],
                                      state['negative_flow_count'], self.period)
            elif hlc3 < state['prev_hlc3']:
                # 负资金流
                pos_sma, state['positive_flow_sum'], state['positive_flow_count'] = \
                    self._calculate_sma(0, state['positive_flow_sum'],
                                      state['positive_flow_count'], self.period)
                neg_sma, state['negative_flow_sum'], state['negative_flow_count'] = \
                    self._calculate_sma(raw_money_flow, state['negative_flow_sum'],
                                      state['negative_flow_count'], self.period)
            else:
                # 不变
                pos_sma = state['positive_flow_sum'] / max(state['positive_flow_count'], 1)
                neg_sma = state['negative_flow_sum'] / max(state['negative_flow_count'], 1)
        else:
            pos_sma = 0
            neg_sma = 0

        state['prev_hlc3'] = hlc3

        # 计算MFI
        if neg_sma > 1e-10:
            money_flow_ratio = pos_sma / neg_sma
            mfi = 100.0 - 100.0 / (1.0 + money_flow_ratio)
        else:
            mfi = 100.0 if pos_sma > 0 else 50.0

        # 2. 保存历史
        state['mfi_history'].append(mfi)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 需要足够数据
        if state['count'] < self.period + self.lbL + self.lbR:
            return None

        # 3. 检测pivot点
        plFound = self._find_pivot_low(state['mfi_history'], self.lbL, self.lbR)
        phFound = self._find_pivot_high(state['mfi_history'], self.lbL, self.lbR)

        # 4. 检测背离
        bullCond = False
        bearCond = False

        if plFound:
            state['pivot_low_bars'].append(0)

        if phFound:
            state['pivot_high_bars'].append(0)

        # 更新bars计数
        state['pivot_low_bars'] = [b + 1 for b in state['pivot_low_bars'] if b < self.range_upper]
        state['pivot_high_bars'] = [b + 1 for b in state['pivot_high_bars'] if b < self.range_upper]

        # 检测牛市背离 (价格新低，MFI未新低)
        if plFound and len(state['pivot_low_bars']) >= 2:
            for bars_ago in state['pivot_low_bars']:
                if self.range_lower <= bars_ago <= self.range_upper:
                    if bars_ago + self.lbR < len(state['low_history']) and bars_ago + self.lbR < len(state['mfi_history']):
                        prev_low = state['low_history'][-(bars_ago + self.lbR + 1)]
                        prev_mfi = state['mfi_history'][-(bars_ago + self.lbR + 1)]
                        curr_low = state['low_history'][self.lbR] if self.lbR < len(state['low_history']) else current_low
                        curr_mfi = state['mfi_history'][self.lbR] if self.lbR < len(state['mfi_history']) else mfi

                        # 牛市背离: 价格新低但MFI更高
                        if curr_low < prev_low and curr_mfi > prev_mfi:
                            bullCond = True
                            state['last_bull_signal'] = state['count']
                            break

        # 检测熊市背离 (价格新高，MFI未新高)
        if phFound and len(state['pivot_high_bars']) >= 2:
            for bars_ago in state['pivot_high_bars']:
                if self.range_lower <= bars_ago <= self.range_upper:
                    if bars_ago + self.lbR < len(state['high_history']) and bars_ago + self.lbR < len(state['mfi_history']):
                        prev_high = state['high_history'][-(bars_ago + self.lbR + 1)]
                        prev_mfi = state['mfi_history'][-(bars_ago + self.lbR + 1)]
                        curr_high = state['high_history'][self.lbR] if self.lbR < len(state['high_history']) else current_high
                        curr_mfi = state['mfi_history'][self.lbR] if self.lbR < len(state['mfi_history']) else mfi

                        # 熊市背离: 价格新高但MFI更低
                        if curr_high > prev_high and curr_mfi < prev_mfi:
                            bearCond = True
                            state['last_bear_signal'] = state['count']
                            break

        # 5. 归一化输出
        # 基于MFI值(0-100)转换到[-1,1]
        base_signal = (mfi - 50.0) / 50.0  # 转换到[-1, 1]

        # 背离信号加权
        signal_decay = 20
        if bullCond or (state['count'] - state['last_bull_signal']) < signal_decay:
            strength = 1.0 - (state['count'] - state['last_bull_signal']) / signal_decay
            return float(np.clip(base_signal + strength * 0.4, -1, 1))
        elif bearCond or (state['count'] - state['last_bear_signal']) < signal_decay:
            strength = 1.0 - (state['count'] - state['last_bear_signal']) / signal_decay
            return float(np.clip(base_signal - strength * 0.4, -1, 1))
        else:
            return float(np.clip(base_signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"牛市背离(买入): {value:.4f}"
        elif value > 0:
            return f"资金流入: {value:.4f}"
        elif value < -0.5:
            return f"熊市背离(卖出): {value:.4f}"
        elif value < 0:
            return f"资金流出: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MFIDivergenceFactor(MFI_Divergence)"

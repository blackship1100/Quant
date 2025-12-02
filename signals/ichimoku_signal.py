#!/usr/bin/env python3
"""
Ichimoku一目均衡表信号生成器

基于一目均衡表的多重确认入场逻辑:
1. 云图看涨: 先行带A > 先行带B (41周期前)
2. 突破确认: 当前收盘价 > 25周期高点
3. 市川看涨信号: 转换线 > 基准线
4. 趋势一致性: 当前收盘价 > 171周期EMA
5. 状态记忆: 没有先前的买入信号仍然有效
"""

import numpy as np
from collections import deque
from typing import Optional, Dict, Tuple
from events import KlineEvent


class IchimokuSignalGenerator:
    """
    Ichimoku一目均衡表信号生成器

    参数:
        tenkan_period: 转换线周期 (默认7)
        kijun_period: 基准线周期 (默认211)
        senkou_span_b_period: 先行带B周期 (默认120)
        displacement: 先行带位移周期 (默认41)
        breakout_period: 突破确认周期 (默认25)
        ema_period: 趋势EMA周期 (默认171)
    """

    def __init__(
        self,
        name: str = "ichimoku_signal",
        tenkan_period: int = 7,
        kijun_period: int = 211,
        senkou_span_b_period: int = 120,
        displacement: int = 41,
        breakout_period: int = 25,
        ema_period: int = 171
    ):
        self.name = name
        self.tenkan_period = tenkan_period
        self.kijun_period = kijun_period
        self.senkou_span_b_period = senkou_span_b_period
        self.displacement = displacement
        self.breakout_period = breakout_period
        self.ema_period = ema_period

        # 存储每个symbol的状态
        self._states: Dict[str, Dict] = {}

    def _init_state(self, symbol: str):
        """初始化symbol状态"""
        max_period = max(
            self.tenkan_period,
            self.kijun_period,
            self.senkou_span_b_period,
            self.breakout_period,
            self.ema_period,
            self.displacement
        )

        self._states[symbol] = {
            # 价格历史
            'high_deque': deque(maxlen=max_period + self.displacement),
            'low_deque': deque(maxlen=max_period + self.displacement),
            'close_deque': deque(maxlen=max_period + self.displacement),

            # 一目均衡表组件
            'tenkan_sen': None,
            'kijun_sen': None,
            'senkou_span_a': None,
            'senkou_span_b': None,
            'senkou_span_a_history': deque(maxlen=self.displacement + 1),
            'senkou_span_b_history': deque(maxlen=self.displacement + 1),

            # EMA状态
            'ema': None,
            'ema_multiplier': 2 / (self.ema_period + 1),

            # 信号状态
            'last_signal': None,  # 1=买入, -1=卖出, 0=无信号
            'signal_active': False,
            'count': 0
        }

    def _calculate_donchian_midpoint(self, high_list: list, low_list: list, period: int) -> Optional[float]:
        """计算唐奇安通道中点"""
        if len(high_list) < period or len(low_list) < period:
            return None

        period_high = max(high_list[-period:])
        period_low = min(low_list[-period:])
        return (period_high + period_low) / 2.0

    def _calculate_ema(self, state: dict, close: float) -> float:
        """计算EMA"""
        if state['ema'] is None:
            # 首次使用SMA初始化
            if len(state['close_deque']) >= self.ema_period:
                state['ema'] = np.mean(list(state['close_deque'])[-self.ema_period:])
            else:
                state['ema'] = close
        else:
            # EMA递归计算
            state['ema'] = (close - state['ema']) * state['ema_multiplier'] + state['ema']

        return state['ema']

    def calculate(self, symbol: str, market_data: KlineEvent) -> Tuple[Optional[int], Dict]:
        """
        计算Ichimoku信号

        Returns:
            (signal, details)
            signal: 1=买入信号, -1=卖出信号, 0=无信号/持有, None=数据不足
            details: 包含各组件值的详细信息
        """
        # 初始化状态
        if symbol not in self._states:
            self._init_state(symbol)

        state = self._states[symbol]

        # 更新价格历史
        state['high_deque'].append(market_data.high)
        state['low_deque'].append(market_data.low)
        state['close_deque'].append(market_data.close)
        state['count'] += 1

        # 计算所需的最大周期
        max_required = max(self.kijun_period, self.senkou_span_b_period, self.ema_period)

        if len(state['close_deque']) < max_required:
            return None, {}

        # 1. 计算转换线 (Tenkan-sen)
        high_list = list(state['high_deque'])
        low_list = list(state['low_deque'])
        tenkan_sen = self._calculate_donchian_midpoint(high_list, low_list, self.tenkan_period)
        state['tenkan_sen'] = tenkan_sen

        # 2. 计算基准线 (Kijun-sen)
        kijun_sen = self._calculate_donchian_midpoint(high_list, low_list, self.kijun_period)
        state['kijun_sen'] = kijun_sen

        # 3. 计算先行带A (Senkou Span A) = (转换线 + 基准线) / 2
        if tenkan_sen is not None and kijun_sen is not None:
            senkou_span_a = (tenkan_sen + kijun_sen) / 2.0
            state['senkou_span_a'] = senkou_span_a
            state['senkou_span_a_history'].append(senkou_span_a)
        else:
            state['senkou_span_a_history'].append(None)

        # 4. 计算先行带B (Senkou Span B) = 120周期唐奇安中点
        senkou_span_b = self._calculate_donchian_midpoint(high_list, low_list, self.senkou_span_b_period)
        state['senkou_span_b'] = senkou_span_b
        state['senkou_span_b_history'].append(senkou_span_b)

        # 5. 计算EMA
        ema = self._calculate_ema(state, market_data.close)

        # 6. 计算突破高点
        breakout_high = None
        if len(high_list) >= self.breakout_period:
            breakout_high = max(high_list[-self.breakout_period:])

        # 获取41周期前的云图值
        senkou_span_a_displaced = None
        senkou_span_b_displaced = None

        if len(state['senkou_span_a_history']) > self.displacement:
            senkou_span_a_displaced = state['senkou_span_a_history'][-self.displacement-1]
            senkou_span_b_displaced = state['senkou_span_b_history'][-self.displacement-1]

        # 准备详细信息
        details = {
            'tenkan_sen': tenkan_sen,
            'kijun_sen': kijun_sen,
            'senkou_span_a': state['senkou_span_a'],
            'senkou_span_b': senkou_span_b,
            'senkou_span_a_displaced': senkou_span_a_displaced,
            'senkou_span_b_displaced': senkou_span_b_displaced,
            'ema': ema,
            'breakout_high': breakout_high,
            'close': market_data.close,
            'timestamp': market_data.timestamp
        }

        # 检查是否所有必要组件都已计算
        if None in [tenkan_sen, kijun_sen, senkou_span_a_displaced, senkou_span_b_displaced, ema, breakout_high]:
            return None, details

        # === 入场逻辑判断 ===

        # 条件1: 云图看涨 (先行带A > 先行带B, 41周期前)
        cloud_bullish = senkou_span_a_displaced > senkou_span_b_displaced

        # 条件2: 突破确认 (当前收盘价 >= 25周期高点, 允许等于)
        breakout_confirmed = market_data.close >= breakout_high

        # 条件3: 市川看涨信号 (转换线 > 基准线)
        ichimoku_bullish = tenkan_sen > kijun_sen

        # 条件4: 趋势一致性 (当前收盘价 > 171周期EMA)
        trend_consistent = market_data.close > ema

        # 条件5: 状态记忆 (没有活跃的买入信号)
        no_active_signal = not state['signal_active']

        details.update({
            'cloud_bullish': cloud_bullish,
            'breakout_confirmed': breakout_confirmed,
            'ichimoku_bullish': ichimoku_bullish,
            'trend_consistent': trend_consistent,
            'no_active_signal': no_active_signal
        })

        # 生成信号
        signal = 0

        # 买入信号: 所有条件都满足
        if all([cloud_bullish, breakout_confirmed, ichimoku_bullish, trend_consistent, no_active_signal]):
            signal = 1
            state['signal_active'] = True
            state['last_signal'] = 1

        # 卖出/平仓信号: 转换线跌破基准线 或 价格跌破EMA
        elif state['signal_active'] and (tenkan_sen < kijun_sen or market_data.close < ema):
            signal = -1
            state['signal_active'] = False
            state['last_signal'] = -1

        details['signal'] = signal
        details['signal_active'] = state['signal_active']

        return signal, details

    def reset(self, symbol: Optional[str] = None):
        """重置状态"""
        if symbol is None:
            self._states.clear()
        elif symbol in self._states:
            del self._states[symbol]

    def get_state(self, symbol: str) -> Optional[Dict]:
        """获取symbol的当前状态"""
        return self._states.get(symbol)

    def __str__(self) -> str:
        return f"IchimokuSignal(T:{self.tenkan_period},K:{self.kijun_period},D:{self.displacement})"

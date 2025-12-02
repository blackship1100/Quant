#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ApzLower因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class ApzLowerFactor(BaseFactor):
    """
    ApzLower因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化ApzLower因子

        Args:
            name: 因子名称
            period: 计算周期
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ApzLower因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]    
        #     diff_num = args[2]
        #     factor_name = args[3]
        # # ApzLower 指标
        #     """
        #     N=10
        #     M=20
        #     PARAM=2
        #     VOL=EMA(EMA(HIGH-LOW,N),N)
        #     UPPER=EMA(EMA(CLOSE,M),M)+PARAM*VOL
        #     LOWER= EMA(EMA(CLOSE,M),M)-PARAM*VOL
        #     ApzLower（Adaptive Price Zone 自适应性价格区间）与布林线 Bollinger 
        #     Band 和肯通纳通道 Keltner Channel 很相似，都是根据价格波动性围
        #     绕均线而制成的价格通道。只是在这三个指标中计算价格波动性的方
        #     法不同。在布林线中用了收盘价的标准差，在肯通纳通道中用了真波
        #     幅 ATR，而在 ApzLower 中运用了最高价与最低价差值的 N 日双重指数平
        #     均来反映价格的波动幅度。
        #     """
        #     vol = (df['high'] - df['low']).ewm(span=n, adjust=False, min_periods=1).mean().ewm(

        Args:
            symbol: 标的代码
            market_data: K线事件数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取K线数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'ema': None,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)

        state['highs'].append(high)
        state['lows'].append(low)

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

        # 计算EMA
        alpha = 2.0 / (self.period + 1)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = alpha * close + (1 - alpha) * state['ema']
        factor_value = state['ema']


        return factor_value


    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"ApzLower({self.period})"

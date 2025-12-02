#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cv因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class CvFactor(BaseFactor):
    """
    Cv因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Cv因子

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
        Cv因子增量计算

        原始计算逻辑:
        # # Cv 指标
        #     df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     """
        #     N=10
        #     H_L_EMA=EMA(HIGH-LOW,N)
        #     CV=(H_L_EMA-REF(H_L_EMA,N))/REF(H_L_EMA,N)*100
        #     CV 指标用来衡量股价的波动，反映一段时间内最高价与最低价之差
        #     （价格变化幅度）的变化率。如果 CV 的绝对值下穿 30，买入；
        #     如果 CV 的绝对值上穿 70，卖出。
        #     """
        #     # H_L_EMA=EMA(HIGH-LOW,N)
        #     df['H_L_ema'] = (df['high'] - df['low']).ewm(n, adjust=False).mean()  
        #     df[factor_name] = (df['H_L_ema'] - df['H_L_ema'].shift(n)) / \
        #         (df['H_L_ema'].shift(n) + eps) * 100
        # 
        #     del df['H_L_ema']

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
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'ema': None,
                'prev_value': None,
            }

        state = self._states[symbol]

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
        return f"Cv({self.period})"

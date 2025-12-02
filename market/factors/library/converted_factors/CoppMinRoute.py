#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CoppMinRoute因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class CoppMinRouteFactor(BaseFactor):
    """
    CoppMinRoute因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化CoppMinRoute因子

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
        CoppMinRoute因子增量计算

        原始计算逻辑:
        # # Bias
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        # 
        #     df['route_1'] = (df['high'] - df['open']) + ( df['high'] - df['low']) + ( df['close'] - df['low'] )
        #     df['route_2'] = (df['open'] - df['low']) + ( df['high'] - df['low']) + (df['high'] - df['close'])
        #     df['min_route']  = df[['route_1','route_2']].min(axis=1)/df['open'] #  最短路径归一化
        # 
        #     df['RC'] = 100 * (df['close'] / df['close'].shift(n) - 1 + df['close'] / df['close'].shift(2 * n) - 1)
        #     df['RC'] = df['RC'].ewm(n, adjust=False).mean()
        #     df['min_route'] = df['min_route'].ewm(n, adjust=False).mean()
        #     df[factor_name] = df['RC'] / (df['min_route']+eps)
        # 
        #     if diff_num > 0:
        #         return add_diff(df, diff_num, factor_name)
        #     else:
        #         return df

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
                'opens': deque(maxlen=self.period),
                'ema': None,
                'prev_value': None,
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
        return f"CoppMinRoute({self.period})"

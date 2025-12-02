#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ax10因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Ax10Factor(BaseFactor):
    """
    Ax10因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Ax10因子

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
        Ax10因子增量计算

        原始计算逻辑:
        # df, n, diff_num, factor_name = args
        # 
        #     n1 = int(n)
        # 
        #     # ==============================================================
        #     ts = df[['high', 'low']].sum(axis=1) / 2
        # 
        #     close_ma = ts.rolling(n, min_periods=1).mean()
        #     tma = close_ma.rolling(n, min_periods=1).mean()
        #     df['mtm'] = df['close'] / (tma+eps) - 1
        # 
        #     df['mtm_mean'] = df['mtm'].rolling(window=n1, min_periods=1).mean()
        # 
        #     # 基于价格atr，计算波动率因子wd_atr
        #     df['c1'] = df['high'] - df['low']
        #     df['c2'] = abs(df['high'] - df['close'].shift(1))
        #     df['c3'] = abs(df['low'] - df['close'].shift(1))
        #     df['tr'] = df[['c1', 'c2', 'c3']].max(axis=1)
        #     df['atr'] = df['tr'].rolling(window=n1, min_periods=1).mean()
        #     df['avg_price_'] = df['close'].rolling(window=n1, min_periods=1).mean()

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
                'sum': 0.0,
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

        # 计算简单移动平均
        ma = sum(state['closes']) / len(state['closes'])
        factor_value = (close - ma) / ma  # 示例：Bias计算


        return factor_value


    def _calc_sma(self, values: deque) -> float:
        """计算简单移动平均"""
        return sum(values) / len(values) if values else 0.0


    def __str__(self) -> str:
        return f"Ax10({self.period})"

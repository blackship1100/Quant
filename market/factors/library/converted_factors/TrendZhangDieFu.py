#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TrendZhangDieFu因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class TrendZhangDieFuFactor(BaseFactor):
    """
    TrendZhangDieFu因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化TrendZhangDieFu因子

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
        TrendZhangDieFu因子增量计算

        原始计算逻辑:
        # # TrendZhangDieFu
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df['涨跌幅'] = df['close'].pct_change(n).shift(1)
        #     high = df['high'].rolling(n, min_periods=1).max()
        #     low = df['low'].rolling(n, min_periods=1).min()
        #     df['振幅'] = (high / low - 1).shift(1)
        # 
        #     # 涨跌幅 / 振幅  的计算结果在[-1,1]之间，越大说明也趋近于单边上涨，越小说明越趋近于单边下跌
        #     df['单边趋势'] = df['涨跌幅'] / (df['振幅'] + eps)
        #     df[factor_name] = df['涨跌幅'] * abs(df['单边趋势'])
        # 
        #     # 删除多余列
        #     drop_col = [
        #        '涨跌幅', '振幅','单边趋势'
        #     ]
        #     df.drop(columns=drop_col, inplace=True)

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

        # TODO: 根据原始逻辑实现因子计算
        # 这里是自动生成的模板，需要根据原始因子逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])


        return factor_value



    def __str__(self) -> str:
        return f"TrendZhangDieFu({self.period})"

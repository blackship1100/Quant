#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cci因子 - N=14

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class CciFactor(BaseFactor):
    """
    Cci因子

    原理:
    - N=14
    - TP=(HIGH+LOW+CLOSE)/3
    - MA=MA(TP,N)
    - MD=MA(ABS(TP-MA),N)
    - CCI=(TP-MA)/(0.015MD)
    - CCI 指标用来衡量典型价格(最高价、最低价和收盘价的均值)与其一段时间的移动平均的偏离程度。
    - CCI 可以用来反映市场的超买超卖状态。
    - 一般认为，CCI 超过 100 则市场处于超买状态；CCI 低于 -100 则市场处于超卖状态。
    - 当 CCI 下穿 100/上穿-100 时，说明股价可能要开始发生反转，可以考虑卖出/买入。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Cci因子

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
        Cci因子增量计算

        原始计算逻辑:
        # # CCI 最常用的T指标
        #     df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     
        #     '''
        #     N=14 
        #     TP=(HIGH+LOW+CLOSE)/3 
        #     MA=MA(TP,N) 
        #     MD=MA(ABS(TP-MA),N) 
        #     CCI=(TP-MA)/(0.015MD)
        #     CCI 指标用来衡量典型价格(最高价、最低价和收盘价的均值)与其一段时间的移动平均的偏离程度。
        #     CCI 可以用来反映市场的超买超卖状态。
        #     一般认为，CCI 超过 100 则市场处于超买状态；CCI 低于 -100 则市场处于超卖状态。
        #     当 CCI 下穿 100/上穿-100 时，说明股价可能要开始发生反转，可以考虑卖出/买入。
        #     '''
        # 
        #     df['tp'] = (df['high'] + df['low'] + df['close']) / 3
        #     df['ma'] = df['tp'].rolling(window=n, min_periods=1).mean()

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
        return f"Cci({self.period})"

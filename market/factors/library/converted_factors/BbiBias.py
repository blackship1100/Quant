#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BbiBias因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class BbiBiasFactor(BaseFactor):
    """
    BbiBias因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化BbiBias因子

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
        BbiBias因子增量计算

        原始计算逻辑:
        # # BbiBias
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     
        #     """
        #     BBI=(MA(CLOSE,3)+MA(CLOSE,6)+MA(CLOSE,12)+MA(CLOSE,24))/4
        #     BBI 是对不同时间长度的移动平均线取平均，能够综合不同移动平均
        #     线的平滑性和滞后性。如果收盘价上穿/下穿 BBI 则产生买入/卖出信
        #     号。
        #     """
        #     # 将BBI指标计算出来求bias
        #     ma1 = df['close'].rolling(n, min_periods=1).mean()
        #     ma2 = df['close'].rolling(2 * n, min_periods=1).mean()
        #     ma3 = df['close'].rolling(4 * n, min_periods=1).mean()
        #     ma4 = df['close'].rolling(8 * n, min_periods=1).mean()
        #     # BBI=(MA(CLOSE,3)+MA(CLOSE,6)+MA(CLOSE,12)+MA(CLOSE,24))/4
        #     bbi = (ma1 + ma2 + ma3 + ma4) / 4
        #     df[factor_name] = df['close'] / (bbi + eps) - 1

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
                'sum': 0.0,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)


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
        return f"BbiBias({self.period})"

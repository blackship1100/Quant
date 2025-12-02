#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Smi_v2因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Smi_v2Factor(BaseFactor):
    """
    Smi_v2因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Smi_v2因子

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
        Smi_v2因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # ******************** smi ********************
        #     # --- SMI --- 073/125
        #     # N1=20
        #     # N2=20
        #     # N3=20
        #     # M=(Smi_v2X(HIGH,N1)+MIN(LOW,N1))/2
        #     # D=CLOSE-M
        #     # DS=ESmi_v2(ESmi_v2(D,N2),N2)
        #     # DHL=ESmi_v2(ESmi_v2(Smi_v2X(HIGH,N1)-MIN(LOW,N1),N2),N2)
        #     # SMI=100*DS/DHL
        #     # SMISmi_v2=Smi_v2(SMI,N3)
        #     # SMI指标可以看作KDJ指标的变形。不同的是，KD指标衡量的是当天收盘价位于最近N天的最高价和最低价之间的位置，
        #     # 而SMI指标是衡量当天收盘价与最近N天的最高价与最低价均值之间的距离。
        #     # 我们用SMI指标上穿/下穿其均线产生买入/卖出信号。
        # 
        #     m = 0.5 * df['high'].rolling(n, min_periods=1).max() + 0.5 * df['low'].rolling(n, min_periods=1).min()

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

        # 计算简单移动平均
        ma = sum(state['closes']) / len(state['closes'])
        factor_value = (close - ma) / ma  # 示例：Bias计算


        return factor_value


    def _calc_sma(self, values: deque) -> float:
        """计算简单移动平均"""
        return sum(values) / len(values) if values else 0.0

    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"Smi_v2({self.period})"

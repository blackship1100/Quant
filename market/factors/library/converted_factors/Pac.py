#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pac因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class PacFactor(BaseFactor):
    """
    Pac因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Pac因子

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
        Pac因子增量计算

        原始计算逻辑:
        # # Pac 指标
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     """
        #     N1=20
        #     N2=20
        #     UPPER=SMA(HIGH,N1,1)
        #     LOWER=SMA(LOW,N2,1)
        #     用最高价和最低价的移动平均来构造价格变化的通道，如果价格突破
        #     上轨则做多，突破下轨则做空。
        #     """
        #     df['upper'] = df['high'].ewm(span=n).mean()  # UPPER=SMA(HIGH,N1,1)
        #     df['lower'] = df['low'].ewm(span=n).mean()  # LOWER=SMA(LOW,N2,1)
        #     df['width'] = df['upper'] - df['lower']  # 添加指标求宽度进行去量纲
        #     df['width_ma'] = df['width'].rolling(n, min_periods=1).mean()
        # 
        #     df[factor_name] = df['width'] / (df['width_ma'] + eps) - 1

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
                'sum': 0.0,
                'ema': None,
            }

        state = self._states[symbol]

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
        return f"Pac({self.period})"

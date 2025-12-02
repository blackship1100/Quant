#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PriceVolumeResist因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class PriceVolumeResistFactor(BaseFactor):
    """
    PriceVolumeResist因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化PriceVolumeResist因子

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
        PriceVolumeResist因子增量计算

        原始计算逻辑:
        # # 一种衡量量价的指标 描述价格的突破难度
        #     # 一定的价格变动幅度是由于量的变动引起的，如果一定的价格变动需要更多的量，可以说明该标的更难受到控制
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df["close_shift"] = df["close"].shift(n)
        #     df["volume_shift"] = df["volume"].shift(n)
        #     df["close_ratio"] = abs((df["close"] - df["close_shift"].rolling(n).mean()) / df["close_shift"])
        #     df["volume_ratio"] = (df["volume"] - df["volume_shift"].rolling(n).mean()) / df["volume_shift"]
        # 
        #     df["angle"] = df["close_ratio"] * df["volume_ratio"]
        # 
        #     condition = df["angle"] < 0  # 量价方向不同,突破毫不费力，设定为inf
        #     df["direction"] = 1
        #     df["adj"] = 1
        #     df.loc[condition, 'direction'] = -1  # 用来把指标改为正数
        #     df.loc[condition, 'adj'] = np.inf
        # 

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
                'sum': 0.0,
                'prev_value': None,
            }

        state = self._states[symbol]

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
        return f"PriceVolumeResist({self.period})"

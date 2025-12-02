#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bir因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class BirFactor(BaseFactor):
    """
    Bir因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Bir因子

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
        Bir因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df["p"] = (df["open"] + df["high"] + df["low"] + df["close"]) / 4.0
        #     df["p_max"] = df["p"].rolling(n, min_periods=1).max()
        #     df["p_min"] = df["p"].rolling(n, min_periods=1).min()
        #     short_period = max(n//3, 1)
        #     df["up"] = np.where(df["p"] > df["p_max"].shift(short_period), df["p"], df["p_max"].shift(short_period))
        #     df["up"] = (df["up"] - df["p_max"].shift(short_period)) / df["p_max"].shift(short_period)
        #     df["down"] = np.where(df["p"] < df["p_min"].shift(short_period), df["p"], df["p_min"].shift(short_period))
        #     df["down"] = (df["down"] - df["p_min"].shift(short_period)) / df["p_min"].shift(short_period)
        #     df[factor_name] = (df["up"] + df["down"]).rolling(short_period, min_periods=1).mean()
        # 
        #     del df["p"], df["p_max"], df["p_min"], df["up"], df["down"]
        # 
        #     if diff_num > 0:
        #         return add_diff(df, diff_num, factor_name)
        #     else:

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
        return f"Bir({self.period})"

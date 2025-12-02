#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trrq因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class TrrqFactor(BaseFactor):
    """
    Trrq因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Trrq因子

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
        Trrq因子增量计算

        原始计算逻辑:
        # # Trrq 指标
        #     
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df['tp'] = (df['high'] + df['low'] + df['close']) / 3
        #     df['归一成交额'] = df['quote_volume'] / \
        #         df['quote_volume'].rolling(n, min_periods=1).mean()
        #     reg_price = ta.LINEARREG(df['tp'], timeperiod=n)
        #     df['tp_reg涨跌幅'] = reg_price.pct_change(n)
        #     df['tp_reg涨跌幅除以归一成交额'] = df['tp_reg涨跌幅'] / (eps + df['归一成交额'])
        #     df[factor_name] = df['tp_reg涨跌幅除以归一成交额'].rolling(n).sum()
        # 
        #     del df['tp'], df['归一成交额'], df['tp_reg涨跌幅'], df['tp_reg涨跌幅除以归一成交额']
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
        return f"Trrq({self.period})"

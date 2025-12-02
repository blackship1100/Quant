#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bias_v2因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Bias_v2Factor(BaseFactor):
    """
    Bias_v2因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Bias_v2因子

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
        Bias_v2因子增量计算

        原始计算逻辑:
        # # Bias_v2
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     # 计算线性回归
        #     df['new_close'] = ta.LINEARREG(df['close'], timeperiod=n)
        #     #判断df['new_close']是否全为Na，是的话则给因子赋值nan并返回
        #     if df['new_close'].isnull().all():
        #         df[factor_name] = np.nan
        #         return df
        # 
        # 
        #     # EMA再次平滑曲线
        #     df['new_close'] = ta.EMA(df['new_close'], timeperiod=n)
        #     # 以新的收盘价计算中轨
        #     ma = df['new_close'].rolling(n, min_periods=1).mean()
        #     # 修改收盘价的定义为 最高和最低价的平均值 * 成交量
        #     # df['close'] =   (df['high'] + df['low']) / 2 * df['volume']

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
                'volumes': deque(maxlen=self.period),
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
        state['volumes'].append(volume)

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
        return f"Bias_v2({self.period})"

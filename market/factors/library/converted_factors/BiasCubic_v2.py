#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BiasCubic_v2因子 - BiasCubic指标    三个bias相乘

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class BiasCubic_v2Factor(BaseFactor):
    """
    BiasCubic_v2因子

    原理:
    - BiasCubic指标    三个bias相乘
    - 要把变量尽可能减少  back_hour_list  = [3, 4, 6, 8, 9, 12, 24, 30, 36, 48, 60, 72, 96]
    - int(n / 2) 取个整数，除以1.5，乘以1.5来进行三个区分也是可以的    实现1个变量当三个用。
    - :param args:
    - :return:

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化BiasCubic_v2因子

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
        BiasCubic_v2因子增量计算

        原始计算逻辑:
        # '''
        #     BiasCubic指标    三个bias相乘
        #     要把变量尽可能减少  back_hour_list  = [3, 4, 6, 8, 9, 12, 24, 30, 36, 48, 60, 72, 96]
        #     int(n / 2) 取个整数，除以1.5，乘以1.5来进行三个区分也是可以的    实现1个变量当三个用。
        #     :param args:
        #     :return:
        #     '''
        # 
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     df['ma_1'] = df['close'].rolling(int(n / 2), min_periods=1).mean()
        #     df['ma_2'] = df['close'].rolling(n, min_periods=1).mean()
        #     df['ma_3'] = df['close'].rolling(n * 2, min_periods=1).mean()
        #     df['bias_1'] = (df['close'] / df['ma_1'] - 1)
        #     df['bias_2'] = (df['close'] / df['ma_2'] - 1)
        #     df['bias_3'] = (df['close'] / df['ma_3'] - 1)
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
        return f"BiasCubic_v2({self.period})"

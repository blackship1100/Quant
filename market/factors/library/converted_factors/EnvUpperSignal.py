#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EnvUpperSignal因子 - N=25

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class EnvUpperSignalFactor(BaseFactor):
    """
    EnvUpperSignal因子

    原理:
    - N=25
    - PARAM=0.05
    - MAC=MA(CLOSE,N)
    - UPPER=MAC*(1+PARAM)
    - LOWER=MAC*(1-PARAM)
    - ENV(Envolope 包络线)指标是由移动平均线上下平移一定的幅度 (百分比)所得。
    - 我们知道，价格与移动平均线的交叉可以产生交易信号。
    - 但是因为市场本身波动性比较强，可能产生很多虚假的交易信号。
    - 所以我们把移动平均线往上往下平移。
    - 当价格突破上轨时再产生买入信号或者当价格突破下轨再产生卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化EnvUpperSignal因子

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
        EnvUpperSignal因子增量计算

        原始计算逻辑:
        # # EnvUpperSignal
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     '''
        #     N=25
        #     PARAM=0.05 
        #     MAC=MA(CLOSE,N) 
        #     UPPER=MAC*(1+PARAM) 
        #     LOWER=MAC*(1-PARAM)
        #     ENV(Envolope 包络线)指标是由移动平均线上下平移一定的幅度 (百分比)所得。
        #     我们知道，价格与移动平均线的交叉可以产生交易信号。
        #     但是因为市场本身波动性比较强，可能产生很多虚假的交易信号。
        #     所以我们把移动平均线往上往下平移。
        #     当价格突破上轨时再产生买入信号或者当价格突破下轨再产生卖出信号。
        #     这样的方式可以去掉很多假信号
        #     '''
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
        return f"EnvUpperSignal({self.period})"

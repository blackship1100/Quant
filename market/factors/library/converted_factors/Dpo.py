#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dpo因子 - N=20

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class DpoFactor(BaseFactor):
    """
    Dpo因子

    原理:
    - N=20
    - DPO=CLOSE-REF(MA(CLOSE,N),N/2+1)
    - DPO 是当前价格与延迟的移动平均线的差值，
    - 通过去除前一段时间的移动平均价格来减少长期的趋势对短期价格波动的影响。
    - DPO>0 表示目前处于多头市场;
    - DPO<0 表示当前处于空头市场。
    - 我们通过 DPO 上穿/下穿 0 线来产生买入/卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Dpo因子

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
        Dpo因子增量计算

        原始计算逻辑:
        # # Dpo
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     
        #     '''
        #     N=20
        #     DPO=CLOSE-REF(MA(CLOSE,N),N/2+1)
        #     DPO 是当前价格与延迟的移动平均线的差值，
        #     通过去除前一段时间的移动平均价格来减少长期的趋势对短期价格波动的影响。
        #     DPO>0 表示目前处于多头市场;
        #     DPO<0 表示当前处于空头市场。
        #     我们通过 DPO 上穿/下穿 0 线来产生买入/卖出信号。
        #     '''
        # 
        #     df['median'] = df['close'].rolling(
        #         window=n, min_periods=1).mean()  # 计算中轨
        #     df[factor_name] = (df['close'] - df['median'].shift(int(n / 2) + 1)) / (df['median'] + eps)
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
                'prev_value': None,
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

        # TODO: 根据原始逻辑实现因子计算
        # 这里是自动生成的模板，需要根据原始因子逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])


        return factor_value



    def __str__(self) -> str:
        return f"Dpo({self.period})"

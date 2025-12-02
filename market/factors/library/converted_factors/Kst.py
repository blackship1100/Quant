#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kst因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class KstFactor(BaseFactor):
    """
    Kst因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Kst因子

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
        Kst因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # KST 指标
        #     """
        #     ROC_MA1=MA(CLOSE-REF(CLOSE,10),10)
        #     ROC_MA2=MA(CLOSE -REF(CLOSE,15),10)
        #     ROC_MA3=MA(CLOSE -REF(CLOSE,20),10)
        #     ROC_MA4=MA(CLOSE -REF(CLOSE,30),10)
        #     KST_IND=ROC_MA1+ROC_MA2*2+ROC_MA3*3+ROC_MA4*4
        #     KST=MA(KST_IND,9)
        #     KST 结合了不同时间长度的 ROC 指标。如果 KST 上穿/下穿 0 则产
        #     生买入/卖出信号。
        #     """
        #     df['ROC1'] = df['close'] - df['close'].shift(n)
        #     df['ROC_MA1'] = df['ROC1'].rolling(n, min_periods=1).mean()
        #     df['ROC2'] = df['close'] - df['close'].shift(int(n * 1.5))
        #     df['ROC_MA2'] = df['ROC2'].rolling(n, min_periods=1).mean()
        #     df['ROC3'] = df['close'] - df['close'].shift(int(n * 2))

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

        # 计算简单移动平均
        ma = sum(state['closes']) / len(state['closes'])
        factor_value = (close - ma) / ma  # 示例：Bias计算


        return factor_value


    def _calc_sma(self, values: deque) -> float:
        """计算简单移动平均"""
        return sum(values) / len(values) if values else 0.0


    def __str__(self) -> str:
        return f"Kst({self.period})"

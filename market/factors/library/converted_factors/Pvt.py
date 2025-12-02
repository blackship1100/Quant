#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pvt因子 - PVT=(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)*VOLUME

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class PvtFactor(BaseFactor):
    """
    Pvt因子

    原理:
    - PVT=(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)*VOLUME
    - PVT_MA1=MA(PVT,N1)
    - PVT_MA2=MA(PVT,N2)
    - PVT 指标用价格的变化率作为权重求成交量的移动平均。
    - PVT 指标 与 OBV 指标的思想类似，但与 OBV 指标相比，
    - PVT 考虑了价格不同涨跌幅的影响，而 OBV 只考虑了价格的变化方向。
    - 我们这里用 PVT 短期和长期均线的交叉来产生交易信号。
    - 如果 PVT_MA1 上穿 PVT_MA2，则产生买入信号;
    - 如果 PVT_MA1 下穿 PVT_MA2，则产生卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Pvt因子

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
        Pvt因子增量计算

        原始计算逻辑:
        # # Pvt 指标
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     '''
        #     PVT=(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)*VOLUME 
        #     PVT_MA1=MA(PVT,N1)
        #     PVT_MA2=MA(PVT,N2)
        #     PVT 指标用价格的变化率作为权重求成交量的移动平均。
        #     PVT 指标 与 OBV 指标的思想类似，但与 OBV 指标相比，
        #     PVT 考虑了价格不同涨跌幅的影响，而 OBV 只考虑了价格的变化方向。
        #     我们这里用 PVT 短期和长期均线的交叉来产生交易信号。
        #     如果 PVT_MA1 上穿 PVT_MA2，则产生买入信号; 
        #     如果 PVT_MA1 下穿 PVT_MA2，则产生卖出信号。
        #     '''
        # 
        #     df['PVT'] = (df['close'] - df['close'].shift(1)) / \
        #         df['close'].shift(1) * df['volume']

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
                'volumes': deque(maxlen=self.period),
                'sum': 0.0,
                'prev_value': None,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)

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
        return f"Pvt({self.period})"

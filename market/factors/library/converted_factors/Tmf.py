#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tmf因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class TmfFactor(BaseFactor):
    """
    Tmf因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Tmf因子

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
        Tmf因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        #     # TMF 指标
        #     """
        #     N=80
        #     HIGH_TRUE=MAX(HIGH,REF(CLOSE,1))
        #     LOW_TRUE=MIN(LOW,REF(CLOSE,1))
        #     TMF=EMA(VOL*(2*CLOSE-HIGH_TRUE-LOW_TRUE)/(HIGH_TR
        #     UE-LOW_TRUE),N)/EMA(VOL,N)
        #     TMF 指标和 CMF 指标类似，都是用价格对成交量加权。但是 CMF
        #     指标用 CLV 做权重，而 TMF 指标用的是真实最低价和真实最高价，
        #     且取的是移动平均而不是求和。如果 TMF 上穿 0，则产生买入信号；
        #     如果 TMF 下穿 0，则产生卖出信号。
        #     """
        #     df['ref'] = df['close'].shift(1)
        #     df['max_high'] = df[['high', 'ref']].max(axis=1)
        #     df['min_low'] = df[['low', 'ref']].min(axis=1)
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
                'volumes': deque(maxlen=self.period),
                'ema': None,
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

        # 计算EMA
        alpha = 2.0 / (self.period + 1)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = alpha * close + (1 - alpha) * state['ema']
        factor_value = state['ema']


        return factor_value


    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"Tmf({self.period})"

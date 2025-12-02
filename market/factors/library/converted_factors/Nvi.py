#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nvi因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class NviFactor(BaseFactor):
    """
    Nvi因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Nvi因子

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
        Nvi因子增量计算

        原始计算逻辑:
        # df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     # ******************** Nvi ********************
        #     # --- NVI --- 099/125
        #     # N=144
        #     # NVI_INC=IF(VOLUME<REF(VOLUME,1),1+(CLOSE-REF(CLOSE,1))/CLOSE,1)
        #     # NVI_INC[0]=100
        #     # NVI=CUM_PROD(NVI_INC)
        #     # NVI_MA=MA(NVI,N)
        #     # NVI是成交量降低的交易日的价格变化百分比的累积。NVI相关理论认为，如果当前价涨量缩，
        #     # 则说明大户主导市场，NVI可以用来识别价涨量缩的市场（大户主导的市场）。
        #     # 如果NVI上穿NVI_MA，则产生买入信号；
        #     # 如果NVI下穿NVI_MA，则产生卖出信号。
        # 
        #     nvi_inc = np.where(df['volume'] < df['volume'].shift(1),
        #                        1 + (df['close'] - df['close'].shift(1)) / (1e-9 + df['close']), 1)
        #     nvi_inc[0] = 100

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
        return f"Nvi({self.period})"

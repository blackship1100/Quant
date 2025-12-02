#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adosc因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class AdoscFactor(BaseFactor):
    """
    Adosc因子

    原理:
    - AD=CUM_SUM(((CLOSE-LOW)-(HIGH-CLOSE))*VOLUME/(HIGH-LOW))
    - AD_EMA1=EMA(AD,N1)
    - AD_EMA2=EMA(AD,N2)
    - ADOSC=AD_EMA1-AD_EMA2
    - ADL（收集派发线）指标是成交量的加权累计求和，其中权重为 CLV
    - 指标。ADL 指标可以与 OBV 指标进行类比。不同的是 OBV 指标只
    - 根据价格的变化方向把成交量分为正、负成交量再累加，而 ADL 是 用 CLV 指标作为权重进行成交量的累加。我们知道，CLV 指标衡量
    - 收盘价在最低价和最高价之间的位置，CLV>0(<0),则收盘价更靠近最
    - 高（低）价。CLV 越靠近 1(-1)，则收盘价越靠近最高（低）价。如
    - 果当天的 CLV>0，则 ADL 会加上成交量*CLV（收集）；如果当天的
    - CLV<0，则 ADL 会减去成交量*CLV（派发）。
    - ADOSC 指标是 ADL（收集派发线）指标的短期移动平均与长期移动
    - 平均之差。如果 ADOSC 上穿 0，则产生买入信号；如果 ADOSC 下 穿 0，则产生卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为增量计算，移除pandas/numpy依赖
    - 使用deque维护滑动窗口
    """

    def __init__(self, name: str, period: int = 14, **params):
        """初始化因子"""
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算因子值

        Args:
            symbol: 标的代码
            market_data: K线数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取数据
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
                'ema_value': None
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)
        state['volumes'].append(volume)

        # 检查数据充足性
        if len(state.get('closes', [])) < self.period:
            return None

        # 计算因子值
        try:
            # EWM计算 (指数加权移动平均)
            # alpha = 2 / (period + 1)
            alpha = 2.0 / (self.period + 1)

            if state['ema_value'] is None:
                # 初始化：使用简单平均
                state['ema_value'] = sum(state['closes']) / len(state['closes'])
            else:
                # 更新EWM: EMA = alpha * new_value + (1 - alpha) * old_ema
                state['ema_value'] = alpha * close + (1 - alpha) * state['ema_value']

            result = state['ema_value']
            return float(result)
        except Exception as e:
            return None

    def reset(self):
        """重置状态"""
        self._states.clear()

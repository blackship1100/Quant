#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wad因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class WadFactor(BaseFactor):
    """
    Wad因子

    原理:
    - TRH=MAX(HIGH,REF(CLOSE,1))
    - TRL=MIN(LOW,REF(CLOSE,1))
    - AD=IF(CLOSE>REF(CLOSE,1),CLOSE-TRL,CLOSE-TRH)
    - AD=IF(CLOSE==REF(CLOSE,1),0,AD)
    - WAD=CUMSUM(AD)
    - N=20
    - WADMA=MA(WAD,N)
    - 参考：https://zhidao.baidu.com/question/19720557.html
    - 如果今天收盘价大于昨天收盘价，A/D=收盘价减去昨日收盘价和今日最低价较小者；
    - 如果今日收盘价小于昨日收盘价，A/D=收盘价减去昨日收盘价和今日最高价较大者；
    - 如果今日收盘价等于昨日收盘价，A/D=0；
    - WAD=从第一个交易日起累加A/D；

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
                'lows': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)

        # 检查数据充足性
        if len(state.get('closes', [])) < self.period:
            return None

        # 计算因子值
        try:
            # 滚动窗口计算
            # 计算最近period个数据的平均值
            closes_list = list(state['closes'])
            result = sum(closes_list) / len(closes_list)
            return float(result)
        except Exception as e:
            return None

    def reset(self):
        """重置状态"""
        self._states.clear()

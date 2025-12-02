#!/usr/bin/env python3
"""
Vwapbias因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class VwapbiasFactor(BaseFactor):
    """
    Vwapbias因子

    原理:
    将bias 的close替换成vwap
    
    
        N=20
        WVAD=SUM(((CLOSE-OPEN)/(HIGH-LOW)*VOLUME),N)
        WVAD 是用价格信息对成交量加权的价量指标，用来比较开盘到收盘
        期间多空双方的力量。WVAD 的构造与 CMF 类似，但是 CMF 的权
        值用的是 CLV(反映收盘价在最高价、最低价之间的位置)，而 WVAD
        用的是收盘价与开盘价的距离（即蜡烛图的实体部分的长度）占最高
        价与最低价的距离的比例，且没有再除以成交量之和。
        WVAD 上穿 0 线，代表买方力量强；
        WVAD 下穿 0 线，代表卖方力量强。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        ma = sum(state['closes']) / len(state['closes'])

        if abs(ma) < 1e-8:
            return 0.0

        result = current_close / ma - 1.0
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()

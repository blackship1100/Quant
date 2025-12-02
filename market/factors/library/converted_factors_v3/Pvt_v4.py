#!/usr/bin/env python3
"""
Pvt_v4因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Pvt_v4Factor(BaseFactor):
    """
    Pvt_v4因子

    原理:
    PVT=(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)*VOLUME
        PVT_MA1=MA(PVT,N1)
        PVT_MA2=MA(PVT,N2)
        PVT 指标用价格的变化率作为权重求成交量的移动平均。PVT 指标
        与 OBV 指标的思想类似，但与 OBV 指标相比，PVT 考虑了价格不
        同涨跌幅的影响，而 OBV 只考虑了价格的变化方向。我们这里用 PVT
        短期和长期均线的交叉来产生交易信号。
        如果 PVT_MA1 上穿 PVT_MA2，则产生买入信号；
        如果 PVT_MA1 下穿 PVT_MA2，则产生卖出信号。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 14, **params):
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

#!/usr/bin/env python3
"""
Vao_v2因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Vao_v2Factor(BaseFactor):
    """
    Vao_v2因子

    原理:
    # VAO 指标
        WEIGHTED_VOLUME=VOLUME*(CLOSE-(HIGH+LOW)/2) 
        VAO=REF(VAO,1)+WEIGHTED_VOLUME
        N1=10
        N2=30
        VAO_MA1=MA(VAO,N1) 
        VAO_MA2=MA(VAO,N2)
        
        VAO 与 PVT 类似，都综合考虑成交量和价格,以价格的变化为权重对成交量进行加权。
        但是 PVT 考虑的是两天的价格变化率，而 VAO 考虑的是日内的价格。
        当 VAO 的短期均线上穿 VAO 的长期均线时，做多;反之做空。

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

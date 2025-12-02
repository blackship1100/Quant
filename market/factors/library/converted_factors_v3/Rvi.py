#!/usr/bin/env python3
"""
Rvi因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RviFactor(BaseFactor):
    """
    Rvi因子

    原理:
    N1=10
        N2=20
        STD=STD(CLOSE,N)
        USTD=SUM(IF(CLOSE>REF(CLOSE,1),STD,0),N2)
        DSTD=SUM(IF(CLOSE<REF(CLOSE,1),STD,0),N2)
        RVI=100*USTD/(USTD+DSTD)
        RVI 的计算方式与 RSI 一样，不同的是将 RSI 计算中的收盘价变化值
        替换为收盘价在过去一段时间的标准差，用来反映一段时间内上升
        的波动率和下降的波动率的对比。我们也可以像计算 RSI 指标时一样
        先对公式中的 USTD 和 DSTD 作移动平均得到 USTD_MA 和
        DSTD_MA 再求出 RVI=100*USTD_MV/(USTD_MV+DSTD_MV)。
        RVI 的用法与 RSI 一样。通常认为当 RVI 大于 70，市场处于强势上
        涨甚至达到超买的状态；当 RVI 小于 30，市场处于强势下跌甚至达
        到超卖的状态。当 RVI 跌到 30 以下又上穿 30 时，通常认为股价要
        从超卖的状态反弹；当 RVI 超过 70 又下穿 70 时，通常认为市场要
        从超买的状态回落了。
        如果 RVI 上穿 30，则产生买入信号；
        如果 RVI 下穿 70，则产生卖出信号。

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

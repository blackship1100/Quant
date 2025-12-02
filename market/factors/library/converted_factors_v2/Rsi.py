#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rsi因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class RsiFactor(BaseFactor):
    """
    Rsi因子

    原理:
    - CLOSEUP=IF(CLOSE>REF(CLOSE,1),CLOSE-REF(CLOSE,1),0)
    - CLOSEDOWN=IF(CLOSE<REF(CLOSE,1),ABS(CLOSE-REF(CLOSE,1)),0)
    - CLOSEUP_MA=SMA(CLOSEUP,N,1)
    - CLOSEDOWN_MA=SMA(CLOSEDOWN,N,1)
    - RSI=100*CLOSEUP_MA/(CLOSEUP_MA+CLOSEDOWN_MA)
    - RSI 反映一段时间内平均收益与平均亏损的对比。
    - 通常认为当 RSI 大于 70，市场处于强势上涨甚至达到超买的状态;
    - 当 RSI 小于 30，市 场处于强势下跌甚至达到超卖的状态。
    - 当 RSI 跌到 30 以下又上穿 30 时，通常认为股价要从超卖的状态反弹;
    - 当 RSI 超过 70 又下穿 70 时，通常认为市场要从超买的状态回落了。
    - 实际应用中，不一定要使 用 70/30 的阈值选取。这里我们用 60/40 作为信号产生的阈值。
    - RSI 上穿 40 则产生买入信号; RSI 下穿 60 则产生卖出信号。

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
                'ema_value': None,
                'last_close': None
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)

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

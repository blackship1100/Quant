#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
legacy_adapter因子 - 旧因子适配器 - 让函数式因子可以在新系统中使用

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Legacy_adapterFactor(BaseFactor):
    """
    legacy_adapter因子

    原理:
    旧因子适配器 - 让函数式因子可以在新系统中使用

    此适配器将旧的pandas函数式因子包装成新的类因子接口
    允许在不重写所有因子的情况下使用这些因子

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化legacy_adapter因子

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
        legacy_adapter因子增量计算

        原始计算逻辑:
        # 旧因子适配器 - 让函数式因子可以在新系统中使用

        # 此适配器将旧的pandas函数式因子包装成新的类因子接口
        # 允许在不重写所有因子的情况下使用这些因子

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
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'opens': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period),
                'initialized': False
            }

        state = self._states[symbol]

        # 添加新数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)
        state['opens'].append(open_price)
        state['volumes'].append(volume)

        # 检查是否有足够数据
        if len(state['closes']) < self.period:
            return None

        # TODO: 实现具体的因子计算逻辑
        # 这里需要根据原始公式实现增量计算
        # 以下是示例代码，需要根据实际公式修改

        try:
            # 示例：简单移动平均
            result = sum(state['closes']) / len(state['closes'])
            return float(result)
        except Exception as e:
            print(f"{symbol} legacy_adapter计算错误: {e}")
            return None

    def reset(self):
        """重置因子状态"""
        self._states.clear()

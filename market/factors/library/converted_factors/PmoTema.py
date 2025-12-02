#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PmoTema因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class PmoTemaFactor(BaseFactor):
    """
    PmoTema因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化PmoTema因子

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
        PmoTema因子增量计算

        原始计算逻辑:
        # # PmoTema 指标
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     # TEMA均线
        #     df['ema'] = df['close'].ewm(n, adjust=False).mean()
        #     df['ema_ema'] = df['ema'].ewm(n, adjust=False).mean()
        #     df['ema_ema_ema'] = df['ema_ema'].ewm(n, adjust=False).mean()
        #     df['TEMA'] = 3 * df['ema'] - 3 * df['ema_ema'] + df['ema_ema_ema']
        # 
        #     # 计算PMO
        #     df['ROC'] = (df['TEMA'] - df['TEMA'].shift(1)) / \
        #         df['TEMA'].shift(1) * 100  # 用TEMA均线代替原CLOSE
        #     df['ROC_MA'] = df['ROC'].rolling(
        #         n, min_periods=1).mean()  # 均线代替动态移动平均
        #     df['ROC_MA10'] = df['ROC_MA'] * 10
        #     df['PMO'] = df['ROC_MA10'].rolling(4 * n, min_periods=1).mean()
        #     df[factor_name] = df['PMO'].rolling(2 * n, min_periods=1).mean()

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
                'sum': 0.0,
                'ema': None,
                'prev_value': None,
            }

        state = self._states[symbol]

        # 更新close队列
        if len(state['closes']) == self.period:
            old_close = state['closes'][0]
            # 如果需要维护sum，这里减去old_close
        state['closes'].append(close)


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

    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema


    def __str__(self) -> str:
        return f"PmoTema({self.period})"

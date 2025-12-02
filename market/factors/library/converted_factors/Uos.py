#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Uos因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class UosFactor(BaseFactor):
    """
    Uos因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Uos因子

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
        Uos因子增量计算

        原始计算逻辑:
        # # Uos指标
        #     df = args[0]
        #     n  = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]
        # 
        #     M = n
        #     N = 2 * n
        #     O = 4 * n
        #     df['ref_close'] = df['close'].shift(1)
        #     df['TH'] = df[['high', 'ref_close']].max(axis=1)
        #     df['TL'] = df[['low', 'ref_close']].min(axis=1)
        #     df['TR'] = df['TH'] - df['TL']
        #     df['XR'] = df['close'] - df['TL']
        #     df['XRM'] = df['XR'].rolling(M).sum() / df['TR'].rolling(M).sum()
        #     df['XRN'] = df['XR'].rolling(N).sum() / df['TR'].rolling(N).sum()
        #     df['XRO'] = df['XR'].rolling(O).sum() / df['TR'].rolling(O).sum()
        #     df[factor_name] = 100 * (df['XRM'] * N * O + df['XRN'] * M * O + df['XRO'] * M * N) / (M * N + M * O + N * O)
        # 
        #     # 删除多余列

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

        # TODO: 根据原始逻辑实现因子计算
        # 这里是自动生成的模板，需要根据原始因子逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])


        return factor_value



    def __str__(self) -> str:
        return f"Uos({self.period})"

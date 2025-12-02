#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vwapbias因子 - 技术指标

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class VwapbiasFactor(BaseFactor):
    """
    Vwapbias因子

    原理:
    - 待补充计算原理

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化Vwapbias因子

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
        Vwapbias因子增量计算

        原始计算逻辑:
        # # WVAD 指标
        #     """
        #     将bias 的close替换成vwap
        # 
        # 
        #     N=20
        #     WVAD=SUM(((CLOSE-OPEN)/(HIGH-LOW)*VOLUME),N)
        #     WVAD 是用价格信息对成交量加权的价量指标，用来比较开盘到收盘
        #     期间多空双方的力量。WVAD 的构造与 CMF 类似，但是 CMF 的权
        #     值用的是 CLV(反映收盘价在最高价、最低价之间的位置)，而 WVAD
        #     用的是收盘价与开盘价的距离（即蜡烛图的实体部分的长度）占最高
        #     价与最低价的距离的比例，且没有再除以成交量之和。
        #     WVAD 上穿 0 线，代表买方力量强；
        #     WVAD 下穿 0 线，代表卖方力量强。
        # 
        #     """
        #     df = args[0]
        #     n = args[1]
        #     diff_num = args[2]
        #     factor_name = args[3]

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
                'volumes': deque(maxlen=self.period),
                'sum': 0.0,
            }

        state = self._states[symbol]

        state['volumes'].append(volume)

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


    def __str__(self) -> str:
        return f"Vwapbias({self.period})"

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MACD因子 - 移动平均收敛发散指标 (完全增量计算版本)

MACD是最常用的趋势跟踪指标，通过快慢EMA的差值判断趋势
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class MACDFactor(BaseFactor):
    """
    MACD因子 - 趋势类因子

    原理:
    - DIF = EMA(short) - EMA(long)  # 快慢线差值
    - DEA = EMA(DIF, signal)         # 信号线
    - MACD = 2 * (DIF - DEA)         # 柱状图
    - 因子值 = MACD / MA(MACD) - 1   # 归一化

    因子特征:
    - MACD > 0: 快线在慢线上方，多头趋势
    - MACD < 0: 快线在慢线下方，空头趋势
    - MACD金叉(从负变正): 买入信号
    - MACD死叉(从正变负): 卖出信号
    - 柱状图扩大: 趋势加速
    - 柱状图收缩: 趋势减弱

    典型参数:
    - 标准: (12, 26, 9)
    - 快速: (6, 13, 5)
    - 慢速: (19, 39, 9)
    """

    def __init__(self, name: str, period: int = 12, **params):
        """
        初始化MACD因子

        Args:
            name: 因子名称
            period: 短周期，默认12
                   长周期 = 3 * period (默认36)
                   信号周期 = int(1.618 * period) (默认19)
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.short_period = period
        self.long_period = 3 * period
        self.signal_period = int(1.618 * period)

        # EMA平滑系数
        self.alpha_short = 2.0 / (self.short_period + 1)
        self.alpha_long = 2.0 / (self.long_period + 1)
        self.alpha_signal = 2.0 / (self.signal_period + 1)

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        MACD增量计算 - O(1)时间复杂度

        算法:
        1. 增量更新EMA_short和EMA_long
        2. 计算DIF = EMA_short - EMA_long
        3. 增量更新DEA (DIF的EMA)
        4. 计算MACD = 2 * (DIF - DEA)
        5. 维护MACD滑动窗口计算MA
        6. 返回归一化值: MACD / MA(MACD) - 1
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None,
                'dea': None,
                'macd_queue': deque(maxlen=self.signal_period),
                'macd_sum': 0.0,
                'initialized': False
            }

        state = self._states[symbol]

        # 初始化EMA
        if state['ema_short'] is None:
            state['ema_short'] = current_price
            state['ema_long'] = current_price
            return None

        # 增量更新EMA_short
        state['ema_short'] = (self.alpha_short * current_price +
                             (1 - self.alpha_short) * state['ema_short'])

        # 增量更新EMA_long
        state['ema_long'] = (self.alpha_long * current_price +
                            (1 - self.alpha_long) * state['ema_long'])

        # 计算DIF
        dif = state['ema_short'] - state['ema_long']

        # 初始化DEA
        if state['dea'] is None:
            state['dea'] = dif
            return None

        # 增量更新DEA (DIF的EMA)
        state['dea'] = self.alpha_signal * dif + (1 - self.alpha_signal) * state['dea']

        # 计算MACD
        macd = 2 * (dif - state['dea'])

        # 维护MACD滑动窗口
        macd_queue = state['macd_queue']

        if len(macd_queue) == self.signal_period:
            old_macd = macd_queue[0]
            state['macd_sum'] -= old_macd

        macd_queue.append(macd)
        state['macd_sum'] += macd

        # 数据预热
        if len(macd_queue) < self.signal_period:
            return None

        # 计算MACD的MA
        macd_ma = state['macd_sum'] / self.signal_period

        # 归一化因子值
        if abs(macd_ma) < 1e-10:
            return 0.0

        factor_value = (macd / macd_ma) - 1

        return factor_value

    def get_macd_components(self, symbol: str) -> Optional[Dict]:
        """
        获取MACD组成部分（用于绘图和分析）

        Returns:
            {'dif': float, 'dea': float, 'macd': float}
        """
        if symbol not in self._states:
            return None

        state = self._states[symbol]

        if state['dea'] is None:
            return None

        dif = state['ema_short'] - state['ema_long']
        dea = state['dea']
        macd = 2 * (dif - dea)

        return {
            'dif': dif,
            'dea': dea,
            'macd': macd,
            'ema_short': state['ema_short'],
            'ema_long': state['ema_long']
        }

    def get_signal(self, symbol: str) -> str:
        """
        获取MACD交易信号

        Returns:
            信号字符串
        """
        components = self.get_macd_components(symbol)
        if not components:
            return "数据不足"

        dif = components['dif']
        dea = components['dea']
        macd = components['macd']

        if macd > 0:
            if dif > dea:
                return "强多头 ⬆️⬆️"
            else:
                return "多头 ⬆️"
        else:
            if dif < dea:
                return "强空头 ⬇️⬇️"
            else:
                return "空头 ⬇️"

    def detect_cross(self, symbol: str, prev_macd: float, curr_macd: float) -> Optional[str]:
        """
        检测MACD金叉/死叉

        Args:
            symbol: 标的代码
            prev_macd: 上一个MACD值
            curr_macd: 当前MACD值

        Returns:
            '金叉' 或 '死叉' 或 None
        """
        if prev_macd <= 0 and curr_macd > 0:
            return "金叉 🔥"
        elif prev_macd >= 0 and curr_macd < 0:
            return "死叉 ❄️"
        return None

    def __str__(self) -> str:
        return f"MACD({self.short_period},{self.long_period},{self.signal_period})"


# 测试代码
if __name__ == '__main__':
    import sys
    sys.path.insert(0, '/home/jovyan/work/lxk/quant')

    from events import KlineEvent
    from datetime import datetime

    # 创建MACD因子
    macd_factor = MACDFactor('MACD', period=12)

    print(f"测试 {macd_factor} 因子")
    print(f"参数: 短周期={macd_factor.short_period}, 长周期={macd_factor.long_period}, "
          f"信号周期={macd_factor.signal_period}")
    print("=" * 90)
    print(f"{'序号':<6} {'价格':<10} {'DIF':<10} {'DEA':<10} {'MACD':<10} {'因子值':<12} {'信号'}")
    print("-" * 90)

    # 模拟上涨趋势的K线数据
    symbol = 'BTCUSDT'
    prices = []

    # 生成模拟价格：先下跌后上涨
    base_price = 100
    for i in range(50):
        if i < 25:
            # 下跌趋势
            price = base_price - i * 0.5
        else:
            # 上涨趋势
            price = base_price - 25 * 0.5 + (i - 25) * 0.8
        prices.append(price)

    prev_macd_value = None

    for i, price in enumerate(prices, 1):
        kline = KlineEvent(
            symbol=symbol,
            timestamp=datetime.now().timestamp(),
            open=price - 0.2,
            high=price + 0.3,
            low=price - 0.3,
            close=price,
            volume=1000
        )

        factor_value = macd_factor.calculate(symbol, kline)
        components = macd_factor.get_macd_components(symbol)

        if factor_value is None or components is None:
            print(f"{i:<6} {price:<10.2f} {'预热中...':<60}")
            continue

        dif = components['dif']
        dea = components['dea']
        macd = components['macd']

        # 检测金叉/死叉
        cross_signal = ""
        if prev_macd_value is not None:
            cross = macd_factor.detect_cross(symbol, prev_macd_value, macd)
            if cross:
                cross_signal = cross

        prev_macd_value = macd

        signal = macd_factor.get_signal(symbol)

        print(f"{i:<6} {price:<10.2f} {dif:<10.3f} {dea:<10.3f} {macd:<10.3f} "
              f"{factor_value:<12.4f} {signal:<15} {cross_signal}")

    print("\n✅ MACD因子测试完成")

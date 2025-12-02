#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bias因子 - 乖离率 (完全增量计算版本)

乖离率是价格与移动平均线的偏离程度，用于判断价格偏离趋势的程度
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class BiasFactor(BaseFactor):
    """
    Bias因子 - 偏离度类因子

    原理:
    - Bias = (Price / MA) - 1
    - 衡量价格相对于均线的偏离程度

    因子特征:
    - Bias > 0: 价格在均线上方，多头
    - Bias < 0: 价格在均线下方，空头
    - |Bias| 越大，偏离越大，越可能均值回归
    - 常用于均值回归策略

    典型阈值:
    - Bias > 0.03 (3%): 可能超买
    - Bias < -0.03 (-3%): 可能超卖
    """

    def __init__(self, name: str, period: int = 20, **params):
        """
        初始化Bias因子

        Args:
            name: 因子名称
            period: MA周期，默认20
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Bias增量计算 - O(1)时间复杂度

        算法:
        1. 维护price队列和sum
        2. 计算MA = sum / period
        3. 计算Bias = (current_price / MA) - 1
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'sum': 0.0
            }

        state = self._states[symbol]
        prices = state['prices']

        # 如果窗口已满，减去最老的价格
        if len(prices) == self.period:
            old_price = prices[0]
            state['sum'] -= old_price

        # 添加新价格
        prices.append(current_price)
        state['sum'] += current_price

        # 数据不足
        if len(prices) < self.period:
            return None

        # 计算MA
        ma = state['sum'] / self.period

        # 计算Bias
        if ma == 0:
            return 0.0

        bias = (current_price / ma) - 1

        return bias

    def get_signal(self, bias_value: float, threshold: float = 0.03) -> str:
        """
        获取交易信号

        Args:
            bias_value: Bias值
            threshold: 阈值（默认3%）

        Returns:
            信号字符串
        """
        if bias_value > threshold:
            return f"超买({bias_value*100:.2f}%)"
        elif bias_value < -threshold:
            return f"超卖({bias_value*100:.2f}%)"
        elif bias_value > 0:
            return f"偏多({bias_value*100:.2f}%)"
        else:
            return f"偏空({bias_value*100:.2f}%)"

    def get_trend_strength(self, bias_value: float) -> str:
        """
        判断趋势强度

        Args:
            bias_value: Bias值

        Returns:
            趋势强度描述
        """
        abs_bias = abs(bias_value)

        if abs_bias > 0.05:
            return "强势"
        elif abs_bias > 0.02:
            return "中等"
        else:
            return "弱势"

    def __str__(self) -> str:
        return f"Bias({self.period})"


# 测试代码
if __name__ == '__main__':
    import sys
    sys.path.insert(0, '/home/jovyan/work/lxk/quant')

    from events import KlineEvent
    from datetime import datetime

    # 创建Bias因子
    bias_factor = BiasFactor('Bias', period=20)

    # 模拟K线数据
    symbol = 'BTCUSDT'
    prices = [100, 102, 101, 105, 108, 107, 110, 112, 111, 115,
              118, 116, 120, 122, 121, 125, 128, 127, 130, 132,
              135, 133, 138, 140, 139, 143, 145, 144, 148, 150]

    print(f"测试 Bias({bias_factor.period}) 因子")
    print("=" * 70)
    print(f"{'序号':<6} {'价格':<10} {'Bias值':<15} {'MA':<12} {'信号'}")
    print("-" * 70)

    for i, price in enumerate(prices, 1):
        kline = KlineEvent(
            symbol=symbol,
            timestamp=datetime.now().timestamp(),
            open=price - 0.5,
            high=price + 0.5,
            low=price - 1.0,
            close=price,
            volume=1000
        )

        bias_value = bias_factor.calculate(symbol, kline)

        if bias_value is None:
            bias_str = "None (数据预热)"
            ma_str = "-"
            signal = "等待"
        else:
            # 计算MA用于显示
            state = bias_factor._states[symbol]
            ma = state['sum'] / len(state['prices'])

            bias_str = f"{bias_value:+.4f} ({bias_value*100:+.2f}%)"
            ma_str = f"{ma:.2f}"
            signal = bias_factor.get_signal(bias_value)

        print(f"{i:<6} {price:<10.2f} {bias_str:<15} {ma_str:<12} {signal}")

    print("\n✅ Bias因子测试完成")

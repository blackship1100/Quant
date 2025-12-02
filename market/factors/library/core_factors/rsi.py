#!/usr/bin/env python3
"""
RSI因子 - 相对强弱指标 (Relative Strength Index)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RSIFactor(BaseFactor):
    """
    RSI因子 - 动量类因子

    原理：
    CLOSEUP=IF(CLOSE>REF(CLOSE,1),CLOSE-REF(CLOSE,1),0)
    CLOSEDOWN=IF(CLOSE<REF(CLOSE,1),ABS(CLOSE-REF(CLOSE,1)),0)
    CLOSEUP_MA=EMA(CLOSEUP,N)
    CLOSEDOWN_MA=EMA(CLOSEDOWN,N)
    RSI=100*CLOSEUP_MA/(CLOSEUP_MA+CLOSEDOWN_MA)

    因子特征：
    - 范围：0-100 (实际实现为0-1，不乘100)
    - 超买：> 0.7
    - 超卖：< 0.3
    - 均值回归特性

    实现细节：
    - 使用EWM (指数加权移动平均) 计算上涨和下跌的平均值
    - alpha = 2 / (period + 1)
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # EWM的alpha参数
        self.alpha = 2.0 / (self.period + 1)

        # RSI增量计算状态
        self._rsi_states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        RSI增量计算

        算法：
        1. 计算价格变化 diff = close - last_close
        2. up = max(diff, 0), down = max(-diff, 0)
        3. avg_up = EMA(up), avg_down = EMA(down)
        4. RSI = avg_up / (avg_up + avg_down)
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._rsi_states:
            self._rsi_states[symbol] = {
                'last_close': current_price,
                'avg_up': None,    # 上涨EMA
                'avg_down': None,  # 下跌EMA
                'count': 0
            }
            return None

        state = self._rsi_states[symbol]

        # 计算价格变化
        diff = current_price - state['last_close']
        state['last_close'] = current_price

        # 分离上涨和下跌
        up = max(diff, 0.0)
        down = max(-diff, 0.0)

        # 更新EMA
        if state['avg_up'] is None:
            # 初始化：第一个值作为初始EMA
            state['avg_up'] = up
            state['avg_down'] = down
            state['count'] = 1
            return None  # 至少需要2个数据点
        else:
            # EWM更新: new_ema = alpha * new_value + (1 - alpha) * old_ema
            state['avg_up'] = self.alpha * up + (1 - self.alpha) * state['avg_up']
            state['avg_down'] = self.alpha * down + (1 - self.alpha) * state['avg_down']
            state['count'] += 1

        # 需要至少period个数据点才开始输出
        if state['count'] < self.period:
            return None

        # 计算RSI
        denominator = state['avg_up'] + state['avg_down']
        if denominator == 0:
            return 0.5  # 没有变化时返回中性值

        rsi = state['avg_up'] / denominator

        return float(rsi)

    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 0.7,   # 超买线
            'oversold': 0.3,     # 超卖线
            'neutral': 0.5       # 中性线
        }

    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()

        if value > thresholds['overbought']:
            return f"超买({value:.3f})"
        elif value < thresholds['oversold']:
            return f"超卖({value:.3f})"
        else:
            return f"中性({value:.3f})"

    def reset(self):
        """重置状态"""
        self._rsi_states.clear()

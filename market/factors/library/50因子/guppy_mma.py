#!/usr/bin/env python3
"""顾比复合移动平均线 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class GuppyMMAFactor(BaseFactor):
    """顾比复合移动平均线 (Guppy Multiple Moving Average)

    原理: 使用12条EMA构成两个组：
          短期组: EMA(3,5,8,10,12,15) - 交易者行为
          长期组: EMA(30,35,40,45,50,60) - 投资者行为

          当短期组在长期组之上时看涨，之下时看跌
          金叉: 短期组突破长期组向上
          死叉: 短期组跌破长期组向下
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        # 短期EMA组（交易者）
        self.short_periods = [3, 5, 8, 10, 12, 15]
        # 长期EMA组（投资者）
        self.long_periods = [30, 35, 40, 45, 50, 60]

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.long_periods) + 20

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
        """计算EMA"""
        alpha = 2.0 / (period + 1.0)
        if prev_ema is None:
            return value
        return alpha * value + (1 - alpha) * prev_ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                # 短期EMA组
                's_ema_3': None,
                's_ema_5': None,
                's_ema_8': None,
                's_ema_10': None,
                's_ema_12': None,
                's_ema_15': None,
                # 长期EMA组
                'l_ema_30': None,
                'l_ema_35': None,
                'l_ema_40': None,
                'l_ema_45': None,
                'l_ema_50': None,
                'l_ema_60': None,
                # 上一周期的顶底值（用于检测金死叉）
                'prev_s_top': None,
                'prev_s_bot': None,
                'prev_l_top': None,
                'prev_l_bot': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 1. 计算短期EMA组
        state['s_ema_3'] = self._calculate_ema(current_close, state['s_ema_3'], 3)
        state['s_ema_5'] = self._calculate_ema(current_close, state['s_ema_5'], 5)
        state['s_ema_8'] = self._calculate_ema(current_close, state['s_ema_8'], 8)
        state['s_ema_10'] = self._calculate_ema(current_close, state['s_ema_10'], 10)
        state['s_ema_12'] = self._calculate_ema(current_close, state['s_ema_12'], 12)
        state['s_ema_15'] = self._calculate_ema(current_close, state['s_ema_15'], 15)

        # 2. 计算长期EMA组
        state['l_ema_30'] = self._calculate_ema(current_close, state['l_ema_30'], 30)
        state['l_ema_35'] = self._calculate_ema(current_close, state['l_ema_35'], 35)
        state['l_ema_40'] = self._calculate_ema(current_close, state['l_ema_40'], 40)
        state['l_ema_45'] = self._calculate_ema(current_close, state['l_ema_45'], 45)
        state['l_ema_50'] = self._calculate_ema(current_close, state['l_ema_50'], 50)
        state['l_ema_60'] = self._calculate_ema(current_close, state['l_ema_60'], 60)

        # 需要足够数据
        if state['count'] < 60:
            return None

        # 3. 计算短期组和长期组的顶部和底部
        s_values = [
            state['s_ema_3'], state['s_ema_5'], state['s_ema_8'],
            state['s_ema_10'], state['s_ema_12'], state['s_ema_15']
        ]
        l_values = [
            state['l_ema_30'], state['l_ema_35'], state['l_ema_40'],
            state['l_ema_45'], state['l_ema_50'], state['l_ema_60']
        ]

        s_top = max(s_values)
        s_bot = min(s_values)
        l_top = max(l_values)
        l_bot = min(l_values)

        # 4. 检测金叉和死叉
        golden_cross = False
        death_cross = False

        if state['prev_s_bot'] is not None and state['prev_l_top'] is not None:
            # 金叉: 短期组底部突破长期组顶部向上
            if s_bot > l_top and state['prev_s_bot'] <= state['prev_l_top']:
                golden_cross = True
            # 死叉: 短期组顶部跌破长期组底部向下
            if s_top < l_bot and state['prev_s_top'] >= state['prev_l_bot']:
                death_cross = True

        # 保存当前值供下次使用
        state['prev_s_top'] = s_top
        state['prev_s_bot'] = s_bot
        state['prev_l_top'] = l_top
        state['prev_l_bot'] = l_bot

        # 5. 判断通道方向
        # 短期通道方向
        short_direction = 0.0
        if (state['s_ema_3'] > state['s_ema_8'] and
            state['s_ema_8'] > state['s_ema_15'] and
            current_close > state['s_ema_15']):
            short_direction = 1.0  # 多头
        elif (state['s_ema_3'] < state['s_ema_8'] and
              state['s_ema_8'] < state['s_ema_15'] and
              current_close < state['s_ema_15']):
            short_direction = -1.0  # 空头

        # 长期通道方向
        long_direction = 0.0
        if (state['l_ema_30'] > state['l_ema_40'] and
            state['l_ema_40'] > state['l_ema_60'] and
            current_close > state['l_ema_60']):
            long_direction = 1.0  # 多头
        elif (state['l_ema_30'] < state['l_ema_40'] and
              state['l_ema_40'] < state['l_ema_60'] and
              current_close < state['l_ema_60']):
            long_direction = -1.0  # 空头

        # 6. 计算两组EMA的相对位置
        # 短期组相对于长期组的位置
        if abs(l_top - l_bot) > 1e-10:
            # 短期组底部相对于长期组的位置
            relative_position = (s_bot - l_bot) / (l_top - l_bot) * 2 - 1
        else:
            relative_position = 0.0

        # 7. 综合信号
        signal = (
            relative_position * 0.4 +  # 相对位置权重最高
            short_direction * 0.3 +     # 短期方向
            long_direction * 0.3        # 长期方向
        )

        # 金叉和死叉信号增强
        if golden_cross:
            signal = min(signal + 0.3, 1.0)
        elif death_cross:
            signal = max(signal - 0.3, -1.0)

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"强多头(短期组在长期组上方): {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.5:
            return f"强空头(短期组在长期组下方): {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"GuppyMMAFactor(Guppy_MMA)"

#!/usr/bin/env python3
"""
混合均线 - 多条EMA均线排列

基于Pine Script指标转换
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class MultiEMAFactor(BaseFactor):
    """
    混合均线 - 多条EMA均线排列

    原理：
    计算5条不同周期的EMA均线，根据均线排列判断趋势强度：
    - 多头排列（正排列）：EMA1 > EMA2 > EMA3 > EMA4 > EMA5，价格在所有均线之上
    - 空头排列（倒排列）：EMA1 < EMA2 < EMA3 < EMA4 < EMA5，价格在所有均线之下
    - 混乱排列：均线相互交错，无明显趋势

    因子特征：
    - 返回值范围: -1到+1
    - +1: 完美多头排列（所有均线正序排列且价格在最上方）
    - -1: 完美空头排列（所有均线倒序排列且价格在最下方）
    - 0: 均线混乱，无明显趋势
    - 中间值：根据均线排列程度打分

    参数：
    - EMA 1: 30 (短期)
    - EMA 2: 60 (中短期)
    - EMA 3: 90 (中期)
    - EMA 4: 120 (中长期)
    - EMA 5: 200 (长期)
    """

    def __init__(self,
                 name: str,
                 ema_1: int = 30,
                 ema_2: int = 60,
                 ema_3: int = 90,
                 ema_4: int = 120,
                 ema_5: int = 200,
                 **params):
        super().__init__(name, **params)
        self.ema_1 = ema_1
        self.ema_2 = ema_2
        self.ema_3 = ema_3
        self.ema_4 = ema_4
        self.ema_5 = ema_5

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1

    def _calculate_ema(self, values: List[float], period: int) -> float:
        """计算EMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0

        alpha = 2.0 / (period + 1.0)
        ema = sum(values[:period]) / period

        for i in range(period, len(values)):
            ema = alpha * values[i] + (1 - alpha) * ema

        return ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        因子增量计算

        算法步骤：
        1. 维护价格历史
        2. 计算技术指标
        3. 生成交易信号
        4. 返回标准化因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._factor_states:
            max_period = max([self.ema_1, self.ema_2, self.ema_3, self.ema_4, self.ema_5]) if len([self.ema_1, self.ema_2, self.ema_3, self.ema_4, self.ema_5]) > 0 else 200
            self._factor_states[symbol] = {
                'price_history': [],
                'max_price_history': max(max_period + 10, 250),
                'high_history': [],
                'low_history': []
            }

        state = self._factor_states[symbol]

        # 更新历史数据
        state['price_history'].append(current_close)
        if 'max_price_history' in state and len(state['price_history']) > state['max_price_history']:
            state['price_history'] = state['price_history'][-state['max_price_history']:]
        state['high_history'].append(current_high)
        if 'max_high_history' in state and len(state['high_history']) > state['max_high_history']:
            state['high_history'] = state['high_history'][-state['max_high_history']:]
        state['low_history'].append(current_low)
        if 'max_low_history' in state and len(state['low_history']) > state['max_low_history']:
            state['low_history'] = state['low_history'][-state['max_low_history']:]

        # 需要足够的数据
        min_required = max([self.ema_1, self.ema_2, self.ema_3, self.ema_4, self.ema_5]) if len([self.ema_1, self.ema_2, self.ema_3, self.ema_4, self.ema_5]) > 0 else 50
        if len(state['price_history']) < min_required:
            return None

        # 计算5条EMA均线
        price_list = list(state['price_history'])
        ema1 = self._calculate_ema(price_list, self.ema_1)
        ema2 = self._calculate_ema(price_list, self.ema_2)
        ema3 = self._calculate_ema(price_list, self.ema_3)
        ema4 = self._calculate_ema(price_list, self.ema_4)
        ema5 = self._calculate_ema(price_list, self.ema_5)

        # 计算均线排列得分
        # 多头排列检查：price > ema1 > ema2 > ema3 > ema4 > ema5
        bullish_score = 0
        if current_close > ema1:
            bullish_score += 1
        if ema1 > ema2:
            bullish_score += 1
        if ema2 > ema3:
            bullish_score += 1
        if ema3 > ema4:
            bullish_score += 1
        if ema4 > ema5:
            bullish_score += 1

        # 空头排列检查：price < ema1 < ema2 < ema3 < ema4 < ema5
        bearish_score = 0
        if current_close < ema1:
            bearish_score += 1
        if ema1 < ema2:
            bearish_score += 1
        if ema2 < ema3:
            bearish_score += 1
        if ema3 < ema4:
            bearish_score += 1
        if ema4 < ema5:
            bearish_score += 1

        # 计算最终因子值
        # bullish_score和bearish_score范围都是0-5
        # 如果bullish_score高，返回正值；bearish_score高，返回负值
        if bullish_score > bearish_score:
            # 多头排列，标准化到[0, 1]
            return bullish_score / 5.0
        elif bearish_score > bullish_score:
            # 空头排列，标准化到[-1, 0]
            return -bearish_score / 5.0
        else:
            # 得分相等，说明均线混乱
            return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 1.0:
            return f"完美多头排列 ({value:.2f})"
        elif value >= 0.6:
            return f"强势多头排列 ({value:.2f})"
        elif value > 0:
            return f"偏多排列 ({value:.2f})"
        elif value <= -1.0:
            return f"完美空头排列 ({value:.2f})"
        elif value <= -0.6:
            return f"强势空头排列 ({value:.2f})"
        elif value < 0:
            return f"偏空排列 ({value:.2f})"
        else:
            return f"均线混乱 ({value:.2f})"

    def __str__(self) -> str:
        return f"MultiEMAFactor({self.ema_1},{self.ema_2},{self.ema_3},{self.ema_4},{self.ema_5})"


"""
=============================================================================
原始Pine Script代码（供参考）
=============================================================================

//Multi EMA
study(title="001.混合均线", shorttitle="Multi EMA", overlay=true)
src = close, 
len1 = input(30, minval=1, title="EMA 1")
len2 = input(60, minval=1, title="EMA 2")
len3 = input(90, minval=1, title="EMA 3")
len4 = input(120, minval=1, title="EMA 4")
len5 = input(200, minval=1, title="EMA 5")

ema1 = ema(src, len1)
ema2 = ema(src, len2)
ema3 = ema(src, len3)
ema4 = ema(src, len4)
ema5 = ema(src, len5)

//EMA Color
col1 = gray
col2 = yellow
col3 = red
col4 = white
col5 = gray

//EMA Plots
plot(ema1, title="EMA 1", style=line, linewidth=2, color=col1)
plot(ema2, title="EMA 2", style=line, linewidth=2, color=col2)
plot(ema3, title="EMA 3", style=line, linewidth=2, color=col3)
plot(ema4, title="EMA 4", style=line, linewidth=2, color=col4)
plot(ema5, title="EMA 5", style=line, linewidth=2, color=col5)


=============================================================================
实现说明：
=============================================================================

此因子代码由pine_to_python_converter.py自动生成
包含基础框架和辅助函数，但核心计算逻辑需要手动实现

建议实现步骤：
1. 理解Pine Script的指标逻辑
2. 在_calculate方法中实现对应的Python计算
3. 设计合理的因子值返回规则（-1到+1）
4. 测试因子的IC值和稳定性

"""

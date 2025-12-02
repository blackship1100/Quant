#!/usr/bin/env python3
"""
MACD金死叉因子

基于经典MACD指标,检测金叉(买入信号)和死叉(卖出信号)
同时计算MACD柱状图的背离信号
"""

import numpy as np
from typing import Optional, Dict, Any, List
from market.factors.base import BaseFactor
from events import KlineEvent


class MACDCrossFactor(BaseFactor):
    """
    MACD金死叉因子

    原理：
    - MACD = 快线EMA(12) - 慢线EMA(26)
    - Signal = MACD的EMA(9)
    - Histogram = MACD - Signal
    - 金叉：MACD上穿Signal线（买入信号）
    - 死叉：MACD下穿Signal线（卖出信号）
    - 背离：价格与MACD柱状图走势相反（反转信号）

    因子特征：
    - 范围：-1到+1
    - +1：金叉或看涨背离（强烈买入）
    - -1：死叉或看跌背离（强烈卖出）
    - 0：无明显信号
    - 中间值：MACD柱状图标准化值

    参数：
    - fast_length: 快线周期（默认12）
    - slow_length: 慢线周期（默认26）
    - signal_length: 信号线周期（默认9）
    - use_sma_source: 是否使用SMA计算MACD（默认False，使用EMA）
    - use_sma_signal: 是否使用SMA计算信号线（默认False，使用EMA）
    - detect_divergence: 是否检测背离信号（默认True）
    """

    def __init__(self,
                 name: str,
                 fast_length: int = 12,
                 slow_length: int = 26,
                 signal_length: int = 9,
                 use_sma_source: bool = False,
                 use_sma_signal: bool = False,
                 detect_divergence: bool = True,
                 **params):
        super().__init__(name, **params)
        self.fast_length = fast_length
        self.slow_length = slow_length
        self.signal_length = signal_length
        self.use_sma_source = use_sma_source
        self.use_sma_signal = use_sma_signal
        self.detect_divergence = detect_divergence

        # 因子状态管理
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        """获取所需历史数据长度"""
        return 1  # 在_calculate内部管理数据累积

    def _calculate_ema(self, values: List[float], period: int) -> float:
        """计算EMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0

        # EMA的alpha权重
        alpha = 2.0 / (period + 1.0)

        # 初始EMA为前period个值的简单平均
        ema = sum(values[:period]) / period

        # 从period位置开始计算EMA
        for i in range(period, len(values)):
            ema = alpha * values[i] + (1 - alpha) * ema

        return ema

    def _calculate_sma(self, values: List[float], period: int) -> float:
        """计算SMA"""
        if len(values) < period:
            return sum(values) / len(values) if values else 0.0
        return sum(values[-period:]) / period

    def _detect_fractal_top(self, hist_list: List[float]) -> bool:
        """检测顶部分形（用于背离检测）"""
        if len(hist_list) < 5:
            return False

        # 使用列表
        hist = hist_list

        # f_top_fractal: hist[4] < hist[2] and hist[3] < hist[2] and hist[2] > hist[1] and hist[2] > hist[0]
        return (hist[-5] < hist[-3] and
                hist[-4] < hist[-3] and
                hist[-3] > hist[-2] and
                hist[-3] > hist[-1])

    def _detect_fractal_bottom(self, hist_list: List[float]) -> bool:
        """检测底部分形（用于背离检测）"""
        if len(hist_list) < 5:
            return False

        hist = hist_list

        # f_bot_fractal: hist[4] > hist[2] and hist[3] > hist[2] and hist[2] < hist[1] and hist[2] < hist[0]
        return (hist[-5] > hist[-3] and
                hist[-4] > hist[-3] and
                hist[-3] < hist[-2] and
                hist[-3] < hist[-1])

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        MACD因子增量计算

        算法步骤：
        1. 计算快线EMA和慢线EMA
        2. 计算MACD = 快线 - 慢线
        3. 计算Signal = MACD的EMA/SMA
        4. 计算Histogram = MACD - Signal
        5. 检测金叉/死叉
        6. (可选) 检测背离信号
        7. 返回综合因子值
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'price_history': [],
                'max_price_history': max(self.slow_length, 50),
                'high_history': [],
                'low_history': [],
                'macd_history': [],
                'max_macd_history': max(self.signal_length, 20),
                'hist_history': [],  # 用于背离检测
                'prev_macd': None,
                'prev_signal': None,
                'last_fractal_top_hist': None,
                'last_fractal_top_price': None,
                'last_fractal_bottom_hist': None,
                'last_fractal_bottom_price': None,
                'max_high_history': 200,
                'max_low_history': 200,
                'max_hist_history': 200
            }

        state = self._factor_states[symbol]

        # 更新价格历史
        state['price_history'].append(current_close)
        if 'max_price_history' in state and len(state['price_history']) > state['max_price_history']:
            state['price_history'] = state['price_history'][-state['max_price_history']:]
        state['high_history'].append(current_high)
        if 'max_high_history' in state and len(state['high_history']) > state['max_high_history']:
            state['high_history'] = state['high_history'][-state['max_high_history']:]
        state['low_history'].append(current_low)
        if 'max_low_history' in state and len(state['low_history']) > state['max_low_history']:
            state['low_history'] = state['low_history'][-state['max_low_history']:]

        # 需要足够的数据才能计算
        if len(state['price_history']) < self.slow_length:
            return None

        # 1. 计算快线和慢线
        price_list = list(state['price_history'])

        if self.use_sma_source:
            fast_ma = self._calculate_sma(price_list, self.fast_length)
            slow_ma = self._calculate_sma(price_list, self.slow_length)
        else:
            fast_ma = self._calculate_ema(price_list, self.fast_length)
            slow_ma = self._calculate_ema(price_list, self.slow_length)

        # 2. 计算MACD
        macd = fast_ma - slow_ma
        state['macd_history'].append(macd)
        if 'max_macd_history' in state and len(state['macd_history']) > state['max_macd_history']:
            state['macd_history'] = state['macd_history'][-state['max_macd_history']:]

        # 需要足够的MACD历史才能计算信号线
        if len(state['macd_history']) < self.signal_length:
            return None

        # 3. 计算信号线
        macd_list = list(state['macd_history'])

        if self.use_sma_signal:
            signal = self._calculate_sma(macd_list, self.signal_length)
        else:
            signal = self._calculate_ema(macd_list, self.signal_length)

        # 4. 计算柱状图
        hist = macd - signal
        state['hist_history'].append(hist)
        if 'max_hist_history' in state and len(state['hist_history']) > state['max_hist_history']:
            state['hist_history'] = state['hist_history'][-state['max_hist_history']:]

        # 5. 检测金叉和死叉
        golden_cross = False  # 金叉（买入信号）
        death_cross = False   # 死叉（卖出信号）

        if state['prev_macd'] is not None and state['prev_signal'] is not None:
            # 金叉：MACD从下方穿越Signal
            if state['prev_macd'] <= state['prev_signal'] and macd > signal:
                golden_cross = True

            # 死叉：MACD从上方穿越Signal
            if state['prev_macd'] >= state['prev_signal'] and macd < signal:
                death_cross = True

        # 更新前一个值
        state['prev_macd'] = macd
        state['prev_signal'] = signal

        # 6. 检测背离信号（可选）
        bullish_divergence = False  # 看涨背离
        bearish_divergence = False  # 看跌背离

        if self.detect_divergence and len(state['hist_history']) >= 5:
            # 检测顶部分形
            if self._detect_fractal_top(state['hist_history']):
                hist_at_fractal = list(state['hist_history'])[-3]  # hist[2]
                price_at_fractal = list(state['high_history'])[-3] if len(state['high_history']) >= 3 else current_high

                # 看跌背离：价格创新高，但MACD柱状图未创新高
                if (state['last_fractal_top_hist'] is not None and
                    state['last_fractal_top_price'] is not None):
                    if (price_at_fractal > state['last_fractal_top_price'] and
                        hist_at_fractal < state['last_fractal_top_hist']):
                        bearish_divergence = True

                state['last_fractal_top_hist'] = hist_at_fractal
                state['last_fractal_top_price'] = price_at_fractal

            # 检测底部分形
            if self._detect_fractal_bottom(state['hist_history']):
                hist_at_fractal = list(state['hist_history'])[-3]  # hist[2]
                price_at_fractal = list(state['low_history'])[-3] if len(state['low_history']) >= 3 else current_low

                # 看涨背离：价格创新低，但MACD柱状图未创新低
                if (state['last_fractal_bottom_hist'] is not None and
                    state['last_fractal_bottom_price'] is not None):
                    if (price_at_fractal < state['last_fractal_bottom_price'] and
                        hist_at_fractal > state['last_fractal_bottom_hist']):
                        bullish_divergence = True

                state['last_fractal_bottom_hist'] = hist_at_fractal
                state['last_fractal_bottom_price'] = price_at_fractal

        # 7. 计算最终因子值
        # 优先级：背离 > 金叉死叉 > 柱状图方向

        if bearish_divergence:
            return -1.0  # 强烈卖出信号
        elif bullish_divergence:
            return 1.0   # 强烈买入信号
        elif death_cross:
            return -0.8  # 死叉卖出
        elif golden_cross:
            return 0.8   # 金叉买入
        else:
            # 使用MACD柱状图的标准化值作为基础信号
            # 标准化到[-0.5, 0.5]范围
            if len(state['hist_history']) >= 20:
                hist_list = list(state['hist_history'])[-20:]
                hist_std = np.std(hist_list) if len(hist_list) > 1 else 1.0
                hist_mean = np.mean(hist_list)

                if hist_std > 0:
                    normalized_hist = (hist - hist_mean) / (hist_std * 2)  # 除以2倍标准差
                    normalized_hist = max(-0.5, min(0.5, normalized_hist))  # 截断到[-0.5, 0.5]
                    return float(normalized_hist)

            # 如果历史数据不足，使用简单的正负判断
            if hist > 0:
                return 0.2
            elif hist < 0:
                return -0.2
            else:
                return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        """解释因子值含义"""
        if value >= 0.8:
            return f"金叉买入信号 ({value:.2f})"
        elif value >= 0.5:
            return f"强势看涨 ({value:.2f})"
        elif value > 0:
            return f"偏多 ({value:.2f})"
        elif value <= -0.8:
            return f"死叉卖出信号 ({value:.2f})"
        elif value <= -0.5:
            return f"强势看跌 ({value:.2f})"
        elif value < 0:
            return f"偏空 ({value:.2f})"
        else:
            return f"中性 ({value:.2f})"

    def __str__(self) -> str:
        return f"MACDCrossFactor({self.fast_length},{self.slow_length},{self.signal_length})"

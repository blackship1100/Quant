# ================= 文件: ichimoku_combined_signal_factor.py =================
#!/usr/bin/env python3
"""
一目均衡表综合信号因子 - Ichimoku Combined Signal
整合所有一目均衡表组件的综合交易信号
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any, List
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class IchimokuCombinedSignalFactor(BaseFactor):
    """
    一目均衡表综合信号因子 - 策略核心信号生成器
    
    原理：
    - 整合转换线、基准线、云图、EMA、突破确认等多个因子
    - 实现原策略的完整交易逻辑
    - 提供多层次信号过滤和确认机制
    
    策略逻辑（增强版一目均衡表）：
    买入条件：
    1. 云图方向：SpanA > SpanB（绿云）
    2. 突破确认：价格 > 25周期最高价
    3. 线位关系：转换线 > 基准线
    4. 趋势过滤：价格 > 171周期EMA
    
    卖出条件：
    1. 转换线 < 基准线
    
    因子特征：
    - 多因子融合信号
    - 分层过滤机制
    - 策略状态管理
    - 风险控制集成
    """
    
    def __init__(self, name: str, 
                 tenkan_period: int = 7,
                 kijun_period: int = 211, 
                 span_b_period: int = 120,
                 displacement: int = 41,
                 ema_period: int = 171,
                 breakout_period: int = 25,
                 **params):
        
        super().__init__(name, period=max(kijun_period, ema_period), **params)
        
        # 策略参数
        self.tenkan_period = tenkan_period
        self.kijun_period = kijun_period
        self.span_b_period = span_b_period
        self.displacement = displacement
        self.ema_period = ema_period
        self.breakout_period = breakout_period
        
        # EMA平滑因子
        self.ema_alpha = 2.0 / (ema_period + 1)
        
        # 综合信号状态管理
        self._signal_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        综合信号计算 - 实现完整策略逻辑
        
        返回值：
        > 50: 强买入信号
        10-50: 买入信号
        -10-10: 中性/观望
        -50--10: 卖出信号
        < -50: 强卖出信号
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close
        
        # 初始化状态
        if symbol not in self._signal_states:
            self._signal_states[symbol] = {
                # 价格历史
                'high_buffer': deque(maxlen=self.kijun_period),
                'low_buffer': deque(maxlen=self.kijun_period),
                'close_buffer': deque(maxlen=self.breakout_period),
                
                # EMA状态
                'ema_value': None,
                'ema_initialized': False,
                'close_history_ema': [],
                
                # 云图历史（用于前移）
                'span_a_history': deque(maxlen=self.displacement + 10),
                'span_b_history': deque(maxlen=self.displacement + 10),
                
                # 策略状态记忆
                'buy_memory': False,
                'sell_memory': False,
                'last_signal': 0,
                
                # 信号统计
                'signal_count': 0,
                'buy_signals': 0,
                'sell_signals': 0,
                
                'count': 0
            }
        
        state = self._signal_states[symbol]
        
        # 更新数据缓冲区
        state['high_buffer'].append(current_high)
        state['low_buffer'].append(current_low)
        state['close_buffer'].append(current_close)
        state['count'] += 1
        
        # 数据量检查
        if len(state['high_buffer']) < max(self.kijun_period, self.ema_period):
            return None
        
        # 1. 计算各个组件
        components = self._calculate_all_components(state, current_close)
        if not all(v is not None for v in components.values()):
            return None
        
        # 2. 实现策略逻辑
        signal_score = self._generate_strategy_signal(components, state)
        
        # 3. 更新状态记忆
        self._update_strategy_memory(signal_score, state)
        
        return signal_score
    
    def _calculate_all_components(self, state: dict, current_close: float) -> dict:
        """计算所有一目均衡表组件"""
        components = {}
        
        # 转换线 (Tenkan-sen)
        if len(state['high_buffer']) >= self.tenkan_period:
            tenkan_high = max(list(state['high_buffer'])[-self.tenkan_period:])
            tenkan_low = min(list(state['low_buffer'])[-self.tenkan_period:])
            components['tenkan'] = (tenkan_high + tenkan_low) / 2.0
        else:
            components['tenkan'] = None
        
        # 基准线 (Kijun-sen)
        if len(state['high_buffer']) >= self.kijun_period:
            kijun_high = max(state['high_buffer'])
            kijun_low = min(state['low_buffer'])
            components['kijun'] = (kijun_high + kijun_low) / 2.0
        else:
            components['kijun'] = None
        
        # 先行带A
        if components['tenkan'] is not None and components['kijun'] is not None:
            span_a = (components['tenkan'] + components['kijun']) / 2.0
            components['span_a'] = span_a
            state['span_a_history'].append(span_a)
        else:
            components['span_a'] = None
        
        # 先行带B
        if len(state['high_buffer']) >= self.span_b_period:
            span_b_high = max(list(state['high_buffer'])[-self.span_b_period:])
            span_b_low = min(list(state['low_buffer'])[-self.span_b_period:])
            span_b = (span_b_high + span_b_low) / 2.0
            components['span_b'] = span_b
            state['span_b_history'].append(span_b)
        else:
            components['span_b'] = None
        
        # 历史Span值（前移后的）
        if len(state['span_a_history']) > self.displacement:
            components['span_a_displaced'] = state['span_a_history'][-self.displacement-1]
            components['span_b_displaced'] = state['span_b_history'][-self.displacement-1]
        else:
            components['span_a_displaced'] = None
            components['span_b_displaced'] = None
        
        # EMA171
        components['ema'] = self._calculate_ema(current_close, state)
        
        # 25周期突破确认
        if len(state['close_buffer']) >= self.breakout_period:
            period_high = max(list(state['close_buffer'])[:-1])  # 排除当前K线
            components['breakout_confirmed'] = current_close > period_high
        else:
            components['breakout_confirmed'] = False
        
        components['current_close'] = current_close
        
        return components
    
    def _calculate_ema(self, current_close: float, state: dict) -> Optional[float]:
        """计算EMA171"""
        if not state['ema_initialized']:
            # 收集数据进行初始化
            state['close_history_ema'].append(current_close)
            
            if len(state['close_history_ema']) < self.ema_period:
                return None
            
            # 用SMA初始化EMA
            state['ema_value'] = sum(state['close_history_ema']) / self.ema_period
            state['ema_initialized'] = True
            state['close_history_ema'] = []  # 清理历史数据
            
            return state['ema_value']
        else:
            # EMA递推公式
            state['ema_value'] = (self.ema_alpha * current_close + 
                                 (1 - self.ema_alpha) * state['ema_value'])
            return state['ema_value']
    
    def _generate_strategy_signal(self, components: dict, state: dict) -> float:
        """
        生成策略信号 - 实现原策略逻辑
        
        原策略买入条件（idealbuy）：
        1. spanA[displacement-1] > spanB[displacement-1] (云图为绿色)
        2. close > high[25] (25周期突破)
        3. tenkan > kijun (转换线>基准线)
        4. close > ema171 (EMA过滤)
        
        原策略卖出条件（idealsell）：
        1. tenkan < kijun (转换线<基准线)
        """
        
        signal_score = 0.0
        
        # 检查买入条件
        buy_conditions = []
        
        # 条件1：云图方向 (40分)
        if (components['span_a_displaced'] is not None and 
            components['span_b_displaced'] is not None):
            if components['span_a_displaced'] > components['span_b_displaced']:
                buy_conditions.append('green_cloud')
                signal_score += 40
        
        # 条件2：突破确认 (30分)
        if components['breakout_confirmed']:
            buy_conditions.append('breakout')
            signal_score += 30
        
        # 条件3：线位关系 (20分)
        if (components['tenkan'] is not None and components['kijun'] is not None):
            if components['tenkan'] > components['kijun']:
                buy_conditions.append('tk_bullish')
                signal_score += 20
        
        # 条件4：EMA过滤 (30分)
        if components['ema'] is not None:
            if components['current_close'] > components['ema']:
                buy_conditions.append('ema_filter')
                signal_score += 30
        
        # 完整买入信号：所有条件都满足
        if len(buy_conditions) == 4:
            signal_score = 80  # 强买入信号
            
        # 检查卖出条件
        if (components['tenkan'] is not None and components['kijun'] is not None):
            if components['tenkan'] < components['kijun']:
                signal_score = -60  # 卖出信号
        
        # 限制信号范围
        signal_score = max(-100, min(100, signal_score))
        
        return signal_score
    
    def _update_strategy_memory(self, signal_score: float, state: dict):
        """
        更新策略状态记忆 - 实现原策略的buymem/sellmem逻辑
        """
        # 理想买入/卖出信号
        ideal_buy = signal_score >= 60   # 强买入信号
        ideal_sell = signal_score <= -40  # 强卖出信号
        
        # 更新记忆状态
        if ideal_buy:
            state['buy_memory'] = True
        elif ideal_sell:
            state['buy_memory'] = False
        
        if ideal_sell:
            state['sell_memory'] = True
        elif ideal_buy:
            state['sell_memory'] = False
    
    def interpret_value(self, value: float, symbol: str = None) -> str:
        """解释因子值含义"""
        if value >= 60:
            return f"强买入信号({value:.1f})"
        elif value >= 30:
            return f"买入信号({value:.1f})"
        elif value >= 10:
            return f"弱买入信号({value:.1f})"
        elif value <= -60:
            return f"强卖出信号({value:.1f})"
        elif value <= -30:
            return f"卖出信号({value:.1f})"
        elif value <= -10:
            return f"弱卖出信号({value:.1f})"
        else:
            return f"中性信号({value:.1f})"
    
    def __str__(self) -> str:
        return f"IchimokuSignal(T{self.tenkan_period},K{self.kijun_period},B{self.span_b_period},E{self.ema_period})"

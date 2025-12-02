# ================= 文件: kijun_factor.py =================
#!/usr/bin/env python3
"""
基准线因子 - Kijun-sen (Base Line)
一目均衡表中期趋势指标
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class KijunFactor(BaseFactor):
    """
    基准线因子 - 趋势类因子
    
    原理：
    - Kijun-sen = (period_high + period_low) / 2
    - 中期趋势确认线，作为重要支撑阻力位
    - 价格与基准线关系反映市场力量平衡
    
    因子特征：
    - 中期趋势方向指标
    - 强力支撑阻力参考
    - 趋势转换确认信号
    - 策略参数：211周期（非标准，标准为26周期）
    - 211周期约10个月，形成超稳定趋势参考
    """
    
    def __init__(self, name: str, period: int = 211, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        
        # 基准线增量计算状态
        self._kijun_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        基准线增量计算 - 针对长周期优化
        
        算法：
        1. 维护period长度的高低价历史数据
        2. 使用循环缓冲区节省内存
        3. 优化大周期下的最值计算性能
        """
        current_high = market_data.high
        current_low = market_data.low
        
        # 初始化状态
        if symbol not in self._kijun_states:
            self._kijun_states[symbol] = {
                'high_buffer': deque(maxlen=self.period),
                'low_buffer': deque(maxlen=self.period),
                'count': 0
            }
        
        state = self._kijun_states[symbol]
        
        # 添加新数据
        state['high_buffer'].append(current_high)
        state['low_buffer'].append(current_low)
        state['count'] += 1
        
        # 如果数据不足，返回None
        if len(state['high_buffer']) < self.period:
            return None
        
        # 计算当前窗口的最大最小值
        # 对于长周期，直接使用max/min函数效率可接受
        window_high = max(state['high_buffer'])
        window_low = min(state['low_buffer'])
        
        # 计算基准线值
        kijun_value = (window_high + window_low) / 2.0
        
        return kijun_value
    
    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'strong_support': 'below_kijun',      # 基准线下方为强阻力
            'strong_resistance': 'above_kijun',   # 基准线上方为强支撑
            'trend_confirmation': 'slope_direction',  # 基准线斜率确认趋势
            'equilibrium': 'price_near_kijun'     # 价格接近基准线为均衡
        }
    
    def interpret_value(self, value: float, price: float = None, 
                       previous_value: float = None) -> str:
        """解释因子值含义"""
        base_info = f"基准线({value:.2f})"
        
        if price is not None:
            if price > value * 1.02:  # 2%以上
                strength = "强势突破基准线"
            elif price > value:
                strength = "位于基准线上方"
            elif price < value * 0.98:  # 2%以下
                strength = "弱势跌破基准线"
            else:
                strength = "接近基准线均衡"
            
            base_info += f" - {strength}"
        
        if previous_value is not None:
            if value > previous_value:
                trend = "上升趋势"
            elif value < previous_value:
                trend = "下降趋势"
            else:
                trend = "横盘整理"
            
            base_info += f" - {trend}"
        
        return base_info
    
    def get_support_resistance_level(self, value: float) -> dict:
        """获取支撑阻力位信息"""
        return {
            'level': value,
            'type': 'dynamic',  # 动态支撑阻力
            'strength': 'strong',  # 211周期形成强力位置
            'description': f"基准线支撑阻力位: {value:.2f}"
        }
    
    def is_trend_change_signal(self, current_value: float, 
                              previous_values: list) -> bool:
        """
        检测趋势转换信号
        基准线斜率变化表明中期趋势可能转换
        """
        if len(previous_values) < 3:
            return False
        
        # 计算最近3期的斜率变化
        slopes = []
        for i in range(len(previous_values) - 1):
            slope = previous_values[i+1] - previous_values[i]
            slopes.append(slope)
        
        current_slope = current_value - previous_values[-1]
        
        # 斜率符号变化表明趋势转换
        if len(slopes) >= 2:
            if (slopes[-1] > 0 and current_slope < 0) or \
               (slopes[-1] < 0 and current_slope > 0):
                return True
        
        return False
    
    def __str__(self) -> str:
        return f"Kijun({self.period})"
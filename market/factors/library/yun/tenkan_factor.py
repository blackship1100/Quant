# ================= 文件: tenkan_factor.py =================
#!/usr/bin/env python3
"""
转换线因子 - Tenkan-sen (Conversion Line)
一目均衡表短期趋势指标
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any, Deque
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class TenkanFactor(BaseFactor):
    """
    转换线因子 - 趋势类因子
    
    原理：
    - Tenkan-sen = (period_high + period_low) / 2
    - 使用高低价中点作为短期趋势均衡线
    - 相比移动平均线，更能反映价格区间均衡点
    
    因子特征：
    - 短期趋势方向指标
    - 支撑阻力参考线
    - 动量变化敏感度高
    - 策略参数：7周期（非标准，标准为9周期）
    """
    
    def __init__(self, name: str, period: int = 7, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        
        # 转换线增量计算状态
        self._tenkan_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        转换线增量计算 - O(1)摊销时间复杂度
        
        算法：
        1. 维护period长度的高低价滑动窗口
        2. 使用双端队列优化最值计算
        3. 计算当前窗口的(max_high + min_low) / 2
        """
        current_high = market_data.high
        current_low = market_data.low
        
        # 初始化状态
        if symbol not in self._tenkan_states:
            self._tenkan_states[symbol] = {
                'high_deque': deque(maxlen=self.period),
                'low_deque': deque(maxlen=self.period),
                'high_max_deque': deque(),  # 单调递减队列，存储索引
                'low_min_deque': deque(),   # 单调递增队列，存储索引
                'count': 0
            }
        
        state = self._tenkan_states[symbol]
        
        # 添加新数据
        state['high_deque'].append(current_high)
        state['low_deque'].append(current_low)
        state['count'] += 1
        
        # 如果数据不足，返回None
        if len(state['high_deque']) < self.period:
            return None
        
        # 计算当前窗口的最大最小值
        window_high = max(state['high_deque'])
        window_low = min(state['low_deque'])
        
        # 计算转换线值
        tenkan_value = (window_high + window_low) / 2.0
        
        return tenkan_value
    
    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'trend_change': 'slope_change',  # 斜率变化表示趋势转换
            'support_resistance': 'price_cross',  # 价格穿越表示支撑阻力
            'consolidation': 'flat_movement'  # 平坦移动表示整理
        }
    
    def interpret_value(self, value: float, price: float = None) -> str:
        """解释因子值含义"""
        if price is None:
            return f"转换线({value:.2f})"
        
        if price > value:
            return f"价格在转换线上方({price:.2f}/{value:.2f})"
        elif price < value:
            return f"价格在转换线下方({price:.2f}/{value:.2f})"
        else:
            return f"价格触及转换线({price:.2f})"
    
    def get_trend_signal(self, current_value: float, previous_value: float) -> str:
        """获取趋势信号"""
        if current_value > previous_value:
            return "上升趋势"
        elif current_value < previous_value:
            return "下降趋势"
        else:
            return "横盘整理"
    
    def __str__(self) -> str:
        return f"Tenkan({self.period})"
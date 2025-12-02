# ================= 文件: ema_factor.py =================
#!/usr/bin/env python3
"""
EMA因子 - 指数移动平均线
长期趋势过滤器
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any
from ...base import BaseFactor
from events import KlineEvent


class EMAFactor(BaseFactor):
    """
    EMA因子 - 趋势过滤类因子
    
    原理：
    - EMA = (Close × α) + (Previous_EMA × (1 - α))
    - α = 2 / (period + 1) 为平滑因子
    - 指数衰减权重，对新数据更敏感
    
    因子特征：
    - 长期趋势方向判断
    - 市场主要偏向过滤器
    - 支撑阻力参考线
    - 策略参数：171周期（约8.5个月日线数据）
    """
    
    def __init__(self, name: str, period: int = 171, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)  # 平滑因子
        
        # EMA增量计算状态
        self._ema_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        EMA增量计算 - O(1)时间复杂度
        
        算法：
        1. 首次计算使用简单移动平均初始化
        2. 后续使用指数递推公式更新
        3. 保持高精度的累积计算
        """
        current_close = market_data.close
        
        # 初始化状态
        if symbol not in self._ema_states:
            self._ema_states[symbol] = {
                'price_history': [],
                'ema_value': None,
                'is_initialized': False,
                'count': 0
            }
        
        state = self._ema_states[symbol]
        state['count'] += 1
        
        # 未初始化阶段：收集period个数据点计算初始SMA
        if not state['is_initialized']:
            state['price_history'].append(current_close)
            
            if len(state['price_history']) < self.period:
                return None  # 数据不足
            
            # 使用SMA初始化EMA
            initial_sma = sum(state['price_history']) / self.period
            state['ema_value'] = initial_sma
            state['is_initialized'] = True
            
            # 清理历史数据，节省内存
            state['price_history'] = []
            
            return state['ema_value']
        
        # 已初始化：使用EMA递推公式
        else:
            # EMA递推：EMA = α * Close + (1 - α) * Previous_EMA
            state['ema_value'] = (self.alpha * current_close + 
                                 (1 - self.alpha) * state['ema_value'])
            
            return state['ema_value']
    
    def get_trend_strength(self, current_value: float, price: float) -> dict:
        """
        评估趋势强度
        基于价格与EMA的相对位置和距离
        """
        if current_value is None:
            return {'strength': 'unknown'}
        
        # 计算价格与EMA的距离
        distance = price - current_value
        distance_pct = (distance / current_value) * 100
        
        # 趋势强度分类
        if distance_pct > 10:
            strength = "very_strong_bullish"
            description = f"极强上升趋势 (+{distance_pct:.1f}%)"
        elif distance_pct > 5:
            strength = "strong_bullish"
            description = f"强上升趋势 (+{distance_pct:.1f}%)"
        elif distance_pct > 2:
            strength = "moderate_bullish"
            description = f"中等上升趋势 (+{distance_pct:.1f}%)"
        elif distance_pct > 0:
            strength = "weak_bullish"
            description = f"弱上升趋势 (+{distance_pct:.1f}%)"
        elif distance_pct > -2:
            strength = "neutral"
            description = f"中性趋势 ({distance_pct:.1f}%)"
        elif distance_pct > -5:
            strength = "weak_bearish"
            description = f"弱下降趋势 ({distance_pct:.1f}%)"
        elif distance_pct > -10:
            strength = "moderate_bearish"
            description = f"中等下降趋势 ({distance_pct:.1f}%)"
        else:
            strength = "strong_bearish"
            description = f"强下降趋势 ({distance_pct:.1f}%)"
        
        return {
            'strength': strength,
            'distance': distance,
            'distance_pct': distance_pct,
            'description': description
        }
    
    def interpret_value(self, value: float, price: float = None, 
                       previous_value: float = None) -> str:
        """解释因子值含义"""
        base_info = f"EMA{self.period}({value:.2f})"
        
        # 价格相对位置
        if price is not None:
            trend_info = self.get_trend_strength(value, price)
            base_info += f" - {trend_info['description']}"
        
        # EMA趋势方向
        if previous_value is not None:
            if value > previous_value * 1.001:  # 0.1%阈值避免噪音
                base_info += " - EMA上升"
            elif value < previous_value * 0.999:
                base_info += " - EMA下降"
            else:
                base_info += " - EMA平稳"
        
        return base_info
    
    def __str__(self) -> str:
        return f"EMA({self.period})"
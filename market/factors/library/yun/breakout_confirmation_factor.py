# ================= 文件: breakout_confirmation_factor.py =================
#!/usr/bin/env python3
"""
突破确认因子 - Breakout Confirmation
动量突破验证指标
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from ...base import BaseFactor
from events import KlineEvent


class BreakoutConfirmationFactor(BaseFactor):
    """
    突破确认因子 - 动量验证类因子
    
    原理：
    - 检查当前价格是否突破period周期内的最高/最低价
    - 用于确认真实的动量突破，过滤横盘期间的虚假信号
    - 结合成交量可以进一步提高突破信号质量
    
    因子特征：
    - 动量突破确认
    - 假信号过滤器
    - 趋势启动验证
    - 策略参数：25周期（约1个月交易日）
    """
    
    def __init__(self, name: str, period: int = 25, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        
        # 突破确认状态管理
        self._breakout_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        突破确认计算
        
        算法：
        1. 维护period长度的高低价历史
        2. 计算当前价格相对于历史最值的突破程度
        3. 返回突破强度分数
        """
        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close
        
        # 初始化状态
        if symbol not in self._breakout_states:
            self._breakout_states[symbol] = {
                'high_buffer': deque(maxlen=self.period),
                'low_buffer': deque(maxlen=self.period),
                'close_buffer': deque(maxlen=self.period),
                'last_breakout_high': None,
                'last_breakout_low': None,
                'breakout_strength': 0.0,
                'count': 0
            }
        
        state = self._breakout_states[symbol]
        
        # 添加新数据
        state['high_buffer'].append(current_high)
        state['low_buffer'].append(current_low)
        state['close_buffer'].append(current_close)
        state['count'] += 1
        
        # 如果数据不足，返回None
        if len(state['high_buffer']) < self.period:
            return None
        
        # 计算历史最高最低价（不包括当前K线）
        historical_high = max(list(state['high_buffer'])[:-1])  # 排除当前K线
        historical_low = min(list(state['low_buffer'])[:-1])
        
        # 计算突破强度
        breakout_score = 0.0
        
        # 上涨突破检测
        if current_close > historical_high:
            # 突破幅度 = (当前价格 - 历史最高) / 历史最高
            upward_breakout = (current_close - historical_high) / historical_high * 100
            breakout_score = min(upward_breakout * 10, 100)  # 标准化到0-100
            state['last_breakout_high'] = current_close
            
        # 下跌突破检测  
        elif current_close < historical_low:
            # 突破幅度 = (历史最低 - 当前价格) / 历史最低  
            downward_breakout = (historical_low - current_close) / historical_low * 100
            breakout_score = -min(downward_breakout * 10, 100)  # 负值表示下跌突破
            state['last_breakout_low'] = current_close
            
        # 无突破
        else:
            # 计算相对位置 (-1到1之间)
            price_range = historical_high - historical_low
            if price_range > 0:
                relative_position = (current_close - historical_low) / price_range
                breakout_score = (relative_position - 0.5) * 20  # 转换到-10到10之间
        
        state['breakout_strength'] = breakout_score
        return breakout_score
    
    def interpret_value(self, value: float, symbol: str = None) -> str:
        """解释因子值含义"""
        if value > 20:
            return f"突破确认({value:.1f}) - 强劲上涨突破"
        elif value > 5:
            return f"突破确认({value:.1f}) - 上涨突破"
        elif value > -5:
            return f"突破确认({value:.1f}) - 横盘整理"
        elif value > -20:
            return f"突破确认({value:.1f}) - 下跌突破"
        else:
            return f"突破确认({value:.1f}) - 强劲下跌突破"
    
    def __str__(self) -> str:
        return f"Breakout({self.period})"

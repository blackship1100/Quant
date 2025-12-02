#!/usr/bin/env python3
"""
RSI因子 - 相对强弱指标
"""

import polars as pl
import numpy as np
from typing import Optional, Dict, Any
from ..base import BaseFactor
from events import KlineEvent


class RSIFactor(BaseFactor):
    """
    RSI因子 - 动量类因子
    
    原理：
    - 计算一段时间内价格上涨和下跌的相对强度
    - RSI = 100 - (100 / (1 + RS))
    - RS = 上涨平均值 / 下跌平均值
    
    因子特征：
    - 范围：0-100
    - 超买：> 70
    - 超卖：< 30
    - 均值回归特性
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        
        # RSI增量计算状态：直接在因子内管理
        self._rsi_states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        RSI实时计算 - 每分钟基于最近period个价格变化重新计算

        实时RSI算法：
        1. 收集前period个价格变化
        2. 每分钟重新计算平均涨跌幅（不使用平滑）
        3. 确保RSI值能够快速反映价格变化
        """
        current_price = market_data.close
        
        # Debug统计
        if not hasattr(self, '_debug_stats'):
            self._debug_stats = {'calls': 0, 'none_returns': 0, 'valid_returns': 0}
        self._debug_stats['calls'] += 1
        
        # 初始化状态
        if symbol not in self._rsi_states:
            self._rsi_states[symbol] = {
                'price_history': [current_price],
                'changes': [],
                'avg_gain': 0.0,
                'avg_loss': 0.0,
                'is_initialized': False
            }
            self._debug_stats['none_returns'] += 1
            print(f"[RSI初始化] {symbol}: 第1个价格={current_price:.2f}")
            return None
        
        state = self._rsi_states[symbol]
        
        # 计算价格变化
        last_price = state['price_history'][-1]
        change = current_price - last_price
        
        state['price_history'].append(current_price)
        state['changes'].append(change)
        
        # 检查是否有足够数据初始化
        if not state['is_initialized']:
            if len(state['changes']) < self.period:
                self._debug_stats['none_returns'] += 1
                return None  # 还需要更多数据
            
            # 初始化：使用前period个变化计算简单平均
            gains = [max(0, c) for c in state['changes'][:self.period]]
            losses = [-min(0, c) for c in state['changes'][:self.period]]
            
            state['avg_gain'] = sum(gains) / self.period
            state['avg_loss'] = sum(losses) / self.period
            state['is_initialized'] = True
            print(f"[RSI初始化完成] {symbol}: avg_gain={state['avg_gain']:.4f}, avg_loss={state['avg_loss']:.4f}, "
                  f"gains={gains[:3]}, losses={losses[:3]}")
            
            # 保留价格历史用于计算变化
            state['price_history'] = state['price_history'][-self.period:]
        else:
            # 已初始化，每分钟重新计算RSI（不使用平滑）
            # 获取最近period个价格变化
            recent_changes = state['changes'][-self.period:] if len(state['changes']) >= self.period else state['changes']
            if change != 0:  # 只在有变化时添加
                recent_changes.append(change)

            # 如果变化数超过period，只保留最近的
            if len(recent_changes) > self.period:
                recent_changes = recent_changes[-self.period:]
                state['changes'] = recent_changes  # 更新状态

            # 重新计算平均涨跌幅（每分钟实时计算）
            gains = [max(0, c) for c in recent_changes]
            losses = [-min(0, c) for c in recent_changes]

            state['avg_gain'] = sum(gains) / len(recent_changes) if recent_changes else 0
            state['avg_loss'] = sum(losses) / len(recent_changes) if recent_changes else 0
        
        # 计算RSI
        if state['avg_loss'] == 0:
            # 修复：当没有亏损时，根据是否有盈利决定
            if state['avg_gain'] == 0:
                result = 50.0  # 没有变化，返回中性值50
            else:
                result = 100.0  # 只有盈利，返回100
        else:
            rs = state['avg_gain'] / state['avg_loss']
            result = 100.0 - (100.0 / (1.0 + rs))
        
        self._debug_stats['valid_returns'] += 1
        
        # Debug: 输出前几个RSI值
        if not hasattr(self, '_debug_output_count'):
            self._debug_output_count = {}
        if symbol not in self._debug_output_count:
            self._debug_output_count[symbol] = 0
        
        if self._debug_output_count[symbol] < 5:
            self._debug_output_count[symbol] += 1
            print(f"[RSI因子] {symbol}: price={current_price:.2f}, RSI={result:.2f}, "
                  f"avg_gain={state['avg_gain']:.4f}, avg_loss={state['avg_loss']:.4f}")
        
        return result
    
    def get_signal_threshold(self) -> dict:
        """获取信号阈值"""
        return {
            'overbought': 70.0,  # 超买线
            'oversold': 30.0,    # 超卖线
            'neutral': 50.0      # 中性线
        }
    
    def interpret_value(self, value: float) -> str:
        """解释因子值含义"""
        thresholds = self.get_signal_threshold()
        
        if value > thresholds['overbought']:
            return f"超买({value:.1f})"
        elif value < thresholds['oversold']:
            return f"超卖({value:.1f})"
        elif value > thresholds['neutral']:
            return f"偏强({value:.1f})"
        else:
            return f"偏弱({value:.1f})"
    
    def __str__(self) -> str:
        return f"RSI({self.period})"
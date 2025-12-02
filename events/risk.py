#!/usr/bin/env python3
"""
风险事件 - 风险检查和订单决策相关
"""

from typing import Optional, Dict
from .base import RiskEvent
from .trading import OrderEvent


# L2层：功能分类
class RiskCheckEvent(RiskEvent):
    """风险检查事件"""
    
    def __init__(self, check_type: str, passed: bool, 
                 details: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.check_type = check_type
        self.passed = passed
        self.details = details or {}


class OrderDecisionEvent(RiskEvent):
    """订单决策事件"""
    
    def __init__(self, order: OrderEvent, 
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.order = order
        self.original_order = order  # 兼容旧代码


# L3层：具体实现
class PositionLimitCheckEvent(RiskCheckEvent):
    """仓位限制检查"""
    
    def __init__(self, passed: bool, current_position: int, max_position: int,
                 symbol: str, 
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        details = {
            'symbol': symbol,
            'current_position': current_position,
            'max_position': max_position
        }
        super().__init__('position_limit', passed, details, parent_id, timestamp)
        self.symbol = symbol
        self.current_position = current_position
        self.max_position = max_position


class DrawdownCheckEvent(RiskCheckEvent):
    """回撤检查"""
    
    def __init__(self, passed: bool, current_drawdown: float, max_drawdown: float,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        details = {
            'current_drawdown': current_drawdown,
            'max_drawdown': max_drawdown
        }
        super().__init__('drawdown', passed, details, parent_id, timestamp)
        self.current_drawdown = current_drawdown
        self.max_drawdown = max_drawdown


class LiquidityCheckEvent(RiskCheckEvent):
    """流动性检查"""
    
    def __init__(self, passed: bool, order_volume: int, market_volume: int,
                 symbol: str, 
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        details = {
            'symbol': symbol,
            'order_volume': order_volume,
            'market_volume': market_volume,
            'impact_ratio': order_volume / market_volume if market_volume > 0 else float('inf')
        }
        super().__init__('liquidity', passed, details, parent_id, timestamp)
        self.symbol = symbol
        self.order_volume = order_volume
        self.market_volume = market_volume


class OrderApprovedEvent(OrderDecisionEvent):
    """订单批准"""
    
    def __init__(self, order: OrderEvent, 
                 adjustments: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(order, parent_id, timestamp)
        self.adjustments = adjustments  # 风控调整（如减少数量）


class OrderRejectedEvent(OrderDecisionEvent):
    """订单拒绝"""
    
    def __init__(self, order: OrderEvent, reason: str, 
                 check_type: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(order, parent_id, timestamp)
        self.reason = reason
        self.check_type = check_type  # position, drawdown, liquidity等
#!/usr/bin/env python3
"""
交易事件 - 信号、订单、执行相关
"""

from typing import Optional, Dict
from .base import TradingEvent


# L2层：功能分类
class SignalEvent(TradingEvent):
    """信号事件基类 - 抽象的信号接口"""

    def __init__(self, symbol: str, strategy_id: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.symbol = symbol
        self.strategy_id = strategy_id


class DirectionalSignal(SignalEvent):
    """方向+强度信号（传统方式）"""

    # 定义合法的信号方向
    VALID_DIRECTIONS = {'long', 'short', 'close_long', 'close_short'}

    def __init__(self, symbol: str, direction: str, strength: float = 1.0,
                 strategy_id: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(symbol, strategy_id, parent_id, timestamp)

        # 验证信号方向
        if direction not in self.VALID_DIRECTIONS:
            raise ValueError(f"Invalid direction '{direction}'. Must be one of {self.VALID_DIRECTIONS}")

        self.direction = direction  # long, short, close_long, close_short
        self.strength = strength    # 0-1信号强度


class OrderEvent(TradingEvent):
    """订单事件"""
    
    def __init__(self, symbol: str, side: str, quantity: int,
                 order_type: str = 'market', price: Optional[float] = None,
                 strategy_id: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.symbol = symbol
        self.side = side           # buy, sell
        self.quantity = quantity
        self.order_type = order_type  # market, limit
        self.price = price         # 限价单价格
        self.strategy_id = strategy_id  # 策略ID
        self.order_id = self.id    # 使用事件ID作为订单ID


class ExecutionEvent(TradingEvent):
    """执行事件基类"""
    pass


# L3层：具体信号实现
class PositionTargetEvent(SignalEvent):
    """目标仓位信号（新方式）- 分别指定多空目标仓位，支持同时多空"""

    def __init__(self, symbol: str, target_long: int = 0, target_short: int = 0,
                 target_weight: Optional[float] = None,
                 strategy_id: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(symbol, strategy_id, parent_id, timestamp)

        self.target_long = target_long      # 目标多头仓位
        self.target_short = target_short    # 目标空头仓位
        self.target_weight = target_weight  # 可选：目标权重


class RebalanceEvent(SignalEvent):
    """组合再平衡信号"""

    def __init__(self, target_weights: Dict[str, float],
                 strategy_id: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        # 验证权重总和
        total_weight = sum(target_weights.values())
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError(f"Target weights must sum to 1.0, got {total_weight}")

        super().__init__('PORTFOLIO', strategy_id, parent_id, timestamp)
        self.target_weights = target_weights    # {'AAPL': 0.3, 'MSFT': 0.4, 'CASH': 0.3}


class FillEvent(ExecutionEvent):
    """成交事件"""
    
    def __init__(self, symbol: str, side: str, quantity: int,
                 fill_price: float, commission: float,
                 order_id: str, strategy_id: Optional[str] = None,
                 broker_order_id: Optional[str] = None,
                 fill_time: Optional[str] = None,
                 extra_data: Optional[dict] = None,
                 pos_side: Optional[str] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.symbol = symbol
        self.side = side
        self.quantity = quantity
        self.fill_price = fill_price
        self.commission = commission
        self.order_id = order_id
        self.strategy_id = strategy_id
        self.broker_order_id = broker_order_id
        self.fill_time = fill_time
        self.extra_data = extra_data or {}
        self.pos_side = pos_side  # 期货持仓方向: 'long', 'short', None(现货)
        self.fill_id = self.id


class PartialFillEvent(ExecutionEvent):
    """部分成交事件"""
    
    def __init__(self, symbol: str, side: str, 
                 filled_quantity: int, remaining_quantity: int,
                 fill_price: float, commission: float,
                 order_id: str, 
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.symbol = symbol
        self.side = side
        self.filled_quantity = filled_quantity
        self.remaining_quantity = remaining_quantity
        self.fill_price = fill_price
        self.commission = commission
        self.order_id = order_id


class OrderCancelledEvent(ExecutionEvent):
    """订单取消事件"""
    
    def __init__(self, order_id: str, reason: str,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.order_id = order_id
        self.reason = reason
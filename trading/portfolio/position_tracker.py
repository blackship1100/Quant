#!/usr/bin/env python3
"""
持仓跟踪器 - 使用Decimal提高精度
"""

from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass, field
from typing import Dict, Optional
from events import event_bus
from events import FillEvent
from events.base import EventHandler
from .interfaces import IPositionTracker


def d(value) -> Decimal:
    """便捷函数：转换为Decimal"""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


@dataclass
class Position:
    """持仓信息 - 使用Decimal"""
    symbol: str
    quantity: Decimal = field(default_factory=lambda: Decimal('0'))
    avg_price: Decimal = field(default_factory=lambda: Decimal('0'))
    total_cost: Decimal = field(default_factory=lambda: Decimal('0'))  # 包含手续费的总成本
    realized_pnl: Decimal = field(default_factory=lambda: Decimal('0'))
    
    def to_dict(self) -> Dict:
        """转换为字典（保持兼容性）"""
        return {
            'symbol': self.symbol,
            'quantity': float(self.quantity),
            'avg_price': float(self.avg_price),
            'total_cost': float(self.total_cost),
            'realized_pnl': float(self.realized_pnl)
        }


class PositionTracker(IPositionTracker):
    """
    持仓跟踪器 - Decimal版本
    
    使用Decimal类型进行精确计算，避免浮点数误差
    """
    
    def __init__(self):
        """初始化持仓跟踪器"""
        self.positions: Dict[str, Position] = {}
        
        # 订阅成交事件
        event_bus.subscribe(FillEvent, self)
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, FillEvent)
    
    async def handle(self, event):
        """处理成交事件"""
        if isinstance(event, FillEvent):
            self.update_position(event)
    
    def update_position(self, fill: FillEvent) -> None:
        """根据成交更新持仓"""
        symbol = fill.symbol
        side = fill.side
        quantity = d(fill.quantity)
        fill_price = d(fill.fill_price)
        commission = d(fill.commission)
        
        # 初始化持仓
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        
        position = self.positions[symbol]
        
        if side == 'buy':
            self._handle_buy(position, quantity, fill_price, commission)
        else:
            self._handle_sell(position, quantity, fill_price, commission)
    
    def _handle_buy(self, position: Position, quantity: Decimal, 
                   price: Decimal, commission: Decimal) -> None:
        """处理买入交易"""
        if position.quantity >= 0:
            # 增加多头持仓
            # 新的总数量
            new_quantity = position.quantity + quantity
            
            # 新的总成本（包含手续费）
            new_cost = position.total_cost + (quantity * price) + commission
            
            # 更新平均价格（总成本/总数量）
            if new_quantity > 0:
                position.avg_price = new_cost / new_quantity
            else:
                position.avg_price = Decimal('0')
            
            position.quantity = new_quantity
            position.total_cost = new_cost
            
        else:
            # 平空头持仓（这里简化处理，实际中需要更复杂的逻辑）
            if quantity <= abs(position.quantity):
                # 部分或全部平仓
                cost_per_share = position.avg_price
                realized_pnl = (cost_per_share - price) * quantity - commission
                position.realized_pnl += realized_pnl
                position.quantity += quantity
                
                # 减少总成本
                if position.quantity == 0:
                    position.total_cost = Decimal('0')
                    position.avg_price = Decimal('0')
                else:
                    position.total_cost = abs(position.quantity) * position.avg_price
            else:
                # 先平空仓再开多仓
                short_quantity = abs(position.quantity)
                # 平空仓部分
                realized_pnl = (position.avg_price - price) * short_quantity
                # 分摊手续费
                close_commission = commission * short_quantity / quantity
                realized_pnl -= close_commission
                position.realized_pnl += realized_pnl
                
                # 开多仓部分
                long_quantity = quantity - short_quantity
                open_commission = commission - close_commission
                position.quantity = long_quantity
                position.total_cost = long_quantity * price + open_commission
                position.avg_price = position.total_cost / long_quantity if long_quantity > 0 else Decimal('0')
    
    def _handle_sell(self, position: Position, quantity: Decimal,
                    price: Decimal, commission: Decimal) -> None:
        """处理卖出交易"""
        if position.quantity <= 0:
            # 增加空头持仓
            # 新的总数量（负数）
            new_quantity = position.quantity - quantity
            
            # 新的总成本
            new_cost = position.total_cost + (quantity * price) + commission
            
            # 更新平均价格
            if new_quantity < 0:
                position.avg_price = new_cost / abs(new_quantity)
            else:
                position.avg_price = Decimal('0')
            
            position.quantity = new_quantity
            position.total_cost = new_cost
            
        else:
            # 平多头持仓
            if quantity <= position.quantity:
                # 部分或全部平仓
                # 卖出收益 = (卖出价 - 平均成本) * 数量 - 手续费
                realized_pnl = (price * quantity) - (position.avg_price * quantity) - commission
                position.realized_pnl += realized_pnl
                position.quantity -= quantity
                
                # 更新总成本
                if position.quantity == 0:
                    position.total_cost = Decimal('0')
                    position.avg_price = Decimal('0')
                else:
                    # 按比例减少总成本
                    position.total_cost = position.total_cost * position.quantity / (position.quantity + quantity)
            else:
                # 先平多仓再开空仓
                long_quantity = position.quantity
                
                # 平多仓部分
                # 分摊手续费
                close_commission = commission * long_quantity / quantity
                realized_pnl = (price * long_quantity) - (position.avg_price * long_quantity) - close_commission
                position.realized_pnl += realized_pnl
                
                # 开空仓部分
                short_quantity = quantity - long_quantity
                open_commission = commission - close_commission
                position.quantity = -short_quantity
                position.total_cost = short_quantity * price + open_commission
                position.avg_price = position.total_cost / short_quantity if short_quantity > 0 else Decimal('0')
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """获取指定股票的持仓"""
        return self.positions.get(symbol)
    
    def get_position_quantity(self, symbol: str) -> float:
        """获取持仓数量（返回float保持兼容）"""
        position = self.positions.get(symbol)
        return float(position.quantity) if position else 0
    
    def get_active_positions(self) -> Dict[str, Position]:
        """获取所有活跃持仓"""
        return {symbol: pos for symbol, pos in self.positions.items() 
                if pos.quantity != 0}
    
    def get_all_positions(self) -> Dict[str, Position]:
        """获取所有持仓（包括已平仓）"""
        return self.positions.copy()
    
    def get_unrealized_pnl(self, symbol: str, current_price: float) -> float:
        """
        计算未实现盈亏
        
        未实现盈亏 = (当前价格 - 平均成本价格) * 持仓数量
        注意：未实现盈亏不包含已支付的手续费
        """
        position = self.positions.get(symbol)
        if not position or position.quantity == 0:
            return 0.0
        
        current_price_d = d(current_price)
        
        if position.quantity > 0:
            # 多头持仓：每股成本 = 总成本 / 数量（包含买入手续费）
            cost_per_share = position.avg_price
            unrealized = (current_price_d - cost_per_share) * position.quantity
        else:
            # 空头持仓
            cost_per_share = position.avg_price
            unrealized = (cost_per_share - current_price_d) * abs(position.quantity)
        
        return float(unrealized)
    
    def get_position_value(self, symbol: str, current_price: float) -> float:
        """获取持仓市值"""
        position = self.positions.get(symbol)
        if not position:
            return 0.0
        
        return float(abs(position.quantity) * d(current_price))
    
    def get_total_realized_pnl(self) -> float:
        """获取总已实现盈亏"""
        total = sum(pos.realized_pnl for pos in self.positions.values())
        return float(total)
    
    def reset(self) -> None:
        """重置所有持仓"""
        self.positions.clear()
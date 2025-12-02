#!/usr/bin/env python3
"""
订单管理器 - 跟踪和管理订单状态
"""

from typing import Dict, List, Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
from events import OrderEvent, FillEvent


class OrderStatus(Enum):
    """订单状态"""
    PENDING = "pending"        # 待发送
    SUBMITTED = "submitted"    # 已提交
    PARTIAL_FILLED = "partial_filled"  # 部分成交
    FILLED = "filled"         # 完全成交
    CANCELLED = "cancelled"   # 已取消
    REJECTED = "rejected"     # 被拒绝
    EXPIRED = "expired"       # 已过期


@dataclass
class OrderRecord:
    """订单记录"""
    order_id: str
    symbol: str
    side: str
    quantity: int
    order_type: str
    status: OrderStatus
    submitted_time: int
    price: Optional[float] = None
    filled_quantity: int = 0
    avg_fill_price: float = 0.0
    commission: float = 0.0
    last_update_time: int = None
    broker_order_id: str = None
    strategy_id: str = None
    
    def __post_init__(self):
        if self.last_update_time is None:
            self.last_update_time = self.submitted_time


class OrderManager:
    """
    订单管理器
    
    职责:
    1. 跟踪所有订单状态
    2. 管理订单生命周期
    3. 提供订单查询接口
    4. 处理部分成交
    """
    
    def __init__(self):
        """初始化订单管理器"""
        self.orders: Dict[str, OrderRecord] = {}
        self._next_order_id = 1
    
    def create_order_record(self, order: OrderEvent) -> OrderRecord:
        """创建订单记录"""
        order_id = self._generate_order_id()
        
        # 直接访问订单字段
        symbol = order.symbol
        side = order.side
        quantity = order.quantity
        order_type = order.order_type
        price = order.price
        strategy_id = getattr(order, 'strategy_id', None)
        
        record = OrderRecord(
            order_id=order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_type=order_type,
            price=price,
            status=OrderStatus.PENDING,
            submitted_time=order.timestamp,
            strategy_id=strategy_id
        )
        
        self.orders[order_id] = record
        return record
    
    def _generate_order_id(self) -> str:
        """生成订单ID"""
        order_id = f"ORD_{self._next_order_id:06d}"
        self._next_order_id += 1
        return order_id
    
    def update_order_status(self, order_id: str, status: OrderStatus,
                           broker_order_id: str = None) -> bool:
        """更新订单状态"""
        if order_id not in self.orders:
            return False
        
        order = self.orders[order_id]
        order.status = status
        order.last_update_time = int(datetime.now().timestamp() * 1000)
        
        if broker_order_id:
            order.broker_order_id = broker_order_id
        
        return True
    
    def process_fill(self, order_id: str, fill: FillEvent) -> bool:
        """处理成交回报"""
        if order_id not in self.orders:
            return False
        
        order = self.orders[order_id]
        fill_quantity = fill.quantity
        fill_price = fill.fill_price
        commission = fill.commission
        
        # 更新成交信息
        total_filled = order.filled_quantity + fill_quantity
        if total_filled > 0:
            # 计算加权平均成交价
            total_value = (order.filled_quantity * order.avg_fill_price + 
                          fill_quantity * fill_price)
            order.avg_fill_price = total_value / total_filled
        else:
            order.avg_fill_price = fill_price
        
        order.filled_quantity = total_filled
        order.commission += commission
        order.last_update_time = fill.timestamp
        
        # 更新订单状态
        if order.filled_quantity >= order.quantity:
            order.status = OrderStatus.FILLED
        elif order.filled_quantity > 0:
            order.status = OrderStatus.PARTIAL_FILLED
        
        return True
    
    def get_order(self, order_id: str) -> Optional[OrderRecord]:
        """获取订单记录"""
        return self.orders.get(order_id)
    
    def get_orders_by_symbol(self, symbol: str) -> List[OrderRecord]:
        """获取指定股票的所有订单"""
        return [order for order in self.orders.values() if order.symbol == symbol]
    
    def get_orders_by_status(self, status: OrderStatus) -> List[OrderRecord]:
        """获取指定状态的所有订单"""
        return [order for order in self.orders.values() if order.status == status]
    
    def get_active_orders(self) -> List[OrderRecord]:
        """获取活跃订单（未完成的订单）"""
        active_statuses = {OrderStatus.PENDING, OrderStatus.SUBMITTED, OrderStatus.PARTIAL_FILLED}
        return [order for order in self.orders.values() if order.status in active_statuses]
    
    def get_completed_orders(self) -> List[OrderRecord]:
        """获取已完成的订单"""
        completed_statuses = {OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.EXPIRED}
        return [order for order in self.orders.values() if order.status in completed_statuses]
    
    def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        if order_id not in self.orders:
            return False
        
        order = self.orders[order_id]
        if order.status not in {OrderStatus.PENDING, OrderStatus.SUBMITTED, OrderStatus.PARTIAL_FILLED}:
            return False
        
        order.status = OrderStatus.CANCELLED
        order.last_update_time = int(datetime.now().timestamp() * 1000)
        return True
    
    def get_order_summary(self) -> Dict:
        """获取订单统计摘要"""
        status_counts = {}
        total_orders = len(self.orders)
        
        for order in self.orders.values():
            status = order.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # 计算成交统计
        filled_orders = self.get_orders_by_status(OrderStatus.FILLED)
        total_commission = sum(order.commission for order in filled_orders)
        
        return {
            'total_orders': total_orders,
            'status_breakdown': status_counts,
            'active_orders': len(self.get_active_orders()),
            'completed_orders': len(self.get_completed_orders()),
            'total_commission_paid': total_commission,
            'filled_orders_count': len(filled_orders)
        }
    
    def cleanup_old_orders(self, days_old: int = 30) -> int:
        """清理旧订单记录"""
        cutoff_time = int((datetime.now().timestamp() - days_old * 86400) * 1000)
        
        old_order_ids = []
        for order_id, order in self.orders.items():
            if (order.last_update_time < cutoff_time and 
                order.status in {OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.EXPIRED}):
                old_order_ids.append(order_id)
        
        for order_id in old_order_ids:
            del self.orders[order_id]
        
        return len(old_order_ids)
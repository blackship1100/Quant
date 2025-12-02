#!/usr/bin/env python3
"""
执行模块抽象接口
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from events.base import EventHandler
from events import OrderEvent, FillEvent
from .order_manager import OrderRecord, OrderStatus


class IOrderManager(ABC):
    """订单管理器抽象接口"""
    
    @abstractmethod
    def create_order_record(self, order: OrderEvent) -> OrderRecord:
        """创建订单记录"""
        pass
    
    @abstractmethod
    def update_order_status(self, order_id: str, status: OrderStatus,
                           broker_order_id: str = None) -> bool:
        """更新订单状态"""
        pass
    
    @abstractmethod
    def process_fill(self, order_id: str, fill: FillEvent) -> bool:
        """处理成交回报"""
        pass
    
    @abstractmethod
    def get_order(self, order_id: str) -> Optional[OrderRecord]:
        """获取订单记录"""
        pass
    
    @abstractmethod
    def get_active_orders(self) -> List[OrderRecord]:
        """获取活跃订单"""
        pass


class IExecutionEngine(EventHandler):
    """执行引擎抽象接口"""
    
    @abstractmethod
    async def execute_order(self, order: OrderEvent) -> None:
        """执行订单"""
        pass
    
    @abstractmethod
    def get_order_manager(self) -> IOrderManager:
        """获取订单管理器"""
        pass
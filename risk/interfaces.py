#!/usr/bin/env python3
"""
风险管理模块抽象接口
"""

from abc import ABC, abstractmethod
from typing import List, Dict
from events.base import EventHandler
from events.trading import OrderEvent
from .risk_rules import RiskViolation


class IRiskRule(ABC):
    """风险规则抽象接口"""
    
    @abstractmethod
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        """
        检查订单是否违反风险规则
        
        Args:
            order: 待检查的订单
            context: 上下文信息（当前持仓、市场数据等）
            
        Returns:
            违规记录列表，空列表表示通过检查
        """
        pass
    
    @property
    @abstractmethod
    def rule_name(self) -> str:
        """规则名称"""
        pass


class IRiskManager(EventHandler):
    """风险管理器抽象接口"""
    
    @abstractmethod
    async def check_order_risk(self, order: OrderEvent) -> None:
        """执行风险检查"""
        pass
    
    @abstractmethod
    def add_risk_rule(self, rule: IRiskRule) -> None:
        """添加风险规则"""
        pass
    
    @abstractmethod
    def remove_risk_rule(self, rule_name: str) -> bool:
        """移除风险规则"""
        pass
    
    @abstractmethod
    def get_risk_summary(self) -> Dict:
        """获取风险摘要"""
        pass
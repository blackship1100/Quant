#!/usr/bin/env python3
"""
风险管理器 - 订单执行前的最后一道安全网

在订单发送给执行模块之前进行最终的风险检查
"""

from typing import List, Dict, Optional
import asyncio
from events import event_bus
from events.trading import OrderEvent, FillEvent
from events import ErrorEvent
from events import KlineEvent
from events import OrderApprovedEvent, OrderRejectedEvent
from events.base import EventHandler
from .risk_rules import (
    IRiskRule, RiskViolation,
    SingleOrderRiskRule,
    PositionConcentrationRule,
    LiquidityRiskRule,
    ComplianceRule,
    SignalFrequencyRule
)
from .interfaces import IRiskManager


class RiskManager(IRiskManager):
    """
    风险管理器 - 订单执行前的安全网
    
    事件流:
    输入: OrderEvent (来自投资组合模块)
    输出: OrderEvent (通过检查) 或 ErrorEvent (拒绝)
    
    核心功能:
    1. 执行多层风险检查
    2. 记录风险违规情况
    3. 根据严重程度决定是否拒绝订单
    """
    
    def __init__(self, trading_hours=None):
        """
        初始化风险管理器

        Args:
            trading_hours: 交易时间限制，支持以下格式：
                - None: 24小时交易（默认）
                - dict: {'start': 570, 'end': 960}  # 9:30-16:00（分钟）
                - list: [{'start': 570, 'end': 720}, {'start': 780, 'end': 960}]  # 多时段
                - str: '24/7' 或 'disabled' 表示24小时交易
        """
        self.risk_rules: List[IRiskRule] = []
        self.violation_history: List[RiskViolation] = []
        self.trading_hours = trading_hours

        # 风险上下文数据
        self.market_prices: Dict[str, float] = {}
        self.current_positions: Dict[str, Dict] = {}
        self.volume_data: Dict[str, Dict] = {}
        self.total_portfolio_value: float = 1000000.0
        self.market_data: Dict[str, Dict] = {}  # 记录完整的市场数据（包括价格、成交量等）

        # 默认风险规则
        self._setup_default_rules()

        # 订阅事件
        event_bus.subscribe(OrderEvent, self)
        event_bus.subscribe(KlineEvent, self)
        event_bus.subscribe(FillEvent, self)
    
    def _setup_default_rules(self) -> None:
        """设置默认风险规则"""
        self.risk_rules = [
            # 移除SingleOrderRiskRule和LiquidityRiskRule，因为订单量已在PortfolioManager中控制
            PositionConcentrationRule(max_position_pct=0.95, max_positions_count=20),
            ComplianceRule(trading_hours=self.trading_hours),  # 传入交易时间配置
            SignalFrequencyRule(max_orders_per_hour=20, max_orders_per_symbol_per_hour=5)
        ]
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, OrderEvent) or isinstance(event, KlineEvent) or isinstance(event, FillEvent)
    
    async def handle(self, event):
        """处理事件"""
        if isinstance(event, OrderEvent):
            await self.check_order_risk(event)
        elif isinstance(event, KlineEvent):
            self.update_market_data(event)
        elif isinstance(event, FillEvent):
            self.update_positions(event)
        else:
            # 忽略其他类型的事件
            return
    
    def update_market_data(self, market_event) -> None:
        """更新市场数据"""
        symbol = market_event.symbol
        price = market_event.close  # 使用收盘价作为最新价格
        volume = market_event.volume
        
        self.market_prices[symbol] = price
        
        # 更新完整的市场数据
        if symbol not in self.market_data:
            self.market_data[symbol] = {}
        
        self.market_data[symbol]['price'] = price
        self.market_data[symbol]['volume'] = volume
        
        # 更新成交量数据（简化处理）
        if symbol not in self.volume_data:
            self.volume_data[symbol] = {'avg_daily_volume': 100000}
    
    def update_positions(self, fill_event) -> None:
        """更新持仓信息"""
        symbol = fill_event.symbol
        side = fill_event.side
        quantity = fill_event.quantity
        fill_price = fill_event.fill_price
        
        if symbol not in self.current_positions:
            self.current_positions[symbol] = {'quantity': 0, 'avg_price': 0.0}
        
        current_pos = self.current_positions[symbol]
        
        if side == 'buy':
            new_qty = current_pos['quantity'] + quantity
            if new_qty != 0:
                new_avg_price = ((current_pos['quantity'] * current_pos['avg_price']) + 
                               (quantity * fill_price)) / new_qty
            else:
                new_avg_price = fill_price
        else:
            new_qty = current_pos['quantity'] - quantity
            new_avg_price = current_pos['avg_price']  # 卖出不改变成本
        
        self.current_positions[symbol] = {
            'quantity': new_qty,
            'avg_price': new_avg_price
        }
    
    
    async def check_order_risk(self, order: OrderEvent) -> None:
        """
        执行风险检查
        
        检查流程:
        1. 收集风险上下文
        2. 执行所有风险规则
        3. 评估风险等级
        4. 决定是否通过或拒绝
        """
        # 构建风险检查上下文
        context = self._build_risk_context(order)
        
        # 执行所有风险规则检查
        all_violations = []
        for rule in self.risk_rules:
            violations = rule.check(order, context)
            all_violations.extend(violations)
        
        # 记录违规
        self.violation_history.extend(all_violations)
        
        # 评估是否通过检查
        critical_violations = [v for v in all_violations if v.severity == 'critical']
        error_violations = [v for v in all_violations if v.severity == 'error']
        
        if critical_violations or error_violations:
            # 有严重或错误级违规：拒绝订单
            await self._reject_order(order, critical_violations + error_violations)
        else:
            # 通过检查：发布批准事件（只有警告或无违规）
            await self._approve_order(order, all_violations)
    
    
    def _build_risk_context(self, order: OrderEvent) -> Dict:
        """构建风险检查上下文"""
        return {
            'market_prices': self.market_prices,
            'current_positions': self.current_positions,
            'volume_data': self.volume_data,
            'total_portfolio_value': self.total_portfolio_value,
            'market_data': self.market_data,  # 添加完整市场数据
            'order': order
        }
    
    async def _approve_order(self, order: OrderEvent, warnings: List[RiskViolation]) -> None:
        """批准订单并发布批准事件"""
        # 记录订单历史（用于频率检查）
        for rule in self.risk_rules:
            if hasattr(rule, 'record_order'):
                rule.record_order(order)
        
        # 准备风险备注
        risk_notes = []
        if warnings:
            warning_messages = [f"{w.violation_type}: {w.message}" for w in warnings]
            risk_notes = warning_messages
            print(f"⚠️ 订单风险警告: {order.symbol} {order.side} {order.quantity} - {'; '.join(warning_messages)}")
        
        # 发布订单批准事件
        approved_event = OrderApprovedEvent(order, risk_notes)
        await event_bus.publish(approved_event)
        
    async def _reject_order(self, order: OrderEvent, violations: List[RiskViolation]) -> None:
        """拒绝订单并发布拒绝事件"""
        violation_details = [f"{v.violation_type}: {v.message}" for v in violations]
        rejection_reason = f"风险违规: {'; '.join(violation_details)}"
        
        print(f"❌ 订单被拒绝: {order.symbol} {order.side} {order.quantity} - {rejection_reason}")
        
        # 发布订单拒绝事件
        rejected_event = OrderRejectedEvent(order, violations, rejection_reason)
        await event_bus.publish(rejected_event)
    
    def add_risk_rule(self, rule: IRiskRule) -> None:
        """添加风险规则"""
        self.risk_rules.append(rule)
    
    def remove_risk_rule(self, rule_name: str) -> bool:
        """移除风险规则"""
        for i, rule in enumerate(self.risk_rules):
            if rule.rule_name == rule_name:
                del self.risk_rules[i]
                return True
        return False
    
    def get_risk_summary(self) -> Dict:
        """获取风险摘要"""
        recent_violations = [
            v for v in self.violation_history 
            if (v.timestamp > (max(self.violation_history, key=lambda x: x.timestamp).timestamp - 3600000))  # 最近1小时
        ] if self.violation_history else []
        
        violation_counts = {}
        for v in recent_violations:
            key = f"{v.rule_name}_{v.severity}"
            violation_counts[key] = violation_counts.get(key, 0) + 1
        
        return {
            'total_violations_1h': len(recent_violations),
            'violation_breakdown': violation_counts,
            'active_rules_count': len(self.risk_rules),
            'current_positions_count': len([p for p in self.current_positions.values() if p['quantity'] != 0]),
            'tracked_symbols_count': len(self.market_prices)
        }
    
    def set_portfolio_value(self, value: float) -> None:
        """设置组合总价值"""
        self.total_portfolio_value = value
    
    def get_compliance_rule(self) -> Optional[ComplianceRule]:
        """获取合规规则（用于配置黑名单等）"""
        for rule in self.risk_rules:
            if isinstance(rule, ComplianceRule):
                return rule
        return None
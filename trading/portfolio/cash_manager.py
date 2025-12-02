#!/usr/bin/env python3
"""
现金管理器 - 使用Decimal提高精度
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict
from dataclasses import dataclass
from datetime import datetime
from events import event_bus
from events import FillEvent
from .interfaces import ICashManager


def d(value) -> Decimal:
    """便捷函数：转换为Decimal"""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


@dataclass
class CashTransaction:
    """现金交易记录 - 使用Decimal"""
    timestamp: int
    amount: Decimal
    transaction_type: str  # 'trade_buy', 'trade_sell', 'dividend', 'deposit', 'withdraw'
    symbol: str = None
    description: str = ""


class CashManager(ICashManager):
    """
    现金管理器 - Decimal版本
    
    使用Decimal类型进行精确计算，避免浮点数误差
    
    职责：
    - 跟踪现金余额
    - 记录现金流水
    - 提供现金可用性查询
    """
    
    def __init__(self, initial_cash: float = 1000000.0):
        """
        初始化现金管理器
        
        Args:
            initial_cash: 初始现金
        """
        self.initial_cash = d(initial_cash)
        self.cash_balance = d(initial_cash)
        self.transactions: List[CashTransaction] = []
        
        # 订阅成交事件
        event_bus.subscribe(FillEvent, self)
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, FillEvent)
    
    async def handle(self, event):
        """处理成交事件"""
        if isinstance(event, FillEvent):
            self.process_fill(event)
    
    def process_fill(self, fill: FillEvent) -> None:
        """处理成交事件，更新现金"""
        symbol = fill.symbol
        side = fill.side
        quantity = d(fill.quantity)
        fill_price = d(fill.fill_price)
        commission = d(fill.commission)
        timestamp = fill.timestamp
        
        if side == 'buy':
            # 买入：扣除资金和手续费
            trade_amount = -(quantity * fill_price + commission)
            transaction_type = 'trade_buy'
        else:
            # 卖出：增加资金，扣除手续费
            trade_amount = quantity * fill_price - commission
            transaction_type = 'trade_sell'
        
        self.cash_balance += trade_amount
        
        # 记录交易
        transaction = CashTransaction(
            timestamp=timestamp,
            amount=trade_amount,
            transaction_type=transaction_type,
            symbol=symbol,
            description=f"{side.upper()} {quantity} shares of {symbol} at {fill_price}"
        )
        self.transactions.append(transaction)
    
    def get_cash_balance(self) -> Decimal:
        """获取现金余额"""
        return self.cash_balance
    
    def get_available_cash(self, reserved_ratio: float = 0.05) -> Decimal:
        """
        获取可用现金
        
        Args:
            reserved_ratio: 保留现金比例（默认5%）
        """
        reserved_amount = self.initial_cash * d(reserved_ratio)
        available = self.cash_balance - reserved_amount
        return max(Decimal('0'), available)
    
    def can_afford(self, amount: float) -> bool:
        """检查是否有足够现金"""
        return self.get_available_cash() >= d(amount)
    
    def deposit(self, amount: float, description: str = "") -> None:
        """存入资金"""
        amount_d = d(amount)
        self.cash_balance += amount_d
        
        transaction = CashTransaction(
            timestamp=int(datetime.now().timestamp() * 1000),
            amount=amount_d,
            transaction_type='deposit',
            description=description or f"Deposit {amount}"
        )
        self.transactions.append(transaction)
    
    def withdraw(self, amount: float, description: str = "") -> bool:
        """提取资金"""
        amount_d = d(amount)
        if not self.can_afford(float(amount_d)):
            return False
        
        self.cash_balance -= amount_d
        
        transaction = CashTransaction(
            timestamp=int(datetime.now().timestamp() * 1000),
            amount=-amount_d,
            transaction_type='withdraw',
            description=description or f"Withdraw {amount}"
        )
        self.transactions.append(transaction)
        return True
    
    def get_transactions(self, limit: int = None) -> List[CashTransaction]:
        """获取交易记录"""
        if limit:
            return self.transactions[-limit:]
        return self.transactions.copy()
    
    def get_transactions_by_type(self, transaction_type: str) -> List[CashTransaction]:
        """根据类型获取交易记录"""
        return [t for t in self.transactions if t.transaction_type == transaction_type]
    
    def get_cash_flow_summary(self) -> Dict[str, Decimal]:
        """获取现金流汇总"""
        summary = {
            'initial_cash': self.initial_cash,
            'current_cash': self.cash_balance,
            'total_deposits': Decimal('0'),
            'total_withdraws': Decimal('0'),
            'total_buy_trades': Decimal('0'),
            'total_sell_trades': Decimal('0'),
            'total_commissions': Decimal('0')
        }
        
        for transaction in self.transactions:
            if transaction.transaction_type == 'deposit':
                summary['total_deposits'] += transaction.amount
            elif transaction.transaction_type == 'withdraw':
                summary['total_withdraws'] += abs(transaction.amount)
            elif transaction.transaction_type == 'trade_buy':
                summary['total_buy_trades'] += abs(transaction.amount)
            elif transaction.transaction_type == 'trade_sell':
                summary['total_sell_trades'] += transaction.amount
        
        return summary
    
    def reset(self, new_initial_cash: float = None) -> None:
        """重置现金管理器"""
        if new_initial_cash is not None:
            self.initial_cash = d(new_initial_cash)
        
        self.cash_balance = self.initial_cash
        self.transactions.clear()
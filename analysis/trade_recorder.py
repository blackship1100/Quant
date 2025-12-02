#!/usr/bin/env python3
"""
交易记录器 - 记录所有交易并提供查询接口
"""

from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, date
import json
from events import event_bus
from events.trading import FillEvent
from .interfaces import ITradeRecorder


@dataclass
class TradeRecord:
    """交易记录"""
    trade_id: str
    timestamp: int
    date: str
    symbol: str
    side: str
    quantity: int
    fill_price: float
    commission: float
    slippage: float
    total_cost: float  # 包含手续费的总成本
    order_id: str
    strategy_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        """转为字典"""
        return asdict(self)


@dataclass
class DailySnapshot:
    """每日资产快照"""
    date: str
    total_value: float
    cash: float
    positions_value: float
    positions_count: int
    total_pnl: float
    realized_pnl: float
    unrealized_pnl: float
    daily_return: float = 0.0
    
    def to_dict(self) -> Dict:
        """转为字典"""
        return asdict(self)


class TradeRecorder(ITradeRecorder):
    """
    交易记录器
    
    职责:
    1. 记录所有成交数据
    2. 生成每日资产快照
    3. 提供交易查询接口
    4. 导出交易数据
    """
    
    def __init__(self):
        """初始化交易记录器"""
        self.trades: List[TradeRecord] = []
        self.daily_snapshots: List[DailySnapshot] = []
        self._next_trade_id = 1
        
        # 订阅成交事件
        event_bus.subscribe(FillEvent, self)
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, FillEvent)
    
    async def handle(self, event):
        """处理成交事件"""
        if isinstance(event, FillEvent):
            self.record_trade(event)
    
    def record_trade(self, fill: FillEvent) -> TradeRecord:
        """记录交易"""
        trade_id = f"T{self._next_trade_id:06d}"
        self._next_trade_id += 1
        
        symbol = fill.symbol
        side = fill.side
        quantity = fill.quantity
        fill_price = fill.fill_price
        commission = fill.commission
        slippage = getattr(fill, 'slippage', 0.0)
        order_id = fill.order_id
        
        # 计算总成本
        if side == 'buy':
            total_cost = quantity * fill_price + commission
        else:
            total_cost = -(quantity * fill_price - commission)
        
        # 创建交易记录
        trade_record = TradeRecord(
            trade_id=trade_id,
            timestamp=fill.timestamp,
            date=datetime.fromtimestamp(fill.timestamp / 1000).strftime('%Y-%m-%d'),
            symbol=symbol,
            side=side,
            quantity=quantity,
            fill_price=fill_price,
            commission=commission,
            slippage=slippage,
            total_cost=total_cost,
            order_id=order_id,
            strategy_id=getattr(fill, 'strategy_id', None)
        )
        
        self.trades.append(trade_record)
        return trade_record
    
    def create_daily_snapshot(self, date_str: str, portfolio_summary: Dict) -> DailySnapshot:
        """创建每日快照"""
        # 查找前一日快照以计算日收益
        prev_snapshot = None
        if self.daily_snapshots:
            prev_snapshot = self.daily_snapshots[-1]
        
        total_value = portfolio_summary['total_value']
        daily_return = 0.0
        
        if prev_snapshot and prev_snapshot.total_value > 0:
            daily_return = (total_value - prev_snapshot.total_value) / prev_snapshot.total_value
        
        snapshot = DailySnapshot(
            date=date_str,
            total_value=total_value,
            cash=portfolio_summary['cash'],
            positions_value=portfolio_summary['positions_value'],
            positions_count=portfolio_summary['positions_count'],
            total_pnl=total_value - portfolio_summary.get('initial_capital', 1000000.0),
            realized_pnl=portfolio_summary.get('realized_pnl', 0.0),
            unrealized_pnl=portfolio_summary.get('unrealized_pnl', 0.0),
            daily_return=daily_return
        )
        
        self.daily_snapshots.append(snapshot)
        return snapshot
    
    def get_trades_by_symbol(self, symbol: str) -> List[TradeRecord]:
        """获取指定股票的交易记录"""
        return [trade for trade in self.trades if trade.symbol == symbol]
    
    def get_trades_by_date_range(self, start_date: str, end_date: str) -> List[TradeRecord]:
        """获取日期范围内的交易记录"""
        return [trade for trade in self.trades 
                if start_date <= trade.date <= end_date]
    
    def get_trades_by_strategy(self, strategy_id: str) -> List[TradeRecord]:
        """获取指定策略的交易记录"""
        return [trade for trade in self.trades 
                if trade.strategy_id == strategy_id]
    
    def get_trading_summary(self) -> Dict:
        """获取交易摘要统计"""
        if not self.trades:
            return {
                'total_trades': 0,
                'buy_trades': 0,
                'sell_trades': 0,
                'total_volume': 0,
                'total_commission': 0.0,
                'avg_commission_per_trade': 0.0,
                'trading_days': 0,
                'symbols_traded': 0
            }
        
        buy_trades = [t for t in self.trades if t.side == 'buy']
        sell_trades = [t for t in self.trades if t.side == 'sell']
        
        total_commission = sum(trade.commission for trade in self.trades)
        total_volume = sum(trade.quantity for trade in self.trades)
        
        unique_dates = set(trade.date for trade in self.trades)
        unique_symbols = set(trade.symbol for trade in self.trades)
        
        return {
            'total_trades': len(self.trades),
            'buy_trades': len(buy_trades),
            'sell_trades': len(sell_trades),
            'total_volume': total_volume,
            'total_commission': total_commission,
            'avg_commission_per_trade': total_commission / len(self.trades),
            'trading_days': len(unique_dates),
            'symbols_traded': len(unique_symbols),
            'first_trade_date': min(unique_dates) if unique_dates else None,
            'last_trade_date': max(unique_dates) if unique_dates else None
        }
    
    def get_symbol_summary(self) -> Dict[str, Dict]:
        """获取各股票交易摘要"""
        symbol_stats = {}
        
        for trade in self.trades:
            symbol = trade.symbol
            if symbol not in symbol_stats:
                symbol_stats[symbol] = {
                    'total_trades': 0,
                    'buy_trades': 0,
                    'sell_trades': 0,
                    'total_quantity': 0,
                    'total_commission': 0.0,
                    'avg_price': 0.0,
                    'total_value': 0.0
                }
            
            stats = symbol_stats[symbol]
            stats['total_trades'] += 1
            stats['total_quantity'] += trade.quantity
            stats['total_commission'] += trade.commission
            stats['total_value'] += abs(trade.total_cost)
            
            if trade.side == 'buy':
                stats['buy_trades'] += 1
            else:
                stats['sell_trades'] += 1
        
        # 计算平均价格
        for symbol, stats in symbol_stats.items():
            if stats['total_quantity'] > 0:
                stats['avg_price'] = stats['total_value'] / stats['total_quantity']
        
        return symbol_stats
    
    def export_trades_to_json(self, filename: str = None) -> str:
        """导出交易记录到JSON"""
        if filename is None:
            filename = f"trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        trades_data = [trade.to_dict() for trade in self.trades]
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump({
                'export_time': datetime.now().isoformat(),
                'total_trades': len(self.trades),
                'trades': trades_data
            }, f, indent=2, ensure_ascii=False)
        
        return filename
    
    def export_snapshots_to_json(self, filename: str = None) -> str:
        """导出每日快照到JSON"""
        if filename is None:
            filename = f"snapshots_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        snapshots_data = [snapshot.to_dict() for snapshot in self.daily_snapshots]
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump({
                'export_time': datetime.now().isoformat(),
                'total_days': len(self.daily_snapshots),
                'snapshots': snapshots_data
            }, f, indent=2, ensure_ascii=False)
        
        return filename
    
    def get_latest_snapshot(self) -> Optional[DailySnapshot]:
        """获取最新快照"""
        return self.daily_snapshots[-1] if self.daily_snapshots else None
    
    def get_snapshots_by_date_range(self, start_date: str, end_date: str) -> List[DailySnapshot]:
        """获取日期范围内的快照"""
        return [snapshot for snapshot in self.daily_snapshots
                if start_date <= snapshot.date <= end_date]
#!/usr/bin/env python3
"""
投资组合管理器 - 系统的"大脑"，负责信号到订单的转换

这是Portfolio Module的核心组件，负责:
1. 接收SignalEvent，结合当前持仓计算目标头寸
2. 使用PositionSizer计算具体交易数量
3. 生成OrderEvent发送给风险模块
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Optional, List
import asyncio
from events import event_bus
from events import SignalEvent, OrderEvent, FillEvent, KlineEvent
from events.base import EventHandler
from .position_tracker import PositionTracker
from .cash_manager import CashManager
from .position_sizer import PositionSizer, SizingMethod
from .interfaces import IPortfolioManager
from datetime import datetime


def d(value) -> Decimal:
    """便捷函数：转换为Decimal"""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


class PortfolioManager(IPortfolioManager):
    """
    投资组合管理器 - 系统的"大脑"
    
    事件流:
    输入: SignalEvent, FillEvent, MarketEvent
    输出: OrderEvent
    
    核心功能:
    1. 根据信号和当前持仓计算目标头寸
    2. 结合资金状况确定交易数量
    3. 生成具体的订单指令
    """
    
    def __init__(self, initial_cash: float = 1000000.0,
                 sizing_method: SizingMethod = SizingMethod.PERCENTAGE):
        """
        初始化投资组合管理器
        
        Args:
            initial_cash: 初始资金
            sizing_method: 头寸计算方法
        """
        # 核心组件
        self.position_tracker = PositionTracker()
        self.cash_manager = CashManager(initial_cash)
        self.position_sizer = PositionSizer(sizing_method)
        
        # 信号跟踪
        self.last_signals: Dict[str, Dict] = {}  # {symbol: {time, direction, strength}}
        self.daily_signal_counts: Dict[str, int] = {}  # {symbol: count}
        
        # 市场数据缓存
        self.market_prices: Dict[str, float] = {}
        self.market_volumes: Dict[str, float] = {}  # 市场成交量缓存
        
        # 配置参数
        self.min_order_value = 1000.0  # 最小订单价值
        self.max_position_count = 20   # 最大持仓股票数
        
        # 订阅事件
        event_bus.subscribe(SignalEvent, self)
        event_bus.subscribe(KlineEvent, self)
        # FillEvent由子组件处理，不直接订阅
    
    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, SignalEvent) or isinstance(event, KlineEvent)
    
    async def handle(self, event):
        """处理事件"""
        if isinstance(event, SignalEvent):
            await self.process_signal(event)
        elif isinstance(event, KlineEvent):
            self.update_market_price(event)
    
    def update_market_price(self, market_event: KlineEvent) -> None:
        """更新市场数据缓存"""
        symbol = market_event.symbol
        price = market_event.close  # 使用收盘价作为最新价格
        volume = market_event.volume
        timestamp = market_event.timestamp
        
        self.market_prices[symbol] = price
        self.market_volumes[symbol] = volume
        
        # 更新权益曲线（如果设置了performance_analyzer）
        if hasattr(self, '_performance_analyzer') and self._performance_analyzer:
            current_value = self.get_total_portfolio_value()
            self._performance_analyzer.update_equity_curve(current_value, timestamp)
        
    
    async def process_signal(self, signal: SignalEvent) -> None:
        """
        处理交易信号，生成订单
        
        增强逻辑：
        1. 信号过滤和验证
        2. 解析信号强度和方向  
        3. 获取当前持仓和价格
        4. 考虑流动性约束计算交易数量
        5. 生成OrderEvent
        """
        
        symbol = signal.symbol
        direction = signal.direction
        strength = signal.strength
        
        # 跳过持有信号
        if direction == 'hold':
            return
        
        # 获取当前价格和成交量
        current_price = self.market_prices.get(symbol)
        if not current_price:
            return  # 没有价格数据，无法交易
        
        # 更新信号跟踪记录
        self._update_signal_tracking(symbol, direction, strength)
        
        # 获取当前持仓
        current_position = self.position_tracker.get_position_quantity(symbol)
        
        # 获取可用资金（已经是Decimal）
        available_cash = self.cash_manager.get_available_cash()
        
        # 转换信号强度 (buy: +, sell: -, hold: 0)
        if direction == 'buy':
            signal_strength = strength
        elif direction == 'sell':
            signal_strength = -strength
        else:
            return
        
        # 检查是否已达到最大持仓数限制
        active_positions = self.position_tracker.get_active_positions()
        if (len(active_positions) >= self.max_position_count and 
            symbol not in active_positions and signal_strength > 0):
            return  # 超过持仓数限制，不能新开仓
        
        # 一步到位计算交易数量（包含流动性约束）
        market_volume = self.market_volumes.get(symbol, 0)
        
        # 早期检查：无成交量时直接返回，避免生成无效订单
        if market_volume <= 0 and direction == 'buy':
            # 买入时必须有流动性
            return
        elif market_volume <= 0 and direction == 'sell' and current_position <= 0:
            # 卖出时，如果没有持仓，也需要流动性
            return
        
        trade_quantity = self.position_sizer.calculate_position_size(
            symbol=symbol,
            signal_strength=signal_strength,
            current_price=current_price,
            available_cash=float(available_cash),  # PositionSizer仍使用float
            current_position=current_position,
            total_portfolio_value=self.get_total_portfolio_value(),
            market_volume=market_volume  # 传递成交量
        )
        
        # 检查是否满足最小交易价值
        if abs(trade_quantity) * current_price < self.min_order_value:
            return
        
        # 生成订单
        if trade_quantity != 0:
            order = self.create_order(
                symbol=symbol,
                quantity=abs(trade_quantity),
                side='buy' if trade_quantity > 0 else 'sell',
                source_signal=signal
            )
            
            # 发送订单到风险模块
            await event_bus.publish(order)
    
    def create_order(self, symbol: str, quantity: int, side: str,
                    source_signal: SignalEvent) -> OrderEvent:
        """创建订单事件"""
        
        order = OrderEvent(
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_type='market',
            strategy_id=getattr(source_signal, 'strategy_id', None)
        )
        
        # 暂时不使用metadata，直接存储在OrderEvent的属性中
        # TODO: 后续可以考虑给OrderEvent添加metadata字典
        
        return order
    
    def get_total_portfolio_value(self) -> float:
        """计算总资产价值"""
        cash = self.cash_manager.get_cash_balance()  # 返回Decimal
        positions_value = Decimal('0')
        
        active_positions = self.position_tracker.get_active_positions()
        for symbol, position in active_positions.items():
            # position的字段已经是Decimal
            current_price = d(self.market_prices.get(symbol, float(position.avg_price)))
            positions_value += abs(position.quantity) * current_price
        
        return float(cash + positions_value)
    
    def get_account_value(self) -> float:
        """获取账户总价值（与get_total_portfolio_value相同）"""
        return self.get_total_portfolio_value()
    
    def get_portfolio_summary(self) -> Dict:
        """获取组合摘要"""
        active_positions = self.position_tracker.get_active_positions()
        total_value = d(self.get_total_portfolio_value())
        
        # 计算各股票的市值和权重
        positions_info = {}
        total_positions_value = Decimal('0')
        
        for symbol, position in active_positions.items():
            # position的字段已经是Decimal
            current_price = d(self.market_prices.get(symbol, float(position.avg_price)))
            market_value = abs(position.quantity) * current_price
            unrealized_pnl = self.position_tracker.get_unrealized_pnl(symbol, float(current_price))
            
            positions_info[symbol] = {
                'quantity': float(position.quantity),
                'avg_price': float(position.avg_price),
                'current_price': float(current_price),
                'market_value': float(market_value),
                'weight': float(market_value / total_value) if total_value > 0 else 0,
                'unrealized_pnl': unrealized_pnl,
                'realized_pnl': float(position.realized_pnl)
            }
            total_positions_value += market_value
        
        cash_balance = self.cash_manager.get_cash_balance()
        return {
            'cash': float(cash_balance),
            'positions_value': float(total_positions_value),
            'total_value': float(total_value),
            'positions_count': len(active_positions),
            'cash_ratio': float(cash_balance / total_value) if total_value > 0 else 1.0,
            'positions': positions_info
        }
    
    def get_performance_metrics(self) -> Dict:
        """获取业绩指标"""
        initial_cash = self.cash_manager.initial_cash  # 直接访问Decimal属性
        current_value = d(self.get_total_portfolio_value())
        
        # 计算总盈亏 - 直接使用当前总价值减去初始资金
        total_pnl = current_value - initial_cash
        
        # 分别计算已实现和未实现收益用于统计
        total_realized_pnl = sum(
            pos.realized_pnl
            for pos in self.position_tracker.get_all_positions().values()
        )
        
        total_unrealized_pnl = Decimal('0')
        for symbol, pos in self.position_tracker.get_active_positions().items():
            current_price = self.market_prices.get(symbol, float(pos.avg_price))
            unrealized = self.position_tracker.get_unrealized_pnl(symbol, current_price)
            total_unrealized_pnl += d(unrealized)
        
        total_return = total_pnl / initial_cash if initial_cash > 0 else Decimal('0')
        
        return {
            'initial_capital': float(initial_cash),
            'current_value': float(current_value),
            'total_pnl': float(total_pnl),
            'total_return': float(total_return),
            'total_return_pct': float(total_return * 100),
            'realized_pnl': float(total_realized_pnl),
            'unrealized_pnl': float(total_unrealized_pnl)
        }
    
    def set_sizing_method(self, method: SizingMethod, **kwargs) -> None:
        """设置头寸计算方法"""
        self.position_sizer.set_method(method, **kwargs)
    
    def set_risk_parameters(self, min_order_value: float = None,
                           max_position_count: int = None) -> None:
        """设置风险参数"""
        if min_order_value is not None:
            self.min_order_value = min_order_value
        if max_position_count is not None:
            self.max_position_count = max_position_count
    
    def _update_signal_tracking(self, symbol: str, direction: str, strength: float):
        """更新信号跟踪记录"""
        now = datetime.now()
        
        # 更新最后信号信息
        self.last_signals[symbol] = {
            'time': now,
            'direction': direction,
            'strength': strength
        }
        
        # 更新当日信号计数（简化版，实际应该按日期重置）
        self.daily_signal_counts[symbol] = self.daily_signal_counts.get(symbol, 0) + 1
        
        # 每日重置计数（简化逻辑）
        if self.daily_signal_counts[symbol] > 20:  # 防止无限增长
            self.daily_signal_counts[symbol] = 1
    
    

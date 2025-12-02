#!/usr/bin/env python3
"""
Portfolio 管理器 - 统一回测和实盘架构
"""

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict, Optional, List, TYPE_CHECKING
import asyncio
from datetime import datetime
from events import event_bus
from events import SignalEvent, DirectionalSignal, OrderEvent, FillEvent, KlineEvent, PositionTargetEvent, RebalanceEvent
from events.base import EventHandler
from .position_tracker import PositionTracker
from .cash_manager import CashManager
from .position_sizer import PositionSizer, SizingMethod
from .interfaces import IPortfolioManager

if TYPE_CHECKING:
    from trading.execution import IExecutionEngine
    from trading.brokers.base import BaseBroker


class BasePortfolioManager(IPortfolioManager, ABC):
    """Portfolio 管理器抽象基类"""

    def __init__(self,
                 initial_cash: float = 1000000.0,
                 max_position_count: int = 10,
                 min_order_value: float = 1000.0,
                 min_order_quantity: Optional[float] = None,  # 新增：最小订单数量
                 sizing_method: SizingMethod = SizingMethod.AMOUNT):
        # 通用组件
        self.position_tracker = PositionTracker()
        self.position_sizer = PositionSizer(
            method=sizing_method
        )

        # 配置参数
        self.initial_cash = initial_cash
        self.max_position_count = max_position_count
        self.min_order_value = min_order_value
        self.min_order_quantity = min_order_quantity  # 新增

        # 市场数据缓存
        self.market_prices: Dict[str, float] = {}
        self.market_volumes: Dict[str, int] = {}

        # 信号跟踪
        self.last_signals: Dict[str, Dict] = {}  # {symbol: {time, direction, strength}}
        self.daily_signal_counts: Dict[str, int] = {}  # {symbol: count}

        # 订阅事件
        event_bus.subscribe(SignalEvent, self)
        event_bus.subscribe(KlineEvent, self)

    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, (SignalEvent, KlineEvent))

    async def handle(self, event):
        """处理事件"""
        if isinstance(event, SignalEvent):
            await self.process_signal(event)
        elif isinstance(event, KlineEvent):
            self.update_market_price(event)

    def update_market_price(self, market_event: KlineEvent) -> None:
        """更新市场价格"""
        symbol = market_event.symbol
        price = market_event.close
        volume = market_event.volume
        timestamp = market_event.timestamp

        self.market_prices[symbol] = price
        self.market_volumes[symbol] = volume

        # 成交量更新完成（不再打印调试信息）

        # 更新权益曲线（如果设置了performance_analyzer）
        if hasattr(self, '_performance_analyzer') and self._performance_analyzer:
            current_value = self.get_total_portfolio_value()
            self._performance_analyzer.update_equity_curve(current_value, timestamp)


    def _validate_signal(self, signal) -> bool:
        """信号验证 - 支持多种信号类型"""
        if isinstance(signal, DirectionalSignal):
            return signal.strength > 0 and signal.direction in ['long', 'short', 'close_long', 'close_short']
        elif isinstance(signal, PositionTargetEvent):
            return signal.target_long >= 0 and signal.target_short >= 0
        return False

    def _check_position_limits(self, symbol: str, signal_strength: float) -> bool:
        """检查持仓数限制"""
        active_positions = self.position_tracker.get_active_positions()
        if (len(active_positions) >= self.max_position_count and
            symbol not in active_positions and signal_strength > 0):
            return False
        return True

    def _check_liquidity_constraints(self, direction: str, market_volume: int, current_position: int) -> bool:
        """检查流动性约束 - 参考回测：成交量10%限制"""
        if market_volume <= 0:
            # 成交量为0时，任何交易都不允许
            print(f"⚠️ [Portfolio] 流动性不足: 成交量={market_volume}, 方向={direction}")
            return False

        # 流动性约束：最多交易成交量的10%
        max_trade_volume = max(1, int(market_volume * 0.1))
        trade_amount = abs(current_position)  # 简化：假设当前交易量等于持仓变化

        if trade_amount > max_trade_volume:
            print(f"⚠️ [Portfolio] 流动性约束: 交易量{trade_amount} > 10%成交量{max_trade_volume}")
            return False

        return True


    def set_risk_parameters(self, min_order_value: float = None,
                           max_position_count: int = None) -> None:
        """设置风险参数"""
        if min_order_value is not None:
            self.min_order_value = min_order_value
        if max_position_count is not None:
            self.max_position_count = max_position_count

    def set_sizing_method(self, method: SizingMethod, **kwargs) -> None:
        """设置头寸计算方法"""
        self.position_sizer.set_method(method, **kwargs)

    def _update_signal_tracking(self, signal):
        """更新信号跟踪记录 - 兼容多种信号类型"""
        symbol = signal.symbol
        now = datetime.now()

        # 根据信号类型提取信息
        if isinstance(signal, DirectionalSignal):
            direction = signal.direction
            strength = signal.strength
        elif isinstance(signal, PositionTargetEvent):
            direction = f"target_long={signal.target_long},target_short={signal.target_short}"
            strength = max(signal.target_long, signal.target_short)  # 使用最大仓位作为强度
        else:
            return

        # 更新最后信号信息
        self.last_signals[symbol] = {
            'time': now,
            'direction': direction,
            'strength': strength,
            'signal_type': type(signal).__name__
        }

        # 更新当日信号计数
        self.daily_signal_counts[symbol] = self.daily_signal_counts.get(symbol, 0) + 1

        # 防止无限增长
        if self.daily_signal_counts[symbol] > 20:
            self.daily_signal_counts[symbol] = 1

    def get_account_value(self) -> float:
        """获取账户总价值（与get_total_portfolio_value相同）"""
        return self.get_total_portfolio_value()

    def create_order(self, symbol: str, quantity: int, side: str,
                    source_signal: DirectionalSignal) -> OrderEvent:
        """创建订单事件（兼容方法）"""
        return self._create_order(symbol, side, 'long', quantity, source_signal)

    def get_total_portfolio_value(self) -> float:
        """获取投资组合总价值"""
        cash_value = float(self.get_cash_balance())
        positions_value = 0.0

        for symbol, position in self.position_tracker.get_all_positions().items():
            if position.quantity != 0:
                current_price = self.market_prices.get(symbol, float(position.avg_price) if hasattr(position, 'avg_price') else 0)
                # 不使用abs！空头仓位应该是负值
                positions_value += float(position.quantity) * current_price

        return cash_value + positions_value

    async def process_signal(self, signal: SignalEvent) -> None:
        """处理信号事件 - 统一处理入口"""
        if isinstance(signal, PositionTargetEvent):
            await self._process_position_signal(signal)
        elif isinstance(signal, RebalanceEvent):
            await self._process_rebalance_signal(signal)
        elif isinstance(signal, DirectionalSignal):
            await self._process_position_signal(signal)
        else:
            print(f"⚠️ [Portfolio] 未知信号类型: {type(signal)}")

    async def _process_position_signal(self, signal) -> None:
        """处理仓位信号 - 支持DirectionalSignal和PositionTargetEvent"""
        # 1. 基础验证
        if not self._validate_signal(signal):
            return

        symbol = signal.symbol

        # 2. 信号跟踪记录
        self._update_signal_tracking(signal)

        # 3. 获取市场数据
        current_price = self.market_prices.get(symbol)
        if not current_price:
            print(f"⚠️ [Portfolio] 无价格数据: {symbol}")
            return

        market_volume = self.market_volumes.get(symbol, 0)

        # 4. 获取当前持仓
        current_long = self._get_long_position(symbol)
        current_short = self._get_short_position(symbol)

        # 5. 计算目标仓位（根据信号类型处理）
        target_long, target_short = await self._calculate_target_positions(signal, current_price, current_long, current_short)

        print(f"🎯 [Portfolio] 信号处理: {symbol}")
        print(f"📊 [Portfolio] 当前仓位: 多头={current_long}, 空头={current_short}")
        print(f"📊 [Portfolio] 目标仓位: 多头={target_long}, 空头={target_short}")

        # 6. 风控检查
        if not await self._check_risk_constraints(signal, symbol, target_long, target_short, current_long, current_short, market_volume):
            return

        # 7. 计算调整差额并生成订单
        orders = await self._generate_position_orders(signal, symbol, target_long, target_short, current_long, current_short, current_price, market_volume)

        # 8. 发布订单
        for order in orders:
            await event_bus.publish(order)
            print(f"📤 [Portfolio] 订单已生成: {symbol} {order.side} {abs(order.quantity)}")

    async def _process_rebalance_signal(self, signal) -> None:
        """处理再平衡信号"""
        if not isinstance(signal, RebalanceEvent):
            print(f"⚠️ [Portfolio] 信号类型错误，期望RebalanceEvent")
            return

        print(f"⚖️ [Portfolio] 组合再平衡信号: {signal.target_weights}")
        # TODO: 实现再平衡逻辑
        print(f"⚠️ [Portfolio] 再平衡功能待实现")

    def _get_long_position(self, symbol: str) -> float:
        """获取多头仓位数量"""
        # TODO: 需要PositionTracker支持分别跟踪多空
        # 暂时返回当前仓位的正数部分
        current_pos = self.position_tracker.get_position_quantity(symbol)
        return max(0, float(current_pos))

    def _get_short_position(self, symbol: str) -> float:
        """获取空头仓位数量"""
        # TODO: 需要PositionTracker支持分别跟踪多空
        # 暂时返回当前仓位的负数部分
        current_pos = self.position_tracker.get_position_quantity(symbol)
        return max(0, -float(current_pos))

    def _create_futures_order(self, symbol: str, side: str, pos_side: str,
                             quantity: int, source_signal) -> OrderEvent:
        """创建期货订单（支持posSide）"""
        order = OrderEvent(
            symbol=symbol,
            side=side,                    # 'buy' 或 'sell'
            quantity=quantity,
            order_type='market',
            strategy_id=source_signal.strategy_id,
            parent_id=source_signal.id
        )

        # 添加期货特有的属性
        order.pos_side = pos_side       # 'long' 或 'short'

        return order

    async def _calculate_target_positions(self, signal, current_price: float, current_long: float, current_short: float) -> tuple[float, float]:
        """计算目标仓位 - 根据信号类型处理"""
        if isinstance(signal, PositionTargetEvent):
            # 直接使用目标仓位
            return signal.target_long, signal.target_short

        elif isinstance(signal, DirectionalSignal):
            # 使用PositionSizer计算
            return await self._calculate_directional_targets(signal, current_price, current_long, current_short)

        return current_long, current_short

    async def _calculate_directional_targets(self, signal: DirectionalSignal, current_price: float, current_long: float, current_short: float) -> tuple[float, float]:
        """根据DirectionalSignal计算目标仓位"""
        direction = signal.direction
        strength = signal.strength

        # 转换为信号强度
        if direction == 'long':
            signal_strength = strength
        elif direction == 'short':
            signal_strength = -strength
        elif direction == 'close_long':
            # 平多仓 - 目标多头仓位为0
            return 0, current_short
        elif direction == 'close_short':
            # 平空仓 - 目标空头仓位为0
            return current_long, 0
        else:
            return current_long, current_short

        # 使用PositionSizer计算交易数量
        try:
            # 对于LivePortfolioManager，使用异步方法获取可用资金
            if hasattr(self, 'get_available_cash'):
                available_cash = float(await self.get_available_cash())
            else:
                available_cash = 100000.0
            trade_quantity = self.position_sizer.calculate_position_size(
                symbol=signal.symbol,
                signal_strength=signal_strength,
                current_price=current_price,
                available_cash=available_cash,
                current_position=current_long - current_short,  # 净仓位
                total_portfolio_value=self.get_total_portfolio_value(),
                market_volume=self.market_volumes.get(signal.symbol, 1000)
            )

            if trade_quantity > 0:
                # 做多 - 目标多头仓位增加
                return current_long + trade_quantity, current_short
            elif trade_quantity < 0:
                # 做空 - 目标空头仓位增加
                return current_long, current_short + abs(trade_quantity)
            else:
                return current_long, current_short

        except Exception as e:
            print(f"⚠️ [Portfolio] PositionSizer计算失败: {e}")
            return current_long, current_short

    async def _check_risk_constraints(self, signal, symbol: str, target_long: float, target_short: float,
                                    current_long: float, current_short: float, market_volume: int) -> bool:
        """风控检查 - 统一风控框架"""
        # 1. 检查持仓数限制
        net_position_change = (target_long - current_long) + (target_short - current_short)
        if not self._check_position_limits(symbol, net_position_change):
            print(f"⚠️ [Portfolio] 持仓数限制检查失败: {symbol}")
            return False

        # 2. 检查可用资金
        available_cash = await self.get_available_cash()
        if available_cash <= 0:
            print(f"⚠️ [Portfolio] 资金不足: ${available_cash}")
            return False

        # 3. 检查流动性约束
        if not self._check_position_liquidity(symbol, target_long, target_short, current_long, current_short, market_volume):
            return False

        # 4. 检查最小订单价值
        current_price = self.market_prices.get(symbol, 0)
        if current_price > 0:
            long_diff = abs(target_long - current_long)
            short_diff = abs(target_short - current_short)
            max_order_value = max(long_diff, short_diff) * current_price

            if max_order_value > 0 and max_order_value < self.min_order_value:
                print(f"⚠️ [Portfolio] 订单价值过小: ${max_order_value:.2f} < ${self.min_order_value}")
                return False

        return True

    def _check_position_liquidity(self, symbol: str, target_long: float, target_short: float,
                                current_long: float, current_short: float, market_volume: int) -> bool:
        """检查仓位调整的流动性约束"""
        long_diff = target_long - current_long
        short_diff = target_short - current_short

        # 检查多头调整流动性
        if long_diff > 0:  # 增加多头
            if not self._check_liquidity_constraints('buy', market_volume, current_long):
                print(f"⚠️ [Portfolio] 多头买入流动性不足: {symbol} +{long_diff}")
                return False
        elif long_diff < 0:  # 减少多头
            if not self._check_liquidity_constraints('sell', market_volume, current_long):
                print(f"⚠️ [Portfolio] 多头卖出流动性不足: {symbol} {long_diff}")
                return False

        # 检查空头调整流动性
        if short_diff > 0:  # 增加空头
            if not self._check_liquidity_constraints('sell', market_volume, current_short):
                print(f"⚠️ [Portfolio] 空头卖出流动性不足: {symbol} +{short_diff}")
                return False
        elif short_diff < 0:  # 减少空头
            if not self._check_liquidity_constraints('buy', market_volume, current_short):
                print(f"⚠️ [Portfolio] 空头买入流动性不足: {symbol} {short_diff}")
                return False

        return True

    async def _generate_position_orders(self, signal, symbol: str, target_long: float, target_short: float,
                                      current_long: float, current_short: float, current_price: float, market_volume: int) -> list:
        """生成仓位调整订单"""
        orders = []

        # 计算调整差额
        long_diff = target_long - current_long
        short_diff = target_short - current_short

        # 处理多头调整
        if long_diff != 0:
            if long_diff > 0:
                # 增加多头
                order = self._create_order(symbol, 'buy', 'long', abs(long_diff), signal)
                orders.append(order)
                print(f"📈 [Portfolio] 生成开多订单: {symbol} +{abs(long_diff)}")
            else:
                # 减少多头
                order = self._create_order(symbol, 'sell', 'long', abs(long_diff), signal)
                orders.append(order)
                print(f"📉 [Portfolio] 生成平多订单: {symbol} -{abs(long_diff)}")

        # 处理空头调整
        if short_diff != 0:
            if short_diff > 0:
                # 增加空头
                order = self._create_order(symbol, 'sell', 'short', abs(short_diff), signal)
                orders.append(order)
                print(f"📉 [Portfolio] 生成开空订单: {symbol} +{abs(short_diff)}")
            else:
                # 减少空头
                order = self._create_order(symbol, 'buy', 'short', abs(short_diff), signal)
                orders.append(order)
                print(f"📈 [Portfolio] 生成平空订单: {symbol} -{abs(short_diff)}")

        return orders

    def _create_order(self, symbol: str, side: str, pos_side: str, quantity: int, source_signal) -> OrderEvent:
        """统一订单创建方法 - 兼容现货和期货"""
        order = OrderEvent(
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_type='market',
            strategy_id=source_signal.strategy_id,
            parent_id=source_signal.id
        )

        # 添加期货特有的位置方向（如果需要）
        if pos_side in ['long', 'short']:
            order.pos_side = pos_side

        return order

    # 抽象方法
    @abstractmethod
    async def get_available_cash(self) -> Decimal:
        """获取可用现金"""
        pass

    @abstractmethod
    def get_cash_balance(self) -> Decimal:
        """获取现金余额"""
        pass

    @abstractmethod
    async def sync_positions(self) -> None:
        """同步持仓信息"""
        pass


class BacktestPortfolioManager(BasePortfolioManager):
    """回测版 Portfolio 管理器"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # 回测专用组件
        self.cash_manager = CashManager(self.initial_cash)

        # 注意：CashManager和PositionTracker在各自的__init__中已经订阅了FillEvent
        # 无需重复订阅

    async def get_available_cash(self) -> Decimal:
        """获取可用现金 - 从CashManager"""
        return self.cash_manager.get_available_cash()

    def get_cash_balance(self) -> Decimal:
        """获取现金余额 - 从CashManager"""
        return self.cash_manager.get_cash_balance()

    async def sync_positions(self) -> None:
        """同步持仓 - 回测模式无需同步"""
        pass

    def get_portfolio_summary(self) -> Dict:
        """获取组合摘要"""
        positions = self.position_tracker.get_all_positions()
        total_value = self.get_total_portfolio_value()
        cash_balance = float(self.get_cash_balance())

        # 构建持仓详情
        positions_info = {}
        total_positions_value = 0.0

        for symbol, position in positions.items():
            if position.quantity != 0:
                current_price = self.market_prices.get(symbol, float(position.avg_price))
                # 不使用abs！保留正负号
                market_value = float(position.quantity) * current_price
                unrealized_pnl = self.position_tracker.get_unrealized_pnl(symbol, current_price)

                positions_info[symbol] = {
                    'quantity': float(position.quantity),
                    'avg_price': float(position.avg_price),
                    'current_price': current_price,
                    'market_value': market_value,
                    'weight': abs(market_value) / total_value if total_value > 0 else 0,  # 权重用绝对值
                    'unrealized_pnl': unrealized_pnl,
                    'realized_pnl': float(position.realized_pnl)
                }
                total_positions_value += market_value

        return {
            'total_value': total_value,
            'cash_balance': cash_balance,
            'positions_count': len([p for p in positions.values() if p.quantity != 0]),
            'positions_value': total_positions_value,
            'cash_ratio': cash_balance / total_value if total_value > 0 else 0,
            'positions': positions_info
        }

    def get_performance_metrics(self) -> Dict:
        """获取业绩指标"""
        initial_cash = self.cash_manager.initial_cash  # 直接访问Decimal属性
        current_value = Decimal(str(self.get_total_portfolio_value()))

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
            total_unrealized_pnl += Decimal(str(unrealized))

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


class LivePortfolioManager(BasePortfolioManager):
    """实盘版 Portfolio 管理器"""

    def __init__(self, broker: 'BaseBroker', **kwargs):
        super().__init__(**kwargs)

        # 实盘依赖券商获取真实数据
        self.broker = broker

        # 本地缓存真实数据
        self._cached_balance: Optional[Decimal] = None
        self._last_sync_time: int = 0
        self._sync_interval: int = 5000  # 5秒同步一次
        self._last_position_sync: int = 0  # 上次持仓同步时间

        # 订阅成交事件来更新本地状态
        event_bus.subscribe(FillEvent, self.position_tracker)

    async def get_available_cash(self) -> Decimal:
        """获取可用现金 - 从交易所API"""
        await self._maybe_sync_balance()
        return self._cached_balance or Decimal('0')

    def get_cash_balance(self) -> Decimal:
        """获取现金余额 - 从交易所API"""
        return self._cached_balance or Decimal('0')

    async def process_signal(self, signal: SignalEvent) -> None:
        """处理交易信号 - 实盘版本（先同步持仓）"""
        # 先同步持仓，确保数据最新
        await self.sync_positions()

        # 调用父类的处理逻辑
        await super().process_signal(signal)

    async def sync_positions(self) -> None:
        """同步持仓 - 从券商获取真实持仓"""
        try:
            import time
            current_time = int(time.time() * 1000)

            # 防止频繁同步，最少1秒同步一次
            if current_time - self._last_position_sync < 1000:
                return

            # 获取券商真实持仓
            positions = await self.broker.get_positions()

            # 清空本地持仓
            self.position_tracker.positions.clear()

            if positions and len(positions) > 0:
                # 更新为真实持仓
                has_position = False
                for pos in positions:
                    symbol = pos.get('symbol')
                    # 注意：OKX返回的可能是 'contracts' 或 'size'
                    size = pos.get('contracts', 0) or pos.get('size', 0) or pos.get('amount', 0)
                    avg_price = pos.get('averagePrice', 0) or pos.get('avg_price', 0)
                    side = pos.get('side', 'long')  # OKX持仓方向: 'long' 或 'short'

                    if symbol and size != 0:
                        from trading.portfolio.position_tracker import Position
                        from decimal import Decimal

                        position = Position(symbol=symbol)
                        # 根据持仓方向调整数量符号
                        if side == 'short':
                            position.quantity = -Decimal(str(abs(size)))  # 空仓为负数
                        else:  # side == 'long'
                            position.quantity = Decimal(str(abs(size)))   # 多仓为正数
                        position.avg_price = Decimal(str(avg_price)) if avg_price else Decimal('0')
                        self.position_tracker.positions[symbol] = position

                        direction = "空仓" if side == 'short' else "多仓"
                        print(f"  📦 {symbol}: {direction} {abs(size)} @ {avg_price:.2f}")
                        has_position = True

                if has_position:
                    print(f"✅ 持仓同步完成: 共{len(self.position_tracker.positions)}个持仓")
                else:
                    print("📦 无持仓")
                self._last_position_sync = current_time
            else:
                print("📦 无持仓")
                self._last_position_sync = current_time

        except Exception as e:
            print(f"❌ 持仓同步失败: {e}")

    async def _maybe_sync_balance(self) -> None:
        """根据时间间隔同步余额"""
        import time
        current_time = int(time.time() * 1000)

        if current_time - self._last_sync_time > self._sync_interval:
            await self._sync_balance_from_exchange()
            self._last_sync_time = current_time

    async def _sync_balance_from_exchange(self) -> None:
        """从券商同步余额"""
        try:
            balance_info = await self.broker.get_account_balance()

            if balance_info and 'free' in balance_info:
                # 期货交易使用可用余额（包含保证金计算）
                usdt_balance = balance_info['free'].get('USDT', 0)

                # 也可以选择使用 total 余额减去已用保证金
                # usdt_total = balance_info.get('total', {}).get('USDT', 0)
                # usdt_used = balance_info.get('used', {}).get('USDT', 0)
                # usdt_balance = usdt_total - usdt_used

                self._cached_balance = Decimal(str(usdt_balance))
                print(f"💰 余额同步: ${self._cached_balance} USDT (可用余额)")

        except Exception as e:
            print(f"❌ 余额同步失败: {e}")

    def get_portfolio_summary(self) -> Dict:
        """获取组合摘要"""
        positions = self.position_tracker.get_all_positions()
        total_value = self.get_total_portfolio_value()
        cash_balance = float(self.get_cash_balance())

        return {
            'total_value': total_value,
            'cash_balance': cash_balance,
            'positions_count': len([p for p in positions.values() if p != 0]),
            'positions_value': total_value - cash_balance,
            'cash_ratio': cash_balance / total_value if total_value > 0 else 0
        }

    def get_performance_metrics(self) -> Dict:
        """获取业绩指标"""
        # 实盘模式简单返回基础指标
        return {
            'total_return': 0.0,
            'daily_return': 0.0,
            'sharpe_ratio': 0.0,
            'max_drawdown': 0.0,
            'win_rate': 0.0
        }


# 工厂函数
def create_portfolio_manager(mode: str = 'backtest', **kwargs) -> BasePortfolioManager:
    """
    创建Portfolio管理器

    Args:
        mode: 'backtest' 或 'live'
        **kwargs: 其他配置参数
    """
    if mode == 'backtest':
        return BacktestPortfolioManager(**kwargs)
    elif mode == 'live':
        broker = kwargs.pop('broker')
        return LivePortfolioManager(broker=broker, **kwargs)
    else:
        raise ValueError(f"不支持的模式: {mode}")


# 为了兼容性，保持原有的PortfolioManager别名
PortfolioManager = BacktestPortfolioManager
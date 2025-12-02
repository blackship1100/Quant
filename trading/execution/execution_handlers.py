#!/usr/bin/env python3
"""
执行处理器 - 处理不同执行模式的具体逻辑
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional, List
from enum import Enum
import asyncio
from events import OrderEvent, FillEvent, KlineEvent
from .commission_models import ICommissionModel, PercentageCommissionModel
from .order_manager import OrderManager, OrderStatus


class ExecutionMode(Enum):
    """执行模式"""
    BACKTEST = "backtest"
    LIVE = "live"


class ExecutionHandler(ABC):
    """执行处理器抽象基类"""

    def __init__(self):
        self.commission_model: ICommissionModel = PercentageCommissionModel()

    @abstractmethod
    async def execute_order_internal(self, order: OrderEvent, order_record) -> Optional[FillEvent]:
        """执行订单的内部逻辑 - 子类必须实现"""
        pass

    @abstractmethod
    def update_market_data(self, event) -> None:
        """更新市场数据 - 子类必须实现"""
        pass

    def set_commission_model(self, model: ICommissionModel) -> None:
        """设置手续费模型 - 通用方法"""
        self.commission_model = model


class BacktestHandler(ExecutionHandler):
    """回测执行处理器"""

    def __init__(self):
        super().__init__()
        self.market_prices: Dict[str, float] = {}
        self.market_volumes: Dict[str, int] = {}
        self.market_impact_bps = 2.0

        # 挂单管理
        self.pending_orders: Dict[str, Dict] = {}  # order_id -> order_info

        # 市场深度模拟（简化）
        self.bid_ask_spread_bps = 5.0  # 买卖价差5个基点

    def update_market_data(self, event) -> None:
        """更新市场数据并检查挂单"""
        if hasattr(event, 'symbol'):
            self.market_prices[event.symbol] = event.close
            self.market_volumes[event.symbol] = event.volume

            # 检查挂单是否可以成交
            fills = self.check_pending_orders()

            # 如果有成交，发布成交事件
            if fills:
                import asyncio
                from events import event_bus

                async def publish_fills():
                    for fill in fills:
                        await event_bus.publish(fill)

                # 在事件循环中发布成交事件
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        asyncio.create_task(publish_fills())
                    else:
                        loop.run_until_complete(publish_fills())
                except RuntimeError:
                    # 如果没有事件循环，直接运行
                    asyncio.run(publish_fills())

    async def execute_order_internal(self, order: OrderEvent, order_record) -> Optional[FillEvent]:
        """回测执行逻辑 - 支持市价单和限价单"""
        print(f"🔍 [回测] 执行订单: {order.symbol} {order.side} {order.quantity} ({order.order_type})")

        # 获取市场数据
        market_price = self.market_prices.get(order.symbol)
        if not market_price:
            print(f"⚠️ [回测] 无市场价格数据: {order.symbol}")
            return None

        market_volume = self.market_volumes.get(order.symbol, 0)
        if market_volume <= 0:
            print(f"⚠️ [回测] 零成交量，无法执行: {order.symbol}")
            return None

        # 根据订单类型处理
        if order.order_type == 'market':
            return self._execute_market_order(order, order_record, market_price)
        elif order.order_type == 'limit':
            return self._execute_limit_order(order, order_record, market_price)
        else:
            print(f"⚠️ [回测] 不支持的订单类型: {order.order_type}")
            return None

    def _calculate_fill_price_with_slippage(self, order: OrderEvent, market_price: float) -> float:
        """计算带滑点的成交价格"""
        # 基础价格
        if order.order_type == 'market':
            base_price = market_price
        elif order.order_type == 'limit' and order.price:
            if order.side == 'buy':
                base_price = min(market_price, order.price)
            else:
                base_price = max(market_price, order.price)
        else:
            base_price = market_price

        # 应用交易冲击
        market_impact = market_price * (self.market_impact_bps / 10000.0)

        if order.side == 'buy':
            return base_price + market_impact
        else:
            return max(base_price - market_impact, 0.01)

    def configure_for_backtest(self, enable_strict_checks: bool = True,
                              max_impact: float = 0.1):
        """配置回测专用参数"""
        self.enable_volume_checks = enable_strict_checks
        self._instant_volume_limit = max_impact

        print(f"📊 [回测] 配置更新: 严格检查={enable_strict_checks}, "
              f"最大冲击={max_impact:.1%}")

    def _execute_market_order(self, order: OrderEvent, order_record, market_price: float) -> Optional[FillEvent]:
        """执行市价单 - 立即成交"""
        print(f"💰 [回测] 执行市价单: {order.symbol}")

        # 计算成交价格（考虑买卖价差和滑点）
        fill_price = self._calculate_market_fill_price(order, market_price)

        # 创建成交事件
        fill = self._create_fill_event(order, order_record, fill_price, order.quantity)

        print(f"✅ [回测] 市价单成交: {order.symbol} @ {fill_price:.4f}")
        return fill

    def _execute_limit_order(self, order: OrderEvent, order_record, market_price: float) -> Optional[FillEvent]:
        """执行限价单 - 检查是否可以成交"""
        if not order.price:
            print(f"⚠️ [回测] 限价单缺少价格: {order.symbol}")
            return None

        print(f"📋 [回测] 执行限价单: {order.symbol} @ {order.price:.4f}")

        # 检查限价单是否可以立即成交
        can_fill = self._can_limit_order_fill(order, market_price)

        if can_fill:
            # 立即成交，使用限价价格或更优价格
            fill_price = self._calculate_limit_fill_price(order, market_price)
            fill = self._create_fill_event(order, order_record, fill_price, order.quantity)
            print(f"✅ [回测] 限价单立即成交: {order.symbol} @ {fill_price:.4f}")
            return fill
        else:
            # 挂单等待
            self.pending_orders[order_record.order_id] = {
                'order': order,
                'order_record': order_record,
                'submit_price': market_price
            }
            print(f"⏳ [回测] 限价单挂单等待: {order.symbol} @ {order.price:.4f}")
            return None  # 返回None表示挂单

    def _can_limit_order_fill(self, order: OrderEvent, market_price: float) -> bool:
        """检查限价单是否可以立即成交"""
        if order.side == 'buy':
            # 买单：限价 >= 市价时可以成交
            return order.price >= market_price
        else:
            # 卖单：限价 <= 市价时可以成交
            return order.price <= market_price

    def _calculate_market_fill_price(self, order: OrderEvent, market_price: float) -> float:
        """计算市价单成交价格"""
        # 应用买卖价差
        spread = market_price * (self.bid_ask_spread_bps / 10000.0)

        if order.side == 'buy':
            # 买单按卖价成交
            base_price = market_price + spread / 2
        else:
            # 卖单按买价成交
            base_price = market_price - spread / 2

        # 应用市场冲击
        market_impact = market_price * (self.market_impact_bps / 10000.0)

        if order.side == 'buy':
            return base_price + market_impact
        else:
            return max(base_price - market_impact, 0.01)

    def _calculate_limit_fill_price(self, order: OrderEvent, market_price: float) -> float:
        """计算限价单成交价格"""
        if order.side == 'buy':
            # 买单：取限价和市价的较小值（更优价格）
            return min(order.price, market_price)
        else:
            # 卖单：取限价和市价的较大值（更优价格）
            return max(order.price, market_price)

    def _create_fill_event(self, order: OrderEvent, order_record, fill_price: float, quantity: int) -> FillEvent:
        """创建成交事件"""
        # 计算手续费
        commission = self.commission_model.calculate_commission(
            order.symbol, quantity, fill_price
        )

        return FillEvent(
            symbol=order.symbol,
            side=order.side,
            quantity=quantity,
            fill_price=fill_price,
            commission=commission,
            order_id=order_record.order_id,
            strategy_id=getattr(order, 'strategy_id', None),
            pos_side=getattr(order, 'pos_side', None)  # 添加持仓方向
        )

    def check_pending_orders(self) -> List[FillEvent]:
        """检查挂单是否可以成交"""
        fills = []
        completed_orders = []

        for order_id, order_info in self.pending_orders.items():
            order = order_info['order']
            order_record = order_info['order_record']

            market_price = self.market_prices.get(order.symbol)
            if market_price and self._can_limit_order_fill(order, market_price):
                # 可以成交
                fill_price = self._calculate_limit_fill_price(order, market_price)
                fill = self._create_fill_event(order, order_record, fill_price, order.quantity)
                fills.append(fill)
                completed_orders.append(order_id)
                print(f"✅ [回测] 挂单成交: {order.symbol} @ {fill_price:.4f}")

        # 移除已成交的挂单
        for order_id in completed_orders:
            del self.pending_orders[order_id]

        return fills


class LiveHandler(ExecutionHandler):
    """实盘执行处理器"""

    def __init__(self, broker_config: Dict, max_retry_count: int = 3):
        super().__init__()
        self.broker_config = broker_config
        self.max_retry_count = max_retry_count
        self.connection_status = False
        self.pending_orders: Dict[str, OrderEvent] = {}

        # 实盘手续费通常更高
        self.commission_model = PercentageCommissionModel(
            commission_rate=0.0015, min_commission=10.0
        )

    def update_market_data(self, event) -> None:
        """实盘不需要主动更新市场数据"""
        pass

    async def execute_order_internal(self, order: OrderEvent, order_record) -> Optional[FillEvent]:
        """实盘执行逻辑"""
        print(f"📡 [实盘] 执行订单: {order.symbol} {order.side} {order.quantity}")

        # 预检查
        if not self._pre_execution_check(order):
            return None

        # 提交到券商
        broker_order_id = await self._submit_to_broker(order)

        if broker_order_id:
            print(f"✅ [实盘] 订单已提交: {broker_order_id}")
            self.pending_orders[order_record.order_id] = order
            # 实盘成交通过异步监控处理，这里不直接返回FillEvent
            return None
        else:
            print(f"❌ [实盘] 订单提交失败")
            return None

    def _pre_execution_check(self, order: OrderEvent) -> bool:
        """实盘执行前检查"""
        if not self.connection_status:
            print("⚠️ [实盘] 券商连接断开")
            return False
        if order.quantity <= 0:
            print(f"⚠️ [实盘] 订单数量无效: {order.quantity}")
            return False
        return True

    async def _submit_to_broker(self, order: OrderEvent) -> Optional[str]:
        """提交订单到券商"""
        # TODO: 实现真实的券商API调用
        import uuid
        return f"BRK_{uuid.uuid4().hex[:8]}"

    def configure_strategies(self,
                           max_order_value: float = None,
                           split_threshold: float = None):
        """配置实盘策略参数"""
        if max_order_value:
            self.max_order_value = max_order_value
        if split_threshold:
            self.order_split_threshold = split_threshold

        print(f"⚙️ [实盘] 策略配置更新完成")
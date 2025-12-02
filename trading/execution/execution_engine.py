#!/usr/bin/env python3
"""
执行引擎 - 直接继承模式，分层清晰
"""

from typing import Dict, Optional, List
import asyncio
from events import event_bus
from events import OrderEvent, FillEvent, KlineEvent, OrderApprovedEvent
from .interfaces import IExecutionEngine
from .order_manager import OrderManager, OrderStatus
from .execution_handlers import ExecutionHandler, BacktestHandler, LiveHandler


class ExecutionEngine(IExecutionEngine):
    """
    执行引擎抽象基类

    职责:
    - 管理订单生命周期
    - 处理事件订阅和分发
    - 协调Handler执行订单
    - 提供统一的执行接口
    """

    def __init__(self, handler: ExecutionHandler):
        """
        初始化执行引擎

        Args:
            handler: 执行处理器
        """
        self.handler = handler
        self.order_manager = OrderManager()

        # 订阅事件
        event_bus.subscribe(OrderApprovedEvent, self)

        # 根据Handler类型决定是否订阅市场数据
        if isinstance(handler, BacktestHandler):
            event_bus.subscribe(KlineEvent, self)

        print(f"🚀 执行引擎初始化: {self.__class__.__name__}")

    def can_handle(self, event):
        """检查是否能处理该事件"""
        return isinstance(event, OrderApprovedEvent) or isinstance(event, KlineEvent)

    async def handle(self, event):
        """处理事件"""
        if isinstance(event, OrderApprovedEvent):
            await self.execute_order(event.original_order)
        elif isinstance(event, KlineEvent):
            # 只有回测Handler需要更新市场数据
            if isinstance(self.handler, BacktestHandler):
                self.handler.update_market_data(event)

    async def execute_order(self, order: OrderEvent) -> None:
        """
        统一执行订单接口

        流程:
        1. 创建订单记录 (统一)
        2. 更新订单状态 (统一)
        3. 调用Handler执行 (差异化)
        4. 处理执行结果 (统一)
        """
        symbol = order.symbol
        side = order.side
        quantity = order.quantity

        print(f"📋 [{self.__class__.__name__}] 接收订单: {symbol} {side} {quantity}")

        # 1. 创建订单记录 (统一逻辑)
        order_record = self.order_manager.create_order_record(order)

        # 2. 更新状态为已提交 (统一逻辑)
        self.order_manager.update_order_status(order_record.order_id, OrderStatus.SUBMITTED)

        try:
            # 3. 调用Handler执行订单 (差异化逻辑)
            fill = await self.handler.execute_order_internal(order, order_record)

            # 4. 处理执行结果 (统一逻辑)
            if fill:
                # 处理成交
                self.order_manager.process_fill(order_record.order_id, fill)

                # 发布成交事件
                await event_bus.publish(fill)

                print(f"✅ [{self.__class__.__name__}] 订单完成: {order_record.order_id}")
            else:
                # 执行失败或异步处理中
                if isinstance(self.handler, BacktestHandler):
                    # 回测模式下，None表示执行失败
                    self.order_manager.update_order_status(order_record.order_id, OrderStatus.REJECTED)
                    print(f"❌ [{self.__class__.__name__}] 订单被拒绝: {order_record.order_id}")
                else:
                    # 实盘模式下，None表示已提交到券商，等待异步回报
                    print(f"⏳ [{self.__class__.__name__}] 订单已提交，等待回报: {order_record.order_id}")

        except Exception as e:
            # 统一的异常处理
            error_msg = f"订单执行异常: {str(e)}"
            print(f"❌ [{self.__class__.__name__}] {error_msg}")

            # 发布错误事件
            from events import ErrorEvent
            error_event = ErrorEvent(
                error_type='execution_error',
                message=error_msg,
                source_event=order,
                severity='error'
            )
            await event_bus.publish(error_event)

            # 标记订单失败
            self.order_manager.update_order_status(order_record.order_id, OrderStatus.REJECTED)

    def get_order_manager(self) -> OrderManager:
        """获取订单管理器"""
        return self.order_manager

    def set_commission_model(self, model):
        """设置手续费模型"""
        self.handler.set_commission_model(model)

    def get_handler(self) -> ExecutionHandler:
        """获取当前Handler (用于调试或高级配置)"""
        return self.handler


class BacktestExecutionEngine(ExecutionEngine):
    """
    回测执行引擎

    特点:
    - 基于历史数据模拟执行
    - 立即成交模式
    - 内置滑点和手续费模型
    """

    def __init__(self, **config):
        """
        初始化回测执行引擎

        Args:
            **config: 配置参数
        """
        handler = BacktestHandler()
        super().__init__(handler)

        # 应用配置
        if config:
            self._apply_config(**config)

    def _apply_config(self, **config):
        """应用回测配置"""
        if hasattr(self.handler, 'configure_for_backtest'):
            self.handler.configure_for_backtest(**config)

    def set_market_impact(self, impact_bps: float):
        """设置交易冲击（基点）"""
        if hasattr(self.handler, 'set_market_impact'):
            self.handler.set_market_impact(impact_bps)


class LiveExecutionEngine(ExecutionEngine):
    """
    实盘执行引擎抽象基类

    特点:
    - 连接真实市场API
    - 异步订单监控
    - 智能订单路由
    - 真实资金风险控制
    """

    def __init__(self, handler: ExecutionHandler):
        """
        初始化实盘执行引擎

        Args:
            handler: 实盘执行处理器
        """
        super().__init__(handler)

    def _apply_live_config(self, **config):
        """应用实盘通用配置"""
        if hasattr(self.handler, 'configure_strategies'):
            self.handler.configure_strategies(**config)


class CCXTExecutionEngine(LiveExecutionEngine):
    """
    CCXT执行引擎 - 继承实盘引擎

    特点:
    - 支持150+交易所
    - 统一API接口
    - 沙盒模式支持
    - 真实交易执行
    """

    def __init__(self, exchange_id: str, api_config: Dict, sandbox: bool = True, **config):
        """
        初始化CCXT执行引擎

        Args:
            exchange_id: 交易所ID (如 'binance', 'okx')
            api_config: API配置 {'apiKey': '', 'secret': '', 'passphrase': ''}
            sandbox: 是否使用沙盒模式，默认True
            **config: 其他配置参数
        """
        # 导入CCXTHandler
        from .ccxt_handler import CCXTHandler

        # 创建CCXTHandler实例
        handler = CCXTHandler(
            exchange_id=exchange_id,
            api_config=api_config,
            sandbox=sandbox,
            **config
        )

        super().__init__(handler)

        self.exchange_id = exchange_id
        self.api_config = api_config
        self.sandbox = sandbox

        # 应用配置
        if config:
            self._apply_live_config(**config)

        print(f"🚀 CCXT执行引擎初始化完成: {exchange_id} (沙盒: {sandbox})")

    def get_account_balance(self) -> Optional[Dict]:
        """获取账户余额"""
        if hasattr(self.handler, 'get_account_balance'):
            return self.handler.get_account_balance()
        return None

    def get_positions(self) -> Optional[List]:
        """获取持仓信息"""
        if hasattr(self.handler, 'get_positions'):
            return self.handler.get_positions()
        return None

    async def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        if hasattr(self.handler, 'cancel_order'):
            return await self.handler.cancel_order(order_id)
        return False

    async def check_order_status(self, order_id: str) -> Optional[Dict]:
        """检查订单状态"""
        if hasattr(self.handler, 'check_order_status'):
            return await self.handler.check_order_status(order_id)
        return None

    def get_exchange_info(self) -> Dict:
        """获取交易所信息"""
        if hasattr(self.handler, 'get_exchange_info'):
            return self.handler.get_exchange_info()
        return {}



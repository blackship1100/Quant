#!/usr/bin/env python3
"""
CCXT执行处理器 - 统一交易所下单接口
"""

from typing import Dict, Optional, List, Any
import asyncio
import uuid
from datetime import datetime
from events import OrderEvent, FillEvent
from .execution_handlers import ExecutionHandler
from .commission_models import PercentageCommissionModel
from ..brokers.ccxt import CCXTBroker


class CCXTHandler(ExecutionHandler):
    """
    CCXT执行处理器

    功能：
    - 统一交易所下单接口
    - 订单状态监控
    - 成交回报处理
    - 资产余额查询
    - 支持沙盒模式测试
    """

    def __init__(self,
                 broker: CCXTBroker,
                 max_retry: int = 3):
        """
        初始化CCXT执行处理器

        Args:
            broker: CCXT券商实例
            max_retry: 最大重试次数
        """
        super().__init__()
        self.broker = broker
        self.max_retry = max_retry

        # 订单缓存
        self.pending_orders: Dict[str, Dict] = {}

        # CCXT交易所通常手续费较低
        self.commission_model = PercentageCommissionModel(
            commission_rate=0.001,  # 0.1%
            min_commission=0.0
        )

    async def _ensure_connected(self) -> bool:
        """确保券商已连接"""
        if not self.broker.is_connected():
            return await self.broker.connect()
        return True

    async def execute_order_internal(self, order: OrderEvent, order_record) -> Optional[FillEvent]:
        """
        执行订单的核心逻辑

        Args:
            order: 订单事件
            order_record: 订单记录

        Returns:
            FillEvent或None（异步处理中）
        """
        print(f"📡 [CCXT-{self.broker.exchange_id}] 执行订单: {order.symbol} {order.side} {order.quantity}")

        # 确保券商已连接
        if not await self._ensure_connected():
            print(f"❌ 券商连接失败")
            return None

        # 预检查
        if not self._pre_execution_check(order):
            return None

        try:
            # 准备期货订单参数
            extra_params = {}
            if hasattr(order, 'pos_side') and order.pos_side:
                extra_params['posSide'] = order.pos_side
                extra_params['tdMode'] = 'cross'  # 全仓模式
                print(f"🎯 [CCXT] 期货订单参数: posSide={order.pos_side}")

            # 使用券商提交订单
            broker_order_id = await self.broker.create_order(
                symbol=order.symbol,
                side=order.side,
                quantity=float(order.quantity),
                order_type=order.order_type,
                price=float(order.price) if order.price else None,
                extra_params=extra_params if extra_params else None
            )

            if broker_order_id:
                print(f"✅ [CCXT] 订单已提交: {broker_order_id}")

                # 缓存订单信息
                self.pending_orders[order_record.order_id] = {
                    'broker_order_id': broker_order_id,
                    'original_order': order,
                    'submit_time': datetime.now()
                }

                # 对于市价单，稍微等待一下再查询状态
                if order.order_type == 'market':
                    import asyncio
                    await asyncio.sleep(0.5)  # 等待0.5秒

                # 查询订单状态（可选，对于市价单可能很快成交）
                ccxt_order = await self.broker.get_order_status(broker_order_id.get('id'), order.symbol)

                # 检查是否立即成交
                if ccxt_order and ccxt_order.get('status') == 'closed':
                    return self._create_fill_from_ccxt_order(ccxt_order, order, order_record)

                # 如果查询失败或订单还在处理中，返回None
                # 实盘交易通常依赖WebSocket推送成交回报
                return None

            else:
                print(f"❌ [CCXT] 订单提交失败")
                return None

        except Exception as e:
            print(f"❌ [CCXT] 执行订单异常: {e}")
            return None

    def update_market_data(self, event) -> None:
        """实时模式不需要主动更新市场数据"""
        pass


    def _pre_execution_check(self, order: OrderEvent) -> bool:
        """执行前检查"""
        # 检查数量
        if order.quantity <= 0:
            print(f"⚠️ [CCXT] 订单数量无效: {order.quantity}")
            return False

        # 使用broker验证交易对
        if not self.broker.validate_symbol(order.symbol):
            print(f"⚠️ [CCXT] 不支持的交易对: {order.symbol}")
            return False

        return True

    def _create_fill_from_ccxt_order(self, ccxt_order: Dict,
                                   original_order: OrderEvent,
                                   order_record) -> FillEvent:
        """从CCXT订单创建成交事件"""
        # 计算平均成交价格
        filled_amount = float(ccxt_order.get('filled', 0))
        cost = float(ccxt_order.get('cost', 0))

        if filled_amount > 0:
            avg_price = cost / filled_amount
        else:
            avg_price = float(ccxt_order.get('price', 0))

        # 计算手续费
        ccxt_fee = ccxt_order.get('fee', {})
        if ccxt_fee and ccxt_fee.get('cost'):
            commission = float(ccxt_fee['cost'])
        else:
            # 使用内置模型计算
            commission = self.commission_model.calculate_commission(
                original_order.symbol, filled_amount, avg_price
            )

        # 创建成交事件
        fill = FillEvent(
            symbol=original_order.symbol,
            side=original_order.side,
            quantity=filled_amount,
            fill_price=avg_price,
            commission=commission,
            order_id=order_record.order_id,
            strategy_id=getattr(original_order, 'strategy_id', None),
            broker_order_id=ccxt_order.get('id'),
            fill_time=datetime.now(),
            pos_side=getattr(original_order, 'pos_side', None),  # 传递持仓方向
            extra_data={
                'exchange': self.broker.exchange_id,
                'ccxt_order': ccxt_order
            }
        )

        return fill

    async def check_order_status(self, order_id: str) -> Optional[Dict]:
        """检查订单状态"""
        if order_id not in self.pending_orders:
            return None

        try:
            cached_order = self.pending_orders[order_id]
            broker_order_id = cached_order['broker_order_id']
            symbol = cached_order['original_order'].symbol

            # 查询订单状态
            updated_order = await self.broker.get_order_status(broker_order_id, symbol)

            return updated_order

        except Exception as e:
            print(f"❌ 查询订单状态失败: {e}")
            return None

    async def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        try:
            if order_id not in self.pending_orders:
                print(f"⚠️ 订单 {order_id} 不在待撤销列表中，可能已成交或已撤销")
                return False

            cached_order = self.pending_orders[order_id]
            broker_order_id = cached_order['broker_order_id']
            symbol = cached_order['original_order'].symbol

            print(f"🎯 [CCXT] 撤销订单: {broker_order_id} ({symbol})")

            # 取消订单
            result = await self.broker.cancel_order(broker_order_id, symbol)

            if result:
                # 从缓存中移除
                del self.pending_orders[order_id]
                print(f"✅ [CCXT] 订单撤销成功: {broker_order_id}")
            else:
                print(f"❌ [CCXT] 订单撤销失败: {broker_order_id}")

            return result

        except Exception as e:
            print(f"❌ [CCXT] 撤销订单异常: {e}")
            return False

    async def get_account_balance(self) -> Optional[Dict]:
        """获取账户余额"""
        try:
            balance = await self.broker.get_account_balance()
            return balance
        except Exception as e:
            print(f"❌ 获取余额失败: {e}")
            return None

    async def get_positions(self) -> Optional[List[Dict]]:
        """获取持仓信息"""
        try:
            positions = await self.broker.get_positions()
            return positions
        except Exception as e:
            print(f"❌ 获取持仓失败: {e}")
            return None

    def get_exchange_info(self) -> Dict[str, Any]:
        """获取交易所信息"""
        return {
            'id': self.broker.exchange_id,
            'name': f"CCXT-{self.broker.exchange_id}",
            'sandbox': self.broker.sandbox,
            'connected': self.broker.is_connected(),
        }

    def configure_for_live(self, **config):
        """配置实盘参数"""
        if config.get('commission_rate'):
            self.commission_model.commission_rate = config['commission_rate']

        if config.get('min_commission'):
            self.commission_model.min_commission = config['min_commission']

        print(f"⚙️ [CCXT-{self.broker.exchange_id}] 实盘配置更新完成")
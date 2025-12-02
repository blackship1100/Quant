#!/usr/bin/env python3
"""
券商接口抽象基类 (Base Broker Interface)

定义统一的交易接口，支持不同类型的券商和交易所
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from decimal import Decimal


class BaseBroker(ABC):
    """券商接口抽象基类"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connected = False

    @abstractmethod
    async def connect(self) -> bool:
        """连接到券商"""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """断开连接"""
        pass

    # ==================== 账户管理 ====================

    @abstractmethod
    async def get_account_balance(self) -> Dict[str, Any]:
        """
        获取账户余额

        Returns:
            Dict: 余额信息
            {
                'free': {'USDT': 1000.0, 'BTC': 0.1},
                'used': {'USDT': 100.0, 'BTC': 0.0},
                'total': {'USDT': 1100.0, 'BTC': 0.1}
            }
        """
        pass

    @abstractmethod
    async def get_positions(self) -> List[Dict[str, Any]]:
        """
        获取持仓信息

        Returns:
            List[Dict]: 持仓列表
            [
                {
                    'symbol': 'BTC/USDT',
                    'size': 0.1,
                    'side': 'long',
                    'unrealizedPnl': 50.0,
                    'percentage': 0.05
                }
            ]
        """
        pass

    # ==================== 订单管理 ====================

    @abstractmethod
    async def create_order(self,
                          symbol: str,
                          side: str,
                          amount: float,
                          order_type: str = 'market',
                          price: Optional[float] = None,
                          **kwargs) -> str:
        """
        创建订单

        Args:
            symbol: 交易对 (e.g., 'BTC/USDT', 'AAPL')
            side: 买卖方向 ('buy' or 'sell')
            amount: 数量
            order_type: 订单类型 ('market', 'limit')
            price: 价格 (限价单必需)
            **kwargs: 其他参数

        Returns:
            str: 订单ID
        """
        pass

    @abstractmethod
    async def cancel_order(self, order_id: str, symbol: str) -> bool:
        """
        取消订单

        Args:
            order_id: 订单ID
            symbol: 交易对

        Returns:
            bool: 是否成功取消
        """
        pass

    @abstractmethod
    async def get_order_status(self, order_id: str, symbol: str) -> Dict[str, Any]:
        """
        查询订单状态

        Args:
            order_id: 订单ID
            symbol: 交易对

        Returns:
            Dict: 订单信息
            {
                'id': 'order_123',
                'symbol': 'BTC/USDT',
                'side': 'buy',
                'amount': 0.1,
                'price': 50000.0,
                'status': 'filled',  # open, filled, canceled
                'filled': 0.1,
                'remaining': 0.0,
                'trades': [...]
            }
        """
        pass

    @abstractmethod
    async def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取未成交订单

        Args:
            symbol: 交易对 (可选，为None时返回所有)

        Returns:
            List[Dict]: 订单列表
        """
        pass

    # ==================== 市场数据 (私有接口) ====================

    @abstractmethod
    async def get_ticker(self, symbol: str) -> Dict[str, Any]:
        """
        获取实时价格 (私有接口，可能有更高频率限制)

        Args:
            symbol: 交易对

        Returns:
            Dict: 价格信息
        """
        pass

    # ==================== 工具方法 ====================

    @abstractmethod
    def is_connected(self) -> bool:
        """检查连接状态"""
        pass

    @abstractmethod
    def get_trading_fees(self, symbol: str) -> Dict[str, float]:
        """
        获取交易手续费

        Returns:
            Dict: {'maker': 0.001, 'taker': 0.001}
        """
        pass

    @abstractmethod
    def get_minimum_order_size(self, symbol: str) -> float:
        """获取最小订单数量"""
        pass

    def validate_symbol(self, symbol: str) -> bool:
        """验证交易对格式 (子类可重写)"""
        return len(symbol.split('/')) == 2 or len(symbol.split('-')) == 2

    def validate_order_params(self, symbol: str, side: str, amount: float,
                             order_type: str, price: Optional[float] = None) -> bool:
        """验证订单参数 (子类可重写)"""
        if not self.validate_symbol(symbol):
            return False
        if side not in ['buy', 'sell']:
            return False
        if amount <= 0:
            return False
        if order_type == 'limit' and price is None:
            return False
        return True
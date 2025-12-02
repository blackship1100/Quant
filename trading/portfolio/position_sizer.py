#!/usr/bin/env python3
"""
头寸计算器 - 根据信号强度和风险参数计算具体交易数量
"""

from typing import Dict, Optional
from abc import ABC, abstractmethod
from enum import Enum


class SizingMethod(Enum):
    """头寸计算方法"""
    AMOUNT = "amount"  # 金额模式
    SHARES = "shares"  # 股数模式
    PERCENTAGE = "percentage"      # 百分比
    VOLATILITY = "volatility"      # 波动率调整
    KELLY = "kelly"                # 凯利公式


# 交易模式常量已删除：交易模式限制移至策略层


class IPositionSizer(ABC):
    """头寸计算抽象接口"""
    
    @abstractmethod
    def calculate_size(self, symbol: str, signal_strength: float,
                      current_price: float, available_cash: float,
                      current_position: int = 0) -> int:
        """
        计算交易数量
        
        Args:
            symbol: 股票代码
            signal_strength: 信号强度 (-1.0 到 1.0)
            current_price: 当前价格
            available_cash: 可用现金
            current_position: 当前持仓
            
        Returns:
            建议交易数量 (正数买入，负数卖出)
        """
        pass


class AmountSizer(IPositionSizer):
    """金额模式头寸计算器"""

    def __init__(self, amount_per_trade: float = 50000.0):
        """
        Args:
            amount_per_trade: 每笔交易金额
        """
        self.amount_per_trade = amount_per_trade

    def calculate_size(self, symbol: str, signal_strength: float,
                      current_price: float, available_cash: float,
                      current_position: int = 0, **kwargs) -> float:
        """根据固定金额计算交易数量"""
        print(f"🔍 [AmountSizer] 调试信息:")
        print(f"   信号强度: {signal_strength}")
        print(f"   当前价格: ${current_price}")
        print(f"   可用资金: ${available_cash}")
        print(f"   当前持仓: {current_position}")
        print(f"   每笔交易金额: ${self.amount_per_trade}")

        if abs(signal_strength) < 0.1:  # 信号太弱
            print(f"   🚫 信号太弱，跳过交易")
            return 0

        max_amount = min(self.amount_per_trade, available_cash * 0.95)
        base_shares = max_amount / current_price  # 保持为浮点数，支持小数交易

        print(f"   最大金额: ${max_amount}")
        print(f"   基础数量: {base_shares}")

        # 根据信号强度调整
        target_shares = base_shares * abs(signal_strength)

        print(f"   目标数量: {target_shares}")

        if signal_strength > 0:  # 买入信号
            result = max(0.0, target_shares)
            print(f"   💰 买入结果: {result}")
            return result
        else:  # 卖出信号（做空）
            # 期货交易可以从0开始做空
            result = -target_shares
            print(f"   💸 卖出结果: {result}")
            return result


class SharesSizer(IPositionSizer):
    """股数模式头寸计算器"""

    def __init__(self, shares_per_trade: int = 1000):
        """
        Args:
            shares_per_trade: 每笔交易股数
        """
        self.shares_per_trade = shares_per_trade

    def calculate_size(self, symbol: str, signal_strength: float,
                      current_price: float, available_cash: float,
                      current_position: int = 0, **kwargs) -> int:
        """根据固定股数计算交易数量"""
        if abs(signal_strength) < 0.1:
            return 0
        
        # 检查资金是否充足
        required_cash = self.shares_per_trade * current_price
        if required_cash > available_cash:
            max_shares = int(available_cash * 0.95 / current_price)
        else:
            max_shares = self.shares_per_trade
        
        # 根据信号强度调整
        target_shares = int(max_shares * abs(signal_strength))
        
        # 返回基础交易数量，不做多空限制（由PositionSizer处理）
        if signal_strength > 0:  # 买入信号
            return target_shares
        else:  # 卖出信号
            return -target_shares


class PercentageSizer(IPositionSizer):
    """百分比头寸计算器"""
    
    def __init__(self, max_position_pct: float = 0.05,
                 cash_usage_pct: float = 0.95):
        """
        Args:
            max_position_pct: 单股票最大持仓比例
            cash_usage_pct: 现金使用比例
        """
        self.max_position_pct = max_position_pct
        self.cash_usage_pct = cash_usage_pct
    
    def calculate_size(self, symbol: str, signal_strength: float,
                      current_price: float, available_cash: float,
                      current_position: int = 0, total_portfolio_value: float = None,
                      market_volume: float = None) -> int:
        """
        根据百分比计算交易数量，同时考虑流动性约束
        
        Args:
            symbol: 股票代码
            signal_strength: 信号强度
            current_price: 当前价格
            available_cash: 可用现金
            current_position: 当前持仓
            total_portfolio_value: 总资产价值
            market_volume: 市场成交量（新增）
        """
        if abs(signal_strength) < 0.1:
            return 0
        
        # 估算总资产价值
        if total_portfolio_value is None:
            total_portfolio_value = available_cash / self.cash_usage_pct
        
        if signal_strength > 0:  # 买入信号
            # 1. 资金约束
            max_by_capital = int(available_cash * self.cash_usage_pct / current_price)
            
            # 2. 仓位约束
            max_position_value = total_portfolio_value * self.max_position_pct
            max_by_position = int(max_position_value / current_price) - current_position
            
            # 3. 流动性约束（10%）
            # 使用向下取整，确保不超过10%
            if market_volume and market_volume > 0:
                max_by_liquidity = max(1, int(market_volume * 0.1))  # 至少允许1股
            else:
                max_by_liquidity = 0  # 无成交量时不能买入
            
            # 4. 取最小值
            max_quantity = min(max_by_capital, max_by_position, max_by_liquidity)
            
            # 5. 根据信号强度调整
            target_quantity = int(max(0, max_quantity * abs(signal_strength)))
            
            # 打印调试信息
            if market_volume and target_quantity > 0:
                if max_by_liquidity < min(max_by_capital, max_by_position):
                    print(f"📊 {symbol} 订单量受流动性限制: {target_quantity} (成交量{market_volume:.0f}的10%)")
                    
            return target_quantity
            
        else:  # 卖出信号（做空）
            # 对于期货交易，可以从0开始做空
            # 计算最大做空数量（基于资金和流动性）

            # 1. 基于每笔交易金额的最大数量
            max_by_capital = self.amount_per_trade / current_price if current_price > 0 else 0

            # 2. 流动性约束（10%）
            if market_volume and market_volume > 0:
                max_by_liquidity = max(1, market_volume * 0.1)
            else:
                max_by_liquidity = 0  # 无成交量时不能做空

            # 3. 取最小值
            max_short = min(max_by_capital, max_by_liquidity)

            # 4. 根据信号强度调整
            target_quantity = max_short * abs(signal_strength)

            print(f"🔍 [AmountSizer] 做空计算: 资金限制={max_by_capital}, 流动性限制={max_by_liquidity}, 目标={target_quantity:.6f}")

            return -target_quantity if target_quantity > 0 else 0


class VolatilitySizer(IPositionSizer):
    """波动率调整头寸计算器"""

    def __init__(self, target_volatility: float = 0.15,
                 base_amount: float = 50000.0):
        """
        Args:
            target_volatility: 目标波动率
            base_amount: 基础投资金额
        """
        self.target_volatility = target_volatility
        self.base_amount = base_amount
        self.volatility_cache: Dict[str, float] = {}

    def set_volatility(self, symbol: str, volatility: float) -> None:
        """设置股票的历史波动率"""
        self.volatility_cache[symbol] = volatility

    def calculate_size(self, symbol: str, signal_strength: float,
                      current_price: float, available_cash: float,
                      current_position: int = 0, **kwargs) -> int:
        """根据波动率调整计算交易数量"""
        if abs(signal_strength) < 0.1:
            return 0
        
        # 获取历史波动率
        volatility = self.volatility_cache.get(symbol, 0.20)  # 默认20%波动率
        
        # 波动率调整
        volatility_multiplier = self.target_volatility / volatility
        adjusted_amount = self.base_amount * volatility_multiplier
        
        # 限制在可用现金范围内
        max_amount = min(adjusted_amount, available_cash * 0.95)
        base_shares = int(max_amount / current_price)
        
        # 根据信号强度调整
        target_shares = int(base_shares * abs(signal_strength))
        
        # 返回基础交易数量，不做多空限制（由PositionSizer处理）
        if signal_strength > 0:  # 买入信号
            return target_shares
        else:  # 卖出信号
            return -target_shares


class PositionSizer:
    """
    统一头寸计算器
    
    支持多种头寸计算方法的统一接口
    """
    
    def __init__(self, method: SizingMethod = SizingMethod.AMOUNT,
                 **kwargs):
        """
        初始化头寸计算器

        Args:
            method: 计算方法
            **kwargs: 对应方法的参数
        """
        self.method = method
        
        if method == SizingMethod.AMOUNT:
            self.sizer = AmountSizer(**kwargs)
        elif method == SizingMethod.SHARES:
            self.sizer = SharesSizer(**kwargs)
        elif method == SizingMethod.PERCENTAGE:
            self.sizer = PercentageSizer(**kwargs)
        elif method == SizingMethod.VOLATILITY:
            self.sizer = VolatilitySizer(**kwargs)
        else:
            raise ValueError(f"Unsupported sizing method: {method}")
    
    def calculate_position_size(self, symbol: str, signal_strength: float,
                               current_price: float, available_cash: float,
                               current_position: int = 0, **kwargs) -> int:
        """
        计算建议的交易数量

        Returns:
            交易数量 (正数买入，负数卖出，0不交易)
        """
        # 先计算基础交易数量
        base_quantity = self.sizer.calculate_size(
            symbol=symbol,
            signal_strength=signal_strength,
            current_price=current_price,
            available_cash=available_cash,
            current_position=current_position,
            **kwargs
        )

        # 直接返回基础数量，不再做交易模式限制
        return base_quantity
    
    # 已删除：不再在PositionSizer层做交易模式限制
    # 交易模式限制移至策略层实现

    def set_method(self, method: SizingMethod, **kwargs) -> None:
        """切换计算方法"""
        self.__init__(method, **kwargs)
    
    def set_volatility(self, symbol: str, volatility: float) -> None:
        """设置股票波动率（仅用于波动率调整方法）"""
        if hasattr(self.sizer, 'set_volatility'):
            self.sizer.set_volatility(symbol, volatility)
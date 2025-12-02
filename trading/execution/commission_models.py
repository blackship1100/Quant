#!/usr/bin/env python3
"""
成本模型 - 手续费和交易成本计算
"""

from abc import ABC, abstractmethod


class ICommissionModel(ABC):
    """手续费模型接口"""
    
    @abstractmethod
    def calculate_commission(self, symbol: str, quantity: int, price: float, **kwargs) -> float:
        """
        计算手续费
        
        Args:
            symbol: 交易品种
            quantity: 交易数量
            price: 交易价格
            **kwargs: 额外参数
            
        Returns:
            手续费金额
        """
        pass


class PercentageCommissionModel(ICommissionModel):
    """百分比手续费模型"""
    
    def __init__(self, commission_rate: float = 0.001, min_commission: float = 5.0):
        """
        初始化百分比手续费模型
        
        Args:
            commission_rate: 手续费率（如0.001表示0.1%）
            min_commission: 最低手续费
        """
        self.commission_rate = commission_rate
        self.min_commission = min_commission
    
    def calculate_commission(self, symbol: str, quantity: int, price: float, **kwargs) -> float:
        """计算百分比手续费"""
        commission = quantity * price * self.commission_rate
        return max(commission, self.min_commission)


class TieredCommissionModel(ICommissionModel):
    """阶梯手续费模型 - 根据交易金额使用不同费率"""
    
    def __init__(self, tiers: list = None, min_commission: float = 5.0):
        """
        初始化阶梯手续费模型
        
        Args:
            tiers: 阶梯费率列表 [(threshold, rate), ...]
            min_commission: 最低手续费
        """
        self.tiers = tiers or [
            (0, 0.001),      # 0-无限：0.1%
            (100000, 0.0008), # 10万以上：0.08%
            (1000000, 0.0005) # 100万以上：0.05%
        ]
        self.min_commission = min_commission
        # 按阈值降序排列
        self.tiers = sorted(self.tiers, key=lambda x: x[0], reverse=True)
    
    def calculate_commission(self, symbol: str, quantity: int, price: float, **kwargs) -> float:
        """计算阶梯手续费"""
        trade_value = quantity * price
        
        # 找到适用的费率
        rate = self.tiers[-1][1]  # 默认最低阶梯费率
        for threshold, tier_rate in self.tiers:
            if trade_value >= threshold:
                rate = tier_rate
                break
        
        commission = trade_value * rate
        return max(commission, self.min_commission)
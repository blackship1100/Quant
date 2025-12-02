#!/usr/bin/env python3
"""
因子抽象接口定义
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from events.base import EventHandler
from events import KlineEvent


class IFactor(ABC):
    """
    因子抽象接口 - 纯抽象，定义因子应该有的能力
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """因子名称"""
        pass
    
    @abstractmethod
    def calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        计算因子值
        
        Args:
            symbol: 股票代码
            market_data: 市场数据事件
            
        Returns:
            因子值，无法计算时返回None
        """
        pass
    
    @abstractmethod
    def is_ready(self, symbol: str) -> bool:
        """检查是否有足够数据进行计算"""
        pass
    
    @abstractmethod
    def reset(self, symbol: str = None) -> None:
        """重置因子状态"""
        pass


class IFactorEngine(EventHandler):
    """
    因子引擎抽象接口 - 管理所有因子的计算
    """
    
    @abstractmethod
    def register_factor(self, factor: IFactor, resolution: str) -> None:
        """注册因子"""
        pass
    
    @abstractmethod
    def unregister_factor(self, factor_name: str) -> None:
        """注销因子"""
        pass
    
    @abstractmethod
    def get_factor_value(self, factor_name: str, symbol: str) -> Optional[float]:
        """获取因子值"""
        pass
    
    @abstractmethod
    def get_all_factors(self, symbol: str) -> Dict[str, float]:
        """获取某股票的所有因子值"""
        pass
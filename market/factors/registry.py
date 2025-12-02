#!/usr/bin/env python3
"""
因子注册器 - 统一管理因子的创建和注册
"""

from typing import Dict, Type, Any, Optional
from .base import BaseFactor
from .interfaces import IFactor


class FactorRegistry:
    """
    因子注册器 - 工厂模式管理因子创建
    
    设计原则：
    1. 禁止直接实例化因子，必须通过注册器
    2. 支持因子类型注册和参数化创建
    3. 统一生命周期管理
    """
    
    def __init__(self):
        self._factor_classes: Dict[str, Type[IFactor]] = {}
        self._instances: Dict[str, IFactor] = {}
    
    def register_factor_class(self, name: str, factor_class: Type[IFactor]) -> None:
        """
        注册因子类型
        
        Args:
            name: 因子类型名称，如 'sma', 'rsi'
            factor_class: 因子类
        """
        if not issubclass(factor_class, IFactor):
            raise ValueError(f"因子类必须继承自IFactor: {factor_class}")
        
        self._factor_classes[name.lower()] = factor_class
        print(f"📊 注册因子类型: {name}")
    
    def create_factor(self, factor_type: str, name: Optional[str] = None, **params) -> IFactor:
        """
        创建因子实例
        
        Args:
            factor_type: 因子类型，如 'sma', 'rsi'
            name: 因子实例名称，如 'sma_20'，默认自动生成
            **params: 因子参数
            
        Returns:
            因子实例
        """
        factor_type = factor_type.lower()
        
        if factor_type not in self._factor_classes:
            available = list(self._factor_classes.keys())
            raise ValueError(f"未知因子类型: {factor_type}，可用类型: {available}")
        
        # 自动生成名称
        if name is None:
            name = self._generate_factor_name(factor_type, **params)
        
        # 检查是否已存在
        if name in self._instances:
            return self._instances[name]
        
        # 创建实例
        factor_class = self._factor_classes[factor_type]
        instance = factor_class(name=name, **params)
        
        # 注册实例
        self._instances[name] = instance
        print(f"📈 创建因子实例: {name}")
        
        return instance
    
    def get_factor(self, name: str) -> Optional[IFactor]:
        """获取因子实例"""
        return self._instances.get(name)
    
    def list_factor_types(self) -> list[str]:
        """列出所有已注册的因子类型"""
        return list(self._factor_classes.keys())
    
    def list_factor_instances(self) -> list[str]:
        """列出所有因子实例"""
        return list(self._instances.keys())
    
    def _generate_factor_name(self, factor_type: str, **params) -> str:
        """自动生成因子名称"""
        if 'period' in params:
            return f"{factor_type}_{params['period']}"
        elif 'window' in params:
            return f"{factor_type}_{params['window']}"
        else:
            return f"{factor_type}_default"
    
    def clear(self) -> None:
        """清空所有注册"""
        self._instances.clear()
        print("🧹 清空所有因子实例")


# 全局因子注册器实例
factor_registry = FactorRegistry()

# 自动注册内置因子类型
def _register_builtin_factors():
    """自动注册内置因子"""
    try:
        # 注册现有因子库中的因子
        from .library.sma import SMAFactor
        factor_registry.register_factor_class('sma', SMAFactor)
    except ImportError:
        pass
    
    try:
        from .library.rsi import RSIFactor  
        factor_registry.register_factor_class('rsi', RSIFactor)
    except ImportError:
        pass
    
    try:
        from .library.avg_volume import AvgVolumeFactor
        factor_registry.register_factor_class('avg_volume', AvgVolumeFactor)
    except ImportError:
        pass
    
    try:
        from .library.atr import ATRFactor
        factor_registry.register_factor_class('atr', ATRFactor)
    except ImportError:
        pass


# 初始化时自动注册
_register_builtin_factors()
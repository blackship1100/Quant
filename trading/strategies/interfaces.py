#!/usr/bin/env python3
"""
策略抽象接口定义 - 完全事件驱动的解耦设计
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from events import EventHandler, FactorUpdateEvent, SignalEvent


class IStrategy(ABC):
    """
    策略抽象接口 - 事件驱动策略
    
    核心设计原则：
    1. 策略不直接持有因子，通过事件接收因子更新
    2. 策略声明需要的因子类型，由引擎负责订阅
    3. 收到因子更新后，判断是否触发信号生成
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """策略名称"""
        pass
    
    @abstractmethod
    def get_required_factors(self) -> Dict[str, Dict[str, Any]]:
        """
        声明策略需要的因子类型和参数
        
        Returns:
            因子需求字典: {
                'rsi': {'period': 14},
                'sma': {'period': 20}
            }
        """
        pass
    
    @abstractmethod
    def initialize(self) -> None:
        """策略初始化 - 设置内部状态，不创建因子"""
        pass
    
    @abstractmethod
    def on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:
        """
        处理因子更新事件 - 策略的核心逻辑
        
        Args:
            event: 因子更新事件，包含:
                - factor_type: 因子类型 (rsi/sma/macd)
                - symbol: 股票代码
                - value: 因子值
                - timestamp: 时间戳
            
        Returns:
            如果触发信号生成，返回SignalEvent；否则返回None
        """
        pass
    
    @abstractmethod
    def get_current_factors(self, symbol: str) -> Dict[str, float]:
        """
        获取指定股票的当前所有因子值
        
        Args:
            symbol: 股票代码
            
        Returns:
            因子值字典: {'rsi': 65.2, 'sma': 102.5}
        """
        pass
    
    @abstractmethod
    def has_sufficient_data(self, symbol: str) -> bool:
        """
        检查是否有足够的因子数据进行决策
        
        Args:
            symbol: 股票代码
            
        Returns:
            是否有足够数据
        """
        pass
    
    @abstractmethod
    def reset(self, symbol: str = None) -> None:
        """
        重置策略状态
        
        Args:
            symbol: 指定股票，None表示重置所有
        """
        pass


class IStrategyEngine(EventHandler):
    """
    策略引擎抽象接口 - 管理策略和因子的订阅关系
    """
    
    @abstractmethod
    def register_strategy(self, strategy: IStrategy) -> None:
        """
        注册策略
        - 自动订阅策略所需的因子类型
        - 建立FactorUpdateEvent到策略的路由
        """
        pass
    
    @abstractmethod
    def unregister_strategy(self, strategy_name: str) -> None:
        """注销策略"""
        pass
    
    @abstractmethod
    def get_strategy(self, name: str) -> Optional[IStrategy]:
        """获取策略"""
        pass
    
    @abstractmethod
    def get_strategies_by_factor(self, factor_type: str) -> List[IStrategy]:
        """
        获取需要指定因子的所有策略
        
        Args:
            factor_type: 因子类型
            
        Returns:
            策略列表
        """
        pass
    
    @abstractmethod
    def route_factor_event(self, event: FactorUpdateEvent) -> List[SignalEvent]:
        """
        路由因子事件到相关策略
        
        Args:
            event: 因子更新事件
            
        Returns:
            生成的信号事件列表
        """
        pass
    
    @abstractmethod
    def get_required_factors(self) -> Dict[str, List[str]]:
        """
        获取所有策略需要的因子类型
        
        Returns:
            因子需求映射: {'rsi': ['strategy1', 'strategy2']}
        """
        pass
    
    @abstractmethod
    def get_recent_signals(self, count: int = 10) -> List[SignalEvent]:
        """获取最近的信号"""
        pass
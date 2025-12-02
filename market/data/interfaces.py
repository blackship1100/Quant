#!/usr/bin/env python3
"""
数据系统抽象接口定义
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Iterator, Union
import polars as pl
from datetime import datetime
from .resolutions import DataResolution


class IMarketData(ABC):
    """市场数据抽象接口"""
    
    @property
    @abstractmethod
    def symbol(self) -> str:
        """股票代码"""
        pass
    
    @property
    @abstractmethod
    def timestamp(self) -> int:
        """时间戳（毫秒）"""
        pass
    
    @property
    @abstractmethod
    def price(self) -> float:
        """价格"""
        pass
    
    @property
    @abstractmethod
    def volume(self) -> int:
        """成交量"""
        pass


class IDataProvider(ABC):
    """
    数据提供商抽象接口
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """数据源名称"""
        pass
    
    @abstractmethod
    def connect(self) -> bool:
        """连接数据源"""
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """断开连接"""
        pass
    
    @abstractmethod
    def is_connected(self) -> bool:
        """检查连接状态"""
        pass
    
    @abstractmethod
    def get_data(self, 
                symbols: List[str],
                start_time: Optional[int] = None,
                end_time: Optional[int] = None,
                resolution: Union[str, DataResolution] = "1min",
                **kwargs) -> pl.DataFrame:
        """
        获取市场数据
        
        Args:
            symbols: 股票代码列表
            start_time: 开始时间戳（毫秒）
            end_time: 结束时间戳（毫秒）
            resolution: 数据分辨率，支持字符串（如"1min", "1s", "1h"）或DataResolution枚举
            **kwargs: 其他参数
            
        Returns:
            标准格式的DataFrame，包含列：
            - symbol: 股票代码
            - timestamp: 时间戳
            - price: 收盘价
            - volume: 成交量
            - open: 开盘价（可选）
            - high: 最高价（可选）
            - low: 最低价（可选）
        """
        pass
    
    @abstractmethod
    def get_symbols(self) -> List[str]:
        """获取可用的股票代码列表"""
        pass


class IDataProcessor(ABC):
    """数据处理器抽象接口"""
    
    @abstractmethod
    def process(self, data: pl.DataFrame) -> pl.DataFrame:
        """处理数据"""
        pass
    
    @abstractmethod
    def validate(self, data: pl.DataFrame) -> bool:
        """验证数据质量"""
        pass


class IDataEngine(ABC):
    """数据引擎抽象接口 - 统一数据管理"""
    
    @abstractmethod
    def register_provider(self, provider: IDataProvider) -> None:
        """注册数据提供商"""
        pass
    
    @abstractmethod
    def get_provider(self, name: str) -> Optional[IDataProvider]:
        """获取数据提供商"""
        pass
    
    @abstractmethod
    def get_data(self, 
                symbols: List[str], 
                provider_name: str = None,
                start_time: Optional[int] = None,
                end_time: Optional[int] = None,
                resolution: Union[str, DataResolution] = "1min",
                **kwargs) -> pl.DataFrame:
        """从指定提供商获取数据"""
        pass
    
    @abstractmethod
    def stream_data(self, 
                   symbols: List[str],
                   provider_name: str = None,
                   resolution: Union[str, DataResolution] = "1min",
                   **kwargs) -> Iterator[IMarketData]:
        """流式获取数据"""
        pass
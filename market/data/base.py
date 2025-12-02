#!/usr/bin/env python3
"""
数据系统基础实现类
"""

from abc import abstractmethod
from typing import List, Optional, Dict, Any, Iterator, Union
import polars as pl
from datetime import datetime

from .interfaces import IMarketData, IDataProvider, IDataProcessor
from .resolutions import DataResolution


class MarketData(IMarketData):
    """
    市场数据基础实现
    """
    
    def __init__(self, symbol: str, timestamp: int, price: float, 
                 volume: int = 0, **kwargs):
        self._symbol = symbol
        self._timestamp = timestamp
        self._price = price
        self._volume = volume
        self._extra_data = kwargs
    
    @property
    def symbol(self) -> str:
        return self._symbol
    
    @property
    def timestamp(self) -> int:
        return self._timestamp
    
    @property
    def price(self) -> float:
        return self._price
    
    @property
    def volume(self) -> int:
        return self._volume
    
    def get_extra(self, key: str, default=None):
        """获取额外数据"""
        return self._extra_data.get(key, default)
    
    def __str__(self) -> str:
        return f"MarketData({self.symbol}, {self.price}@{self.timestamp})"


class BaseDataProvider(IDataProvider):
    """
    数据提供商基础实现类
    
    提供通用功能：
    1. 连接状态管理
    2. 参数管理
    3. 错误处理框架
    """
    
    def __init__(self, name: str, **config):
        self._name = name
        self.config = config
        self._is_connected = False
        self._last_error: Optional[str] = None
    
    @property
    def name(self) -> str:
        return self._name
    
    def is_connected(self) -> bool:
        return self._is_connected
    
    def connect(self) -> bool:
        """连接数据源 - 子类重写具体连接逻辑"""
        try:
            success = self._connect()
            self._is_connected = success
            if success:
                print(f"✅ {self.name} 连接成功")
            else:
                print(f"❌ {self.name} 连接失败")
            return success
        except Exception as e:
            self._last_error = str(e)
            print(f"❌ {self.name} 连接异常: {e}")
            return False
    
    def disconnect(self) -> None:
        """断开连接"""
        if self._is_connected:
            self._disconnect()
            self._is_connected = False
            print(f"🔌 {self.name} 已断开")
    
    @abstractmethod
    def _connect(self) -> bool:
        """具体连接实现 - 子类实现"""
        pass
    
    def _disconnect(self) -> None:
        """具体断开实现 - 子类可重写"""
        pass
    
    @abstractmethod
    def get_data(self, 
                symbols: List[str],
                start_time: Optional[int] = None,
                end_time: Optional[int] = None,
                resolution: Union[str, DataResolution] = "1min",
                **kwargs) -> pl.DataFrame:
        """获取数据 - 子类实现"""
        pass
    
    @abstractmethod
    def get_symbols(self) -> List[str]:
        """获取可用股票代码 - 子类实现"""
        pass
    
    def get_last_error(self) -> Optional[str]:
        """获取最后的错误信息"""
        return self._last_error
    
    def __str__(self) -> str:
        status = "已连接" if self._is_connected else "未连接"
        return f"{self.__class__.__name__}({self.name}, {status})"


class BaseDataProcessor(IDataProcessor):
    """
    数据处理器基础实现类
    
    提供通用功能：
    1. 数据验证框架
    2. 处理流水线
    3. 错误处理
    """
    
    def __init__(self, name: str = None):
        self.name = name or self.__class__.__name__
        self._processed_count = 0
        self._error_count = 0
    
    def process(self, data: pl.DataFrame) -> pl.DataFrame:
        """
        处理数据 - 统一入口
        """
        try:
            # 验证输入数据
            if not self.validate(data):
                raise ValueError(f"{self.name}: 输入数据验证失败")
            
            # 执行处理逻辑
            result = self._process(data)
            
            # 验证输出数据
            if not self.validate(result):
                raise ValueError(f"{self.name}: 输出数据验证失败")
            
            self._processed_count += 1
            return result
            
        except Exception as e:
            self._error_count += 1
            print(f"❌ {self.name} 处理失败: {e}")
            raise
    
    @abstractmethod
    def _process(self, data: pl.DataFrame) -> pl.DataFrame:
        """具体处理逻辑 - 子类实现"""
        pass
    
    def validate(self, data: pl.DataFrame) -> bool:
        """
        数据验证 - 基础实现
        子类可重写添加更多验证逻辑
        """
        if data is None or data.is_empty():
            return False
        
        # 检查必需的列
        required_columns = self.get_required_columns()
        if required_columns:
            missing = set(required_columns) - set(data.columns)
            if missing:
                print(f"❌ {self.name}: 缺少必需列: {missing}")
                return False
        
        return True
    
    def get_required_columns(self) -> List[str]:
        """获取必需的列名 - 子类可重写"""
        return ['symbol', 'timestamp', 'price']
    
    def get_stats(self) -> Dict[str, int]:
        """获取处理统计"""
        return {
            'processed_count': self._processed_count,
            'error_count': self._error_count
        }
    
    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.name})"
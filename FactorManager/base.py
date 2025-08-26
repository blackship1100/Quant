from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import polars as pl
import numpy as np


class BaseFactor(ABC):
    """抽象因子基类，使用Polars DataFrame"""
    
    def __init__(self, name: str, params: Optional[Dict[str, Any]] = None):
        """
        初始化因子
        
        Args:
            name: 因子名称
            params: 因子参数
        """
        self.name = name
        self.params = params or {}
    
    def _get_numpy_array(self, data: pl.DataFrame, column: str) -> np.ndarray:
        """
        零拷贝获取numpy数组
        
        Args:
            data: Polars DataFrame
            column: 列名
            
        Returns:
            numpy数组（零拷贝）
        """
        return data[column].to_numpy(zero_copy_only=True)
    
    @abstractmethod
    def calculate(self, data: pl.DataFrame) -> pl.Series:
        """
        计算因子值
        
        Args:
            data: Polars DataFrame
            
        Returns:
            因子值Series
        """
        pass
    
    def __str__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"
    
    def __repr__(self) -> str:
        return self.__str__()
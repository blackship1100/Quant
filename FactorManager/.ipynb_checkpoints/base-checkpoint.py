from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import pandas as pd


class BaseFactor(ABC):
    """抽象因子基类，定义因子的基本接口"""
    
    def __init__(self, name: str, params: Optional[Dict[str, Any]] = None):
        """
        初始化因子
        
        Args:
            name: 因子名称
            params: 因子参数
        """
        self.name = name
        self.params = params or {}
    
    @abstractmethod
    def calculate(self, data: pd.DataFrame) -> pd.Series:
        """
        计算因子值
        
        Args:
            data: 输入数据
            
        Returns:
            因子值序列
        """
        pass
    
    def __str__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"
    
    def __repr__(self) -> str:
        return self.__str__()
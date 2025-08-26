import talib
import pandas as pd
from typing import Any, Dict, Optional, Tuple
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from base import BaseFactor


class MACDFactor(BaseFactor):
    """MACD因子实现"""
    
    def __init__(self, name: str = "MACD", params: Optional[Dict[str, Any]] = None):
        """
        初始化MACD因子
        
        Args:
            name: 因子名称
            params: 参数字典，包含:
                - fastperiod: 快速EMA周期，默认12
                - slowperiod: 慢速EMA周期，默认26
                - signalperiod: 信号线周期，默认9
        """
        default_params = {
            "fastperiod": 12,
            "slowperiod": 26, 
            "signalperiod": 9
        }
        if params:
            default_params.update(params)
        super().__init__(name, default_params)
    
    def calculate(self, data: pd.DataFrame) -> pd.Series:
        """
        计算MACD值
        
        Args:
            data: 包含close价格的DataFrame
            
        Returns:
            MACD值序列
        """
        if 'close' not in data.columns:
            raise ValueError("数据中必须包含'close'列")
        
        macd, macdsignal, macdhist = talib.MACD(
            data['close'].values,
            fastperiod=self.params['fastperiod'],
            slowperiod=self.params['slowperiod'],
            signalperiod=self.params['signalperiod']
        )
        
        return pd.Series(macd, index=data.index, name=self.name)
    
    def calculate_all(self, data: pd.DataFrame) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """
        计算完整的MACD指标
        
        Args:
            data: 包含close价格的DataFrame
            
        Returns:
            (MACD线, 信号线, MACD柱状图)
        """
        if 'close' not in data.columns:
            raise ValueError("数据中必须包含'close'列")
        
        macd, macdsignal, macdhist = talib.MACD(
            data['close'].values,
            fastperiod=self.params['fastperiod'],
            slowperiod=self.params['slowperiod'],
            signalperiod=self.params['signalperiod']
        )
        
        return (
            pd.Series(macd, index=data.index, name=f"{self.name}_line"),
            pd.Series(macdsignal, index=data.index, name=f"{self.name}_signal"),
            pd.Series(macdhist, index=data.index, name=f"{self.name}_hist")
        )
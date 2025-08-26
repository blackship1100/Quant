import talib
import pandas as pd
from typing import Any, Dict, Optional
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from base import BaseFactor


class RSIFactor(BaseFactor):
    """RSI因子实现"""
    
    def __init__(self, name: str = "RSI", params: Optional[Dict[str, Any]] = None):
        """
        初始化RSI因子
        
        Args:
            name: 因子名称
            params: 参数字典，包含:
                - timeperiod: RSI周期，默认14
        """
        default_params = {"timeperiod": 14}
        if params:
            default_params.update(params)
        super().__init__(name, default_params)
    
    def calculate(self, data: pd.DataFrame) -> pd.Series:
        """
        计算RSI值
        
        Args:
            data: 包含close价格的DataFrame
            
        Returns:
            RSI值序列
        """
        if 'close' not in data.columns:
            raise ValueError("数据中必须包含'close'列")
        
        rsi_values = talib.RSI(
            data['close'].values, 
            timeperiod=self.params['timeperiod']
        )
        
        return pd.Series(rsi_values, index=data.index, name=self.name)
import talib
import polars as pl
from typing import Any, Dict, Optional
from ..base import BaseFactor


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
    
    def calculate(self, data: pl.DataFrame) -> pl.Series:
        """
        计算RSI值
        
        Args:
            data: Polars DataFrame，包含close列
            
        Returns:
            RSI值Series
        """
        close_array = self._get_numpy_array(data, 'close')
        rsi_values = talib.RSI(close_array, timeperiod=self.params['timeperiod'])
        return pl.Series(name=self.name, values=rsi_values)
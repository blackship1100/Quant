import talib
import polars as pl
from typing import Any, Dict, Optional, Tuple
from ..base import BaseFactor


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
    
    def calculate(self, data: pl.DataFrame) -> pl.Series:
        """
        计算MACD值
        
        Args:
            data: Polars DataFrame，包含close列
            
        Returns:
            MACD值Series
        """
        close_array = self._get_numpy_array(data, 'close')
        macd, _, _ = talib.MACD(
            close_array,
            fastperiod=self.params['fastperiod'],
            slowperiod=self.params['slowperiod'],
            signalperiod=self.params['signalperiod']
        )
        return pl.Series(name=self.name, values=macd)
    
    def calculate_all(self, data: pl.DataFrame) -> Tuple[pl.Series, pl.Series, pl.Series]:
        """
        计算完整的MACD指标
        
        Args:
            data: Polars DataFrame，包含close列
            
        Returns:
            (MACD线, 信号线, MACD柱状图)
        """
        close_array = self._get_numpy_array(data, 'close')
        macd, macdsignal, macdhist = talib.MACD(
            close_array,
            fastperiod=self.params['fastperiod'],
            slowperiod=self.params['slowperiod'],
            signalperiod=self.params['signalperiod']
        )
        return (
            pl.Series(name=f"{self.name}_line", values=macd),
            pl.Series(name=f"{self.name}_signal", values=macdsignal),
            pl.Series(name=f"{self.name}_hist", values=macdhist)
        )
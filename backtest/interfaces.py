#!/usr/bin/env python3
"""
回测接口定义 - 精简版
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Any, Dict


class IBacktestEngine(ABC):
    """
    回测引擎接口
    
    定义回测引擎的核心功能
    """
    
    @abstractmethod
    async def initialize(self, 
                        provider: Any,
                        symbols: List[str],
                        start_time: str,
                        end_time: str,
                        resolutions: List[str],
                        timezone: str = 'Asia/Shanghai') -> bool:
        """
        初始化回测
        
        Args:
            provider: 数据提供器
            symbols: 股票列表
            start_time: 开始时间
            end_time: 结束时间
            resolutions: 时间分辨率列表
            timezone: 时区
            
        Returns:
            是否初始化成功
        """
        pass
    
    @abstractmethod
    async def run(self, max_events: Optional[int] = None):
        """
        运行回测
        
        Args:
            max_events: 最大处理事件数（调试用）
        """
        pass
    
    @abstractmethod
    def stop(self):
        """停止回测"""
        pass
    
    @abstractmethod
    def get_market_state(self, symbol: str) -> Optional[Dict]:
        """
        获取当前市场状态
        
        Args:
            symbol: 股票代码
            
        Returns:
            市场数据字典
        """
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            统计数据字典
        """
        pass
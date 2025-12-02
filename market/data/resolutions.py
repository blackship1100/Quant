#!/usr/bin/env python3
"""
数据分辨率定义

定义从最细到最粗的数据精度层级，为整个系统提供标准化的数据分辨率
"""

from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass


class DataResolution(Enum):
    """
    数据分辨率枚举
    
    从最细到最粗的数据精度：
    - TICK: 最精细的分辨率（逐笔数据）
    - SECOND: 1秒分辨率
    - MINUTE: 1分钟分辨率
    - HOUR: 1小时分辨率
    - DAILY: 日分辨率
    - WEEKLY: 周分辨率
    - MONTHLY: 月分辨率
    """
    
    TICK = "tick"      # 最精细的分辨率
    SECOND = "1s"      # 1秒分辨率
    MINUTE = "1min"    # 1分钟分辨率
    HOUR = "1h"        # 1小时分辨率
    DAILY = "1d"       # 日分辨率
    WEEKLY = "1w"      # 周分辨率
    MONTHLY = "1m"     # 月分辨率
    
    @property
    def seconds(self) -> Optional[int]:
        """获取分辨率对应的秒数"""
        mapping = {
            self.TICK: None,        # 不定时间间隔
            self.SECOND: 1,
            self.MINUTE: 60,
            self.HOUR: 3600,
            self.DAILY: 86400,
            self.WEEKLY: 604800,    # 7天
            self.MONTHLY: 2592000,  # 30天（近似）
        }
        return mapping.get(self)
    
    @property 
    def suffix(self) -> str:
        """获取因子/策略名称后缀"""
        return f"_{self.value}"
    
    @property
    def display_name(self) -> str:
        """获取显示名称"""
        mapping = {
            self.TICK: "Tick",
            self.SECOND: "1秒",
            self.MINUTE: "1分钟",
            self.HOUR: "1小时",
            self.DAILY: "日线",
            self.WEEKLY: "周线",
            self.MONTHLY: "月线",
        }
        return mapping.get(self, self.value)
    
    def can_aggregate_from(self, source: 'DataResolution') -> bool:
        """检查是否可以从source分辨率聚合到当前分辨率"""
        if source == self.TICK:
            return True  # TICK可以聚合到任何分辨率
        if self == self.TICK:
            return False  # 不能聚合到TICK
        if self.seconds is None or source.seconds is None:
            return False
        return self.seconds >= source.seconds
    
    @classmethod
    def from_string(cls, resolution_str: str) -> 'DataResolution':
        """从字符串创建DataResolution"""
        for res in cls:
            if res.value == resolution_str.lower():
                return res
        raise ValueError(f"Unknown resolution: {resolution_str}")
    
    def to_string(self) -> str:
        """转换为字符串格式"""
        return self.value
    
    def __str__(self) -> str:
        """字符串表示"""
        return self.value
    
    def __repr__(self) -> str:
        """调试用字符串表示"""
        return f"DataResolution.{self.name}"
    
    def __lt__(self, other: 'DataResolution') -> bool:
        """比较分辨率精度（数值越小精度越高）"""
        if not isinstance(other, DataResolution):
            return NotImplemented
            
        # TICK最精细
        if self == DataResolution.TICK:
            return other != DataResolution.TICK
        if other == DataResolution.TICK:
            return False
            
        return (self.seconds or 0) < (other.seconds or 0)


@dataclass
class ResolutionConfig:
    """数据分辨率配置"""
    resolution: DataResolution
    enabled: bool = True
    source_resolution: Optional[DataResolution] = None  # 数据来源分辨率
    aggregation_method: str = "standard"  # 聚合方法
    buffer_size: int = 1000  # 数据缓冲区大小
    
    def __post_init__(self):
        """验证配置"""
        if self.source_resolution and not self.resolution.can_aggregate_from(self.source_resolution):
            raise ValueError(f"Cannot aggregate from {self.source_resolution} to {self.resolution}")


def generate_name_with_resolution(base_name: str, resolution: DataResolution, *params) -> str:
    """
    生成带分辨率后缀的名称
    
    例如：
    - sma_10_1min
    - rsi_14_1h  
    - adv_20_1d
    """
    if params:
        param_str = "_".join(str(p) for p in params)
        return f"{base_name}_{param_str}{resolution.suffix}"
    return f"{base_name}{resolution.suffix}"


def get_supported_resolutions() -> List[DataResolution]:
    """获取系统支持的所有分辨率"""
    return list(DataResolution)


def get_aggregation_chain(target_resolution: DataResolution, 
                         source_resolution: DataResolution = DataResolution.MINUTE) -> List[DataResolution]:
    """
    获取从源分辨率到目标分辨率的聚合链路
    
    Args:
        target_resolution: 目标分辨率
        source_resolution: 源分辨率，默认为MINUTE
        
    Returns:
        聚合链路列表，从源到目标的顺序
    """
    if not target_resolution.can_aggregate_from(source_resolution):
        raise ValueError(f"Cannot aggregate from {source_resolution} to {target_resolution}")
    
    # 简单实现：直接从源到目标
    # 复杂场景可以实现多级聚合
    return [source_resolution, target_resolution] if source_resolution != target_resolution else [source_resolution]
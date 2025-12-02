#!/usr/bin/env python3
"""
数据引擎具体实现 - 统一数据管理
"""

from typing import Dict, List, Optional, Iterator
import polars as pl

from .interfaces import IDataProvider, IDataEngine, IMarketData
from .base import MarketData


class DataEngine(IDataEngine):
    """
    数据引擎具体实现
    
    职责：
    1. 管理多个数据提供商
    2. 统一数据访问接口
    3. 数据源路由和负载均衡
    4. 数据质量监控
    """
    
    def __init__(self):
        self._providers: Dict[str, IDataProvider] = {}
        self._default_provider: Optional[str] = None
        self._stats = {
            'total_requests': 0,
            'provider_requests': {},
            'errors': 0
        }
        print("📊 数据引擎初始化完成")
    
    def register_provider(self, provider: IDataProvider) -> None:
        """注册数据提供商"""
        self._providers[provider.name] = provider
        self._stats['provider_requests'][provider.name] = 0
        
        # 设置第一个为默认提供商
        if self._default_provider is None:
            self._default_provider = provider.name
            
        print(f"📈 注册数据提供商: {provider.name}")
    
    def get_provider(self, name: str) -> Optional[IDataProvider]:
        """获取数据提供商"""
        return self._providers.get(name)
    
    def set_default_provider(self, name: str) -> bool:
        """设置默认数据提供商"""
        if name in self._providers:
            self._default_provider = name
            print(f"📊 设置默认数据提供商: {name}")
            return True
        return False
    
    def get_data(self, 
                symbols: List[str], 
                provider_name: str = None,
                start_time: Optional[int] = None,
                end_time: Optional[int] = None,
                **kwargs) -> pl.DataFrame:
        """从指定提供商获取数据"""
        
        # 确定使用的提供商
        provider_name = provider_name or self._default_provider
        if not provider_name:
            raise ValueError("没有可用的数据提供商")
        
        provider = self._providers.get(provider_name)
        if not provider:
            raise ValueError(f"数据提供商不存在: {provider_name}")
        
        # 确保连接
        if not provider.is_connected():
            if not provider.connect():
                raise ConnectionError(f"无法连接到数据提供商: {provider_name}")
        
        try:
            # 获取数据
            data = provider.get_data(symbols, start_time, end_time, **kwargs)
            
            # 更新统计
            self._stats['total_requests'] += 1
            self._stats['provider_requests'][provider_name] += 1
            
            return data
            
        except Exception as e:
            self._stats['errors'] += 1
            print(f"❌ 数据获取失败 ({provider_name}): {e}")
            raise
    
    def stream_data(self, 
                   symbols: List[str],
                   provider_name: str = None,
                   **kwargs) -> Iterator[IMarketData]:
        """流式获取数据"""
        
        provider_name = provider_name or self._default_provider
        if not provider_name:
            raise ValueError("没有可用的数据提供商")
        
        # 获取批量数据并转换为流
        try:
            data = self.get_data(symbols, provider_name, **kwargs)
            
            # 转换为MarketData对象流
            for row in data.iter_rows(named=True):
                yield MarketData(
                    symbol=row['symbol'],
                    timestamp=row['timestamp'],
                    price=row['price'],
                    volume=row.get('volume', 0),
                    open=row.get('open'),
                    high=row.get('high'),
                    low=row.get('low')
                )
                
        except Exception as e:
            print(f"❌ 流式数据获取失败: {e}")
            raise
    
    def get_available_symbols(self, provider_name: str = None) -> List[str]:
        """获取可用的股票代码"""
        provider_name = provider_name or self._default_provider
        if not provider_name:
            return []
        
        provider = self._providers.get(provider_name)
        if provider:
            return provider.get_symbols()
        return []
    
    def get_providers(self) -> List[str]:
        """获取所有数据提供商名称"""
        return list(self._providers.keys())
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            'providers_count': len(self._providers),
            'default_provider': self._default_provider,
            'total_requests': self._stats['total_requests'],
            'errors': self._stats['errors'],
            'provider_requests': dict(self._stats['provider_requests'])
        }
    
    def health_check(self) -> Dict[str, bool]:
        """健康检查 - 检查所有提供商的连接状态"""
        health = {}
        for name, provider in self._providers.items():
            try:
                health[name] = provider.is_connected()
            except Exception:
                health[name] = False
        return health
    
    def disconnect_all(self) -> None:
        """断开所有数据提供商连接"""
        for provider in self._providers.values():
            try:
                provider.disconnect()
            except Exception as e:
                print(f"❌ 断开连接失败 {provider.name}: {e}")
        print("🔌 所有数据提供商已断开")


# 全局数据引擎实例
data_engine = DataEngine()
#!/usr/bin/env python3
"""
ClickHouse数据提供商 - 基于BaseDataProvider的极简实现
"""

from typing import List, Optional, Dict, Any, Union
import polars as pl
import clickhouse_connect
from datetime import datetime, timezone
import pytz
from ..base import BaseDataProvider
from ..resolutions import DataResolution


class ClickHouseProvider(BaseDataProvider):
    """
    ClickHouse数据提供商 - 极简抽象实现
    
    设计理念：
    1. 继承统一接口 - BaseDataProvider
    2. 专注核心功能 - 数据查询
    3. 高性能优化 - Arrow零拷贝
    """
    
    def __init__(self,
                 table: str,
                 resolution: str,
                 host: str = 'localhost',
                 port: int = 8123,
                 username: str = 'default',
                 password: str = '',
                 database: str = 'default'):
        super().__init__("ClickHouse")
        self.connection_params = {
            'host': host,
            'port': port,
            'username': username,
            'password': password,
            'database': database,
            'compress': True,
            'connect_timeout': 30,
            'send_receive_timeout': 300
        }
        
        # 基础表名和分辨率配置
        self.base_table = table
        self.resolution = resolution
        self.client = None
        
    @staticmethod
    def _convert_to_utc_timestamp(dt_input: Union[str, datetime, int], tz: str = 'UTC') -> int:
        """
        将时间转换为UTC时间戳（毫秒）
        
        Args:
            dt_input: 时间输入（字符串、datetime对象或已有时间戳）
            tz: 输入时间的时区，默认UTC
            
        Returns:
            UTC时间戳（毫秒）
        """
        if isinstance(dt_input, int):
            # 假设已经是UTC时间戳
            return dt_input
            
        if isinstance(dt_input, str):
            # 解析时间字符串
            dt = datetime.fromisoformat(dt_input.replace('Z', '+00:00'))
        else:
            dt = dt_input
            
        # 如果没有时区信息，添加指定时区
        if dt.tzinfo is None:
            if tz != 'UTC':
                local_tz = pytz.timezone(tz)
                dt = local_tz.localize(dt)
            else:
                dt = dt.replace(tzinfo=timezone.utc)
        
        # 转换为UTC时间戳（毫秒）
        return int(dt.timestamp() * 1000)
    
    @staticmethod 
    def _timestamp_to_datetime(timestamp: int, tz: str = 'UTC') -> datetime:
        """
        将UTC时间戳转换为指定时区的datetime
        
        Args:
            timestamp: UTC时间戳（毫秒）
            tz: 目标时区
            
        Returns:
            指定时区的datetime对象
        """
        dt_utc = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
        if tz != 'UTC':
            target_tz = pytz.timezone(tz)
            return dt_utc.astimezone(target_tz)
        return dt_utc
    
    def _connect(self) -> bool:
        """连接ClickHouse"""
        try:
            self.client = clickhouse_connect.get_client(**self.connection_params)
            # 测试连接
            self.client.query("SELECT 1")
            return True
        except Exception as e:
            print(f"ClickHouse连接失败: {e}")
            return False
    
    def connect(self) -> bool:
        """公共连接接口"""
        return super().connect()
    
    def get_data(self, 
                symbols: List[str],
                start_time: Optional[Union[str, datetime, int]] = None,
                end_time: Optional[Union[str, datetime, int]] = None,
                resolution: str = "1min",
                timezone_str: str = 'UTC',
                **kwargs) -> pl.DataFrame:
        """
        获取市场数据 - 支持分辨率功能
        
        处理流程：
        1. 检查是否有直接对应的表
        2. 如果没有，尝试从更细粒度聚合  
        3. 如果无法聚合，报错并给出建议
        
        Args:
            symbols: 股票代码列表  
            start_time: 开始时间（支持字符串、datetime对象或UTC时间戳）
            end_time: 结束时间（支持字符串、datetime对象或UTC时间戳）
            resolution: 数据分辨率字符串，如"1s", "1min", "1h", "1d"
            timezone_str: 输入时间的时区（如'Asia/Shanghai'），默认UTC
            
        Returns:
            标准格式DataFrame: [symbol, timestamp, open, high, low, close, volume]
        """
        # resolution 现在直接是字符串，不需要转换
        
        if not self.is_connected:
            if not self.connect():
                raise RuntimeError("ClickHouse未连接")
        
        # 获取基础表名
        table_name = self._get_table_for_resolution(resolution)
        print(f"📊 [ClickHouse] 使用表: {table_name} (目标分辨率: {resolution})")
        return self._query_from_table(table_name, symbols, start_time, end_time, timezone_str, resolution=resolution, **kwargs)
    
    def get_symbols(self) -> List[str]:
        """获取股票代码 - 实现抽象方法"""
        return self.get_universe(limit=20)
    
    def get_universe(self, limit: Optional[int] = None) -> List[str]:
        """获取股票池"""
        if not self.is_connected:
            if not self.connect():
                return []
        
        try:
            # 使用native resolution对应的表
            table_name = self._get_table_for_resolution(self.resolution)
            limit_clause = f"LIMIT {limit}" if limit else ""
            sql = f"""
            SELECT DISTINCT symbol
            FROM {table_name}
            ORDER BY symbol
            {limit_clause}
            """
            
            result = self.client.query(sql)
            return [row[0] for row in result.result_rows]
            
        except Exception as e:
            print(f"获取股票池失败: {e}")
            return []
    
    def validate_symbols(self, symbols: List[str]) -> Dict[str, bool]:
        """验证股票代码是否存在于数据库中"""
        if not self.is_connected:
            if not self.connect():
                return {symbol: False for symbol in symbols}
        
        try:
            # 使用native resolution对应的表
            table_name = self._get_table_for_resolution(self.resolution)
            symbol_placeholders = ','.join([f"'{s}'" for s in symbols])
            sql = f"""
            SELECT DISTINCT symbol
            FROM {table_name}
            WHERE symbol IN ({symbol_placeholders})
            """
            
            result = self.client.query(sql)
            existing_symbols = {row[0] for row in result.result_rows}
            
            return {symbol: symbol in existing_symbols for symbol in symbols}
            
        except Exception as e:
            print(f"验证股票代码失败: {e}")
            return {symbol: False for symbol in symbols}
    
    def get_time_range(self, timezone_str: str = 'UTC') -> Dict[str, Any]:
        """
        获取数据时间范围
        
        Args:
            timezone_str: 返回时间的时区，默认UTC
            
        Returns:
            包含min_timestamp, max_timestamp(UTC毫秒时间戳)和对应的datetime对象
        """
        if not self.is_connected:
            if not self.connect():
                return {'min_timestamp': None, 'max_timestamp': None, 
                       'min_datetime': None, 'max_datetime': None}
        
        try:
            # 使用native resolution对应的表
            table_name = self._get_table_for_resolution(self.resolution)
            sql = f"""
            SELECT
                min(timestamp) as min_timestamp,
                max(timestamp) as max_timestamp
            FROM {table_name}
            """
            
            result = self.client.query(sql)
            row = result.first_row
            
            if row and row[0] is not None:
                min_ts, max_ts = row[0], row[1]
                return {
                    'min_timestamp': min_ts,
                    'max_timestamp': max_ts,
                    'min_datetime': self._timestamp_to_datetime(min_ts, timezone_str),
                    'max_datetime': self._timestamp_to_datetime(max_ts, timezone_str)
                }
            else:
                return {'min_timestamp': None, 'max_timestamp': None,
                       'min_datetime': None, 'max_datetime': None}
            
        except Exception as e:
            print(f"获取时间范围失败: {e}")
            return {'min_timestamp': None, 'max_timestamp': None,
                   'min_datetime': None, 'max_datetime': None}
    
    def get_data_by_time_range(self,
                              symbols: List[str], 
                              start_time_str: str,
                              end_time_str: str,
                              timezone_str: str = 'Asia/Shanghai') -> pl.DataFrame:
        """
        便利方法：使用时间字符串和时区查询数据
        
        Args:
            symbols: 股票代码列表
            start_time_str: 开始时间字符串，如'2024-07-30 09:30:00'
            end_time_str: 结束时间字符串，如'2024-07-30 15:00:00' 
            timezone_str: 时区，如'Asia/Shanghai'、'America/New_York'等
            
        Returns:
            市场数据DataFrame
        """
        return self.get_data(
            symbols=symbols,
            start_time=start_time_str,
            end_time=end_time_str,
            timezone_str=timezone_str
        )
    
    def disconnect(self) -> None:
        """断开连接"""
        if self.client:
            self.client.close()
            self.client = None
        super().disconnect()
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()
    
    def _resolution_to_milliseconds(self, resolution: str) -> int:
        """
        将分辨率字符串转换为毫秒数

        Args:
            resolution: 分辨率字符串，如 "1min", "5min", "15min", "1h", "1d"

        Returns:
            对应的毫秒数
        """
        # 解析分辨率字符串
        import re
        match = re.match(r'(\d+)(min|h|d|s)', resolution)
        if not match:
            raise ValueError(f"无效的分辨率格式: {resolution}")

        value = int(match.group(1))
        unit = match.group(2)

        # 转换为毫秒
        if unit == 's':
            return value * 1000
        elif unit == 'min':
            return value * 60 * 1000
        elif unit == 'h':
            return value * 60 * 60 * 1000
        elif unit == 'd':
            return value * 24 * 60 * 60 * 1000
        else:
            raise ValueError(f"不支持的时间单位: {unit}")

    def _get_table_for_resolution(self, resolution: str) -> str:
        """
        获取分辨率对应的表名 - 直接返回基础表名（聚合在查询中完成）

        Args:
            resolution: 分辨率字符串，如 "1min", "1s", "1h", "1d"

        Returns:
            基础表名（聚合逻辑在SQL查询中处理）
        """
        # 直接返回基础表名，聚合在_query_from_table中通过SQL完成
        return self.base_table
    
    
    def _query_from_table(self, table_name: str, symbols: List[str],
                         start_time: Optional[Union[str, datetime, int]] = None,
                         end_time: Optional[Union[str, datetime, int]] = None,
                         timezone_str: str = 'UTC',
                         resolution: str = '1min',
                         **kwargs) -> pl.DataFrame:
        """
        从指定表查询数据，支持时间聚合

        Args:
            table_name: 表名
            symbols: 股票代码列表
            start_time: 开始时间
            end_time: 结束时间
            timezone_str: 时区
            resolution: 目标分辨率（如15min）

        Returns:
            查询结果DataFrame
        """
        try:
            # 时间转换
            start_ts = self._convert_to_utc_timestamp(start_time, timezone_str) if start_time else None
            end_ts = self._convert_to_utc_timestamp(end_time, timezone_str) if end_time else None

            # 构建WHERE条件
            conditions = []

            # 股票代码条件
            if symbols:
                symbol_placeholders = ','.join([f"'{s}'" for s in symbols])
                conditions.append(f"symbol IN ({symbol_placeholders})")

            # 时间范围条件
            if start_ts is not None:
                conditions.append(f"timestamp >= {start_ts}")
            if end_ts is not None:
                conditions.append(f"timestamp <= {end_ts}")

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

            # 计算聚合间隔（毫秒）
            interval_ms = self._resolution_to_milliseconds(resolution)

            # 如果需要聚合（resolution不是1min）
            if interval_ms > 60000:  # 大于1分钟需要聚合
                sql = f"""
                SELECT
                    symbol,
                    toInt64(intDiv(timestamp, {interval_ms}) * {interval_ms}) as ts,
                    argMin(open, timestamp) as open,
                    max(high) as high,
                    min(low) as low,
                    argMax(close, timestamp) as close,
                    sum(volume) as volume
                FROM {table_name}
                {where_clause}
                GROUP BY symbol, intDiv(timestamp, {interval_ms})
                ORDER BY symbol ASC, ts ASC
                """
            else:
                # 不需要聚合，直接查询
                sql = f"""
                SELECT
                    symbol,
                    timestamp,
                    open,
                    high,
                    low,
                    close,
                    volume
                FROM {table_name}
                {where_clause}
                ORDER BY symbol ASC, timestamp ASC
                """
            
            # 执行查询
            result = self.client.query(sql)
            
            # 转换为Polars DataFrame
            if result.result_rows:
                df = pl.DataFrame({
                    'symbol': [row[0] for row in result.result_rows],
                    'timestamp': [row[1] for row in result.result_rows],
                    'open': [row[2] for row in result.result_rows],
                    'high': [row[3] for row in result.result_rows],
                    'low': [row[4] for row in result.result_rows],
                    'close': [row[5] for row in result.result_rows],
                    'volume': [row[6] for row in result.result_rows]
                })
                return df
            else:
                # 返回空DataFrame但包含正确的列结构
                return pl.DataFrame({
                    'symbol': [],
                    'timestamp': [],
                    'open': [],
                    'high': [],
                    'low': [],
                    'close': [],
                    'volume': []
                }, schema={
                    'symbol': pl.Utf8,
                    'timestamp': pl.Int64,
                    'open': pl.Float64,
                    'high': pl.Float64,
                    'low': pl.Float64,
                    'close': pl.Float64,
                    'volume': pl.Int64
                })
                
        except Exception as e:
            print(f"查询数据失败: {e}")
            return pl.DataFrame()
    

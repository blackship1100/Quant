"""
ClickHouse数据读取器 - 纯净优化版
高性能ClickHouse连接器，强制使用Arrow优化，纯净依赖栈
- 零依赖pandas/seaborn
- 强制Arrow优化
- 支持Polars和NumPy格式
作者: Claude
"""

from typing import Union, List, Optional, Dict, Any, Literal
import clickhouse_connect
import polars as pl
import numpy as np
import pyarrow as pa
from contextlib import contextmanager
from functools import lru_cache

class ClickHouseReader:
    """
    ClickHouse数据读取器类 - 纯净优化版
    
    强制使用Arrow格式优化，纯净依赖栈：
    - 强制Arrow格式，零拷贝数据转换
    - 只支持Polars和NumPy两种返回格式
    - 零pandas依赖，直接Arrow->NumPy转换
    - 简化代码逻辑，极致性能
    """
    
    def __init__(
        self,
        host: str = 'localhost',
        port: int = 8123,
        username: str = 'default',
        password: str = '',
        database: str = 'default',
        secure: bool = False,
        compress: bool = True,
        connect_timeout: int = 30,
        send_receive_timeout: int = 300,
        **kwargs
    ):
        """初始化ClickHouse连接器"""
        self.connection_params = {
            'host': host,
            'port': port,
            'username': username,
            'password': password,
            'database': database,
            'secure': secure,
            'compress': compress,
            'connect_timeout': connect_timeout,
            'send_receive_timeout': send_receive_timeout,
            **kwargs
        }
        self._client = None
        
    @property
    def client(self) -> clickhouse_connect.driver.Client:
        """获取ClickHouse客户端连接(懒加载)"""
        if self._client is None:
            self._client = clickhouse_connect.get_client(**self.connection_params)
        return self._client
    
    @contextmanager
    def get_connection(self):
        """上下文管理器，提供连接访问"""
        yield self.client
    
    def close(self):
        """关闭ClickHouse连接"""
        if self._client:
            self._client.close()
            self._client = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def _format_stock_codes(self, stock_codes: Union[str, List[str]]) -> List[str]:
        """将股票代码格式化为列表"""
        return [stock_codes] if isinstance(stock_codes, str) else stock_codes
    
    def get_stock_data(
        self,
        stock_codes: Union[str, List[str]],
        table_name: str = 'stock_data',
        columns: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
        return_format: Literal['polars', 'numpy'] = 'polars'
    ) -> Union[pl.DataFrame, np.ndarray]:
        """
        获取股票数据 - 强制使用Arrow优化
        
        Args:
            stock_codes: 股票代码
            table_name: 数据表名
            columns: 要查询的列名列表
            start_date: 开始日期
            end_date: 结束日期
            limit: 限制返回行数
            return_format: 返回数据格式 ('polars' | 'numpy')
            
        Returns:
            Polars DataFrame 或 NumPy 数组
        """
        formatted_codes = self._format_stock_codes(stock_codes)
        columns_str = ', '.join(columns) if columns else '*'
        
        where_conditions = []
        if formatted_codes:
            codes_str = "', '".join(formatted_codes)
            where_conditions.append(f"stock_code IN ('{codes_str}')")
        
        if start_date:
            where_conditions.append(f"date >= '{start_date}'")
        if end_date:
            where_conditions.append(f"date <= '{end_date}'")
        
        where_clause = f"WHERE {' AND '.join(where_conditions)}" if where_conditions else ""
        limit_clause = f"LIMIT {limit}" if limit else ""
        
        sql = f"SELECT {columns_str} FROM {table_name} {where_clause} {limit_clause}"
        return self._execute_query(sql, return_format)
    
    def get_stock_ohlcv(
        self,
        stock_codes: Union[str, List[str]],
        table_name: str = 'stock_ohlcv',
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
        return_format: Literal['polars', 'numpy'] = 'polars'
    ) -> Union[pl.DataFrame, np.ndarray]:
        """获取股票OHLCV数据"""
        columns = ['stock_code', 'date', 'open', 'high', 'low', 'close', 'volume']
        return self.get_stock_data(
            stock_codes=stock_codes,
            table_name=table_name,
            columns=columns,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            return_format=return_format
        )
    
    def execute_sql(
        self,
        sql: str,
        return_format: Literal['polars', 'numpy'] = 'polars',
        parameters: Optional[Dict[str, Any]] = None
    ) -> Union[pl.DataFrame, np.ndarray]:
        """执行自定义SQL查询"""
        return self._execute_query(sql, return_format, parameters)
    
    def _execute_query(
        self,
        sql: str,
        return_format: Literal['polars', 'numpy'] = 'polars',
        parameters: Optional[Dict[str, Any]] = None
    ) -> Union[pl.DataFrame, np.ndarray]:
        """执行SQL查询 - 强制使用Arrow格式优化"""
        with self.get_connection() as client:
            arrow_result = client.query_arrow(sql, parameters=parameters)
            if return_format == 'polars':
                return pl.from_arrow(arrow_result)
            else:
                # 直接从Arrow转换为NumPy，避免pandas依赖
                data_dict = arrow_result.to_pydict()
                if not data_dict:
                    return np.array([])
                # 将字典转换为NumPy数组
                arrays = [np.array(values) for values in data_dict.values()]
                return np.column_stack(arrays)
    
    def get_table_info(self, table_name: str) -> pl.DataFrame:
        """获取表结构信息"""
        sql = f"DESCRIBE TABLE {table_name}"
        return self.execute_sql(sql, return_format='polars')
    
    def get_table_sample(
        self,
        table_name: str,
        sample_size: int = 100,
        return_format: Literal['polars', 'numpy'] = 'polars'
    ) -> Union[pl.DataFrame, np.ndarray]:
        """获取表的样本数据"""
        sql = f"SELECT * FROM {table_name} LIMIT {sample_size}"
        return self.execute_sql(sql, return_format=return_format)
    
    def get_stock_list(self, table_name: str = 'stock_data') -> List[str]:
        """获取所有股票代码列表"""
        sql = f"SELECT DISTINCT stock_code FROM {table_name} ORDER BY stock_code"
        result = self.execute_sql(sql, return_format='polars')
        return result['stock_code'].to_list()
    
    def get_date_range(self, table_name: str = 'stock_data') -> Dict[str, str]:
        """获取表中数据的日期范围"""
        sql = f"SELECT MIN(date) as min_date, MAX(date) as max_date FROM {table_name}"
        result = self.execute_sql(sql, return_format='polars')
        return {
            'min_date': str(result['min_date'][0]),
            'max_date': str(result['max_date'][0])
        }
    
    def get_stock_count(self, table_name: str = 'stock_data') -> int:
        """获取股票数量"""
        sql = f"SELECT COUNT(DISTINCT stock_code) as count FROM {table_name}"
        result = self.execute_sql(sql, return_format='polars')
        return int(result['count'][0])
    
    @lru_cache(maxsize=128)
    def get_cached_stock_data(
        self,
        stock_codes_str: str,
        table_name: str = 'stock_data',
        columns_str: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
        return_format: Literal['polars', 'numpy'] = 'polars'
    ):
        """带缓存的股票数据查询"""
        stock_codes = stock_codes_str.split(',')
        columns = columns_str.split(',') if columns_str else None
        return self.get_stock_data(
            stock_codes=stock_codes,
            table_name=table_name,
            columns=columns,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            return_format=return_format
        )
    
    def clear_cache(self):
        """清空查询缓存"""
        self.get_cached_stock_data.cache_clear()
    
    def batch_insert(
        self,
        table_name: str,
        data: Union[pl.DataFrame, pa.Table, List[Dict]],
        batch_size: int = 10000
    ):
        """批量插入数据到ClickHouse - 使用Arrow格式优化"""
        with self.get_connection() as client:
            if isinstance(data, pl.DataFrame):
                arrow_data = data.to_arrow()
            elif isinstance(data, list):
                arrow_data = pa.Table.from_pylist(data)
            else:
                arrow_data = data
            
            total_rows = len(arrow_data)
            for i in range(0, total_rows, batch_size):
                batch = arrow_data.slice(i, min(batch_size, total_rows - i))
                client.insert_arrow(table_name, batch)
    
    def optimize_query_settings(self):
        """优化ClickHouse查询设置"""
        optimizations = [
            "SET max_threads = 0",                    # 使用所有可用CPU核心
            "SET max_memory_usage = 0",               # 不限制内存使用
            "SET use_uncompressed_cache = 1",         # 启用未压缩缓存
            "SET extremes = 1",                       # 计算极值统计
        ]
        
        with self.get_connection() as client:
            for setting in optimizations:
                try:
                    client.command(setting)
                except Exception as e:
                    # 忽略不支持的设置，继续执行其他设置
                    pass

    def create_reader(
        host: str = 'localhost',
        port: int = 8123,
        username: str = 'default',
        password: str = '',
        database: str = 'default',
        **kwargs
    ) -> ClickHouseReader:
        """创建优化的ClickHouse读取器实例"""
        reader = ClickHouseReader(
            host=host,
            port=port,
            username=username,
            password=password,
            database=database,
            **kwargs
        )
        reader.optimize_query_settings()
        return reader
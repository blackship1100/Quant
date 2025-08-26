"""
ClickHouse数据读取器 - 极简优化版
超高性能ClickHouse连接器，强制Arrow优化，极简设计
- 零冗余代码，极致性能
- 强制Arrow优化，零拷贝转换  
- 只支持Polars和NumPy格式
- 删除所有包装层和便利方法
作者: Claude
"""

from typing import Union, List, Optional, Dict, Any, Literal
import clickhouse_connect
import polars as pl
import numpy as np

class ClickHouseReader:
    """
    ClickHouse数据读取器类 - 极简优化版
    
    极简设计原则：
    - 强制Arrow格式，零拷贝数据转换
    - 只保留核心功能，删除所有冗余
    - 直接调用client，无包装层
    - 最小化函数调用栈
    """
    
    def __init__(
        self,
        table: str,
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
        self.table = table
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
    
    def close(self):
        """关闭ClickHouse连接"""
        if self._client:
            self._client.close()
            self._client = None
    
    def get_stock_data(
        self,
        stock_codes: Union[str, List[str]],
        columns: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
        return_format: Literal['polars', 'numpy'] = 'polars'
    ) -> Union[pl.DataFrame, np.ndarray]:
        """
        获取股票数据 - 强制使用Arrow优化
        """
        # 内联处理股票代码，避免函数调用
        codes = [stock_codes] if isinstance(stock_codes, str) else stock_codes
        columns_str = ', '.join(columns) if columns else '*'
        
        # 直接构建WHERE条件，最小化操作
        conditions = []
        if codes:
            codes_str = "', '".join(codes)
            conditions.append(f"stock_code IN ('{codes_str}')")
        if start_date:
            conditions.append(f"time >= {start_date}")
        if end_date:
            conditions.append(f"time <= {end_date}")
        
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        order_by = "ORDER BY stock_code, time"
        limit_str = f"LIMIT {limit}" if limit else ""
        
        sql = f"SELECT {columns_str} FROM {self.table} {where} {order_by} {limit_str}"
        return self.query(sql, return_format)
    
    def query(
        self,
        sql: str,
        return_format: Literal['polars', 'numpy'] = 'polars',
        parameters: Optional[Dict[str, Any]] = None
    ) -> Union[pl.DataFrame, np.ndarray]:
        """执行SQL查询 - 强制使用Arrow格式优化"""
        arrow_result = self.client.query_arrow(sql, parameters=parameters)
        if return_format == 'polars':
            return pl.from_arrow(arrow_result)
        # 直接从Arrow转换为NumPy，避免pandas依赖
        data_dict = arrow_result.to_pydict()
        if not data_dict:
            return np.array([])
        arrays = [np.array(values) for values in data_dict.values()]
        return np.column_stack(arrays)
    
    def optimize_query_settings(self):
        """优化ClickHouse查询设置"""
        optimizations = [
            "SET max_threads = 0",
            "SET max_memory_usage = 0", 
            "SET use_uncompressed_cache = 1",
            "SET extremes = 1",
        ]
        
        for setting in optimizations:
            try:
                self.client.command(setting)
            except:
                pass
    
    @classmethod
    def create_reader(
        cls,
        table: str,
        host: str = 'localhost',
        port: int = 8123,
        username: str = 'default',
        password: str = '',
        database: str = 'default',
        **kwargs
    ) -> 'ClickHouseReader':
        """创建优化的ClickHouse读取器实例"""
        reader = cls(
            table=table,
            host=host,
            port=port,
            username=username,
            password=password,
            database=database,
            **kwargs
        )
        reader.optimize_query_settings()
        return reader



if __name__ == "__main__":
    # 极简演示
    reader = ClickHouseReader.create_reader(table='stock_data')
    
    print("🚀 极简ClickHouse读取器")
    print("💎 零冗余，极致性能")
    
    # 获取数据 - 只保留核心功能
    data = reader.get_stock_data('AAPL', return_format='polars')
    print(f"📊 数据: {data.shape}")
    
    # 自定义查询
    result = reader.query("SELECT COUNT(*) as count FROM stock_data", return_format='polars')
    print(f"🔢 查询结果: {result}")
    
    reader.close()
#!/usr/bin/env python3
"""
CSV数据提供商 - 本地文件数据源
"""

from typing import List, Optional
import polars as pl
from pathlib import Path
from ..base import BaseDataProvider


class CSVProvider(BaseDataProvider):
    """
    CSV数据提供商 - 极简本地文件实现
    
    设计理念：
    1. 统一接口 - 继承BaseDataProvider
    2. 本地文件 - 支持CSV格式数据
    3. 高性能 - 使用Polars读取
    """
    
    def __init__(self, data_dir: str):
        super().__init__("CSV")
        self.data_dir = Path(data_dir)
        self.data_cache = None
    
    def connect(self) -> bool:
        """连接数据源(检查目录)"""
        try:
            if not self.data_dir.exists():
                print(f"数据目录不存在: {self.data_dir}")
                return False
            
            self.is_connected = True
            return True
            
        except Exception as e:
            print(f"CSV连接失败: {e}")
            return False
    
    def get_data(self,
                symbols: List[str],
                start_time: Optional[int] = None,
                end_time: Optional[int] = None,
                **kwargs) -> pl.DataFrame:
        """
        获取市场数据
        
        支持两种文件组织方式:
        1. 单文件: data.csv (包含所有股票)
        2. 多文件: symbol1.csv, symbol2.csv (每个股票一个文件)
        """
        if not self.is_connected:
            if not self.connect():
                raise RuntimeError("CSV数据源未连接")
        
        # 尝试读取单个文件
        single_file = self.data_dir / "data.csv"
        if single_file.exists():
            return self._read_single_file(single_file, symbols, start_time, end_time)
        
        # 尝试读取多个文件
        return self._read_multiple_files(symbols, start_time, end_time)
    
    def _read_single_file(self, file_path: Path, 
                         symbols: List[str],
                         start_time: Optional[int],
                         end_time: Optional[int]) -> pl.DataFrame:
        """读取单个CSV文件"""
        try:
            # 读取数据
            df = pl.read_csv(file_path)
            
            # 确保必要的列存在
            required_cols = ['symbol', 'time', 'open', 'high', 'low', 'close', 'volume']
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                print(f"缺少必要列: {missing_cols}")
                return pl.DataFrame()
            
            # 应用筛选条件
            df = self._apply_filters(df, symbols, start_time, end_time)
            
            return df
            
        except Exception as e:
            print(f"读取CSV文件失败: {e}")
            return pl.DataFrame()
    
    def _read_multiple_files(self, symbols: List[str],
                           start_time: Optional[int],
                           end_time: Optional[int]) -> pl.DataFrame:
        """读取多个CSV文件"""
        dfs = []
        
        for symbol in symbols:
            file_path = self.data_dir / f"{symbol}.csv"
            
            if not file_path.exists():
                print(f"文件不存在: {file_path}")
                continue
                
            try:
                df = pl.read_csv(file_path)
                
                # 添加股票代码列(如果不存在)
                if 'symbol' not in df.columns:
                    df = df.with_columns(pl.lit(symbol).alias('symbol'))
                
                # 应用时间筛选
                df = self._apply_time_filter(df, start_time, end_time)
                
                dfs.append(df)
                
            except Exception as e:
                print(f"读取文件失败 {file_path}: {e}")
                continue
        
        if dfs:
            return pl.concat(dfs, how="vertical")
        else:
            return pl.DataFrame()
    
    def _apply_filters(self, df: pl.DataFrame, 
                      symbols: List[str],
                      start_time: Optional[int],
                      end_time: Optional[int]) -> pl.DataFrame:
        """应用筛选条件"""
        # 股票代码筛选
        if symbols:
            df = df.filter(pl.col('symbol').is_in([str(s) for s in symbols]))
        
        # 时间筛选
        df = self._apply_time_filter(df, start_time, end_time)
        
        # 排序
        df = df.sort(['symbol', 'time'])
        
        return df
    
    def _apply_time_filter(self, df: pl.DataFrame,
                          start_time: Optional[int],
                          end_time: Optional[int]) -> pl.DataFrame:
        """应用时间筛选"""
        if start_time is not None:
            df = df.filter(pl.col('time') >= start_time)
            
        if end_time is not None:
            df = df.filter(pl.col('time') <= end_time)
            
        return df
    
    def get_universe(self, limit: Optional[int] = None) -> List[str]:
        """获取股票池"""
        if not self.is_connected:
            if not self.connect():
                return []
        
        # 从单文件获取
        single_file = self.data_dir / "data.csv"
        if single_file.exists():
            try:
                df = pl.read_csv(single_file, n_rows=1000)  # 只读取部分行以获取股票池
                symbols = df['symbol'].unique().to_list()
                return symbols[:limit] if limit else symbols
            except Exception as e:
                print(f"获取股票池失败: {e}")
        
        # 从文件名获取
        csv_files = list(self.data_dir.glob("*.csv"))
        symbols = [f.stem for f in csv_files if f.name != "data.csv"]
        
        return symbols[:limit] if limit else symbols
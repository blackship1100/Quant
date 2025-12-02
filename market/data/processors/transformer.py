#!/usr/bin/env python3
"""
数据转换器 - 标准格式转换
"""

from typing import Dict, Optional, List
import polars as pl
from datetime import datetime


class DataTransformer:
    """
    数据转换器 - 统一数据格式
    
    设计理念：
    1. 格式统一 - 转换为标准OHLCV格式
    2. 类型安全 - 确保数据类型正确
    3. 时间标准 - 统一时间戳格式
    """
    
    @staticmethod
    def standardize_columns(df: pl.DataFrame, 
                          column_mapping: Optional[Dict[str, str]] = None) -> pl.DataFrame:
        """标准化列名"""
        if column_mapping is None:
            # 默认列名映射
            column_mapping = {
                'code': 'symbol',
                'stock_code': 'symbol',
                'ts_code': 'symbol',
                'datetime': 'time',
                'date': 'time',
                'timestamp': 'time',
                'vol': 'volume',
                'amount': 'volume'
            }
        
        # 重命名列
        for old_name, new_name in column_mapping.items():
            if old_name in df.columns:
                df = df.rename({old_name: new_name})
        
        return df
    
    @staticmethod
    def standardize_types(df: pl.DataFrame) -> pl.DataFrame:
        """标准化数据类型"""
        type_mapping = {
            'symbol': pl.Utf8,
            'time': pl.Int64,
            'open': pl.Float64,
            'high': pl.Float64,
            'low': pl.Float64,
            'close': pl.Float64,
            'volume': pl.Float64
        }
        
        for col, dtype in type_mapping.items():
            if col in df.columns:
                try:
                    df = df.with_columns(pl.col(col).cast(dtype))
                except Exception as e:
                    print(f"类型转换失败 {col}: {e}")
        
        return df
    
    @staticmethod
    def convert_time_format(df: pl.DataFrame,
                          time_column: str = 'time',
                          source_format: str = 'datetime') -> pl.DataFrame:
        """转换时间格式为时间戳"""
        if time_column not in df.columns:
            return df
        
        try:
            if source_format == 'datetime':
                # 如果是datetime对象，转换为时间戳
                df = df.with_columns(
                    pl.col(time_column).cast(pl.Datetime).dt.timestamp('ms')
                )
            elif source_format == 'string':
                # 如果是字符串，先解析再转换
                df = df.with_columns(
                    pl.col(time_column).str.strptime(pl.Datetime, '%Y-%m-%d %H:%M:%S').dt.timestamp('ms')
                )
        except Exception as e:
            print(f"时间格式转换失败: {e}")
        
        return df
    
    @staticmethod
    def add_derived_columns(df: pl.DataFrame) -> pl.DataFrame:
        """添加派生列"""
        if not all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            return df
        
        # 添加日内收益率
        df = df.with_columns([
            ((pl.col('close') - pl.col('open')) / pl.col('open')).alias('intraday_return'),
            ((pl.col('high') - pl.col('low')) / pl.col('low')).alias('price_range'),
            (pl.col('high') + pl.col('low') + pl.col('close')).alias('typical_price') / 3
        ])
        
        return df
    
    @staticmethod
    def resample_frequency(df: pl.DataFrame,
                          frequency: str = '1d',
                          time_column: str = 'time') -> pl.DataFrame:
        """重采样时间频率"""
        if time_column not in df.columns or 'symbol' not in df.columns:
            return df
        
        try:
            # 按股票代码分组重采样
            df = df.with_columns(
                pl.from_epoch(pl.col(time_column), time_unit='ms').alias('datetime')
            )
            
            if frequency == '1d':
                # 日频重采样
                df = df.group_by(['symbol', pl.col('datetime').dt.date()]).agg([
                    pl.col('open').first(),
                    pl.col('high').max(),
                    pl.col('low').min(),
                    pl.col('close').last(),
                    pl.col('volume').sum()
                ])
                
                # 重新转换时间戳
                df = df.with_columns(
                    pl.col('datetime').cast(pl.Datetime).dt.timestamp('ms').alias('time')
                ).drop('datetime')
        
        except Exception as e:
            print(f"重采样失败: {e}")
        
        return df
    
    @staticmethod
    def ensure_required_columns(df: pl.DataFrame) -> pl.DataFrame:
        """确保必要列存在"""
        required_columns = ['symbol', 'time', 'open', 'high', 'low', 'close', 'volume']
        
        for col in required_columns:
            if col not in df.columns:
                if col in ['open', 'high', 'low', 'close', 'volume']:
                    # 数值列填充0
                    df = df.with_columns(pl.lit(0.0).alias(col))
                elif col == 'symbol':
                    # 股票代码填充空字符串
                    df = df.with_columns(pl.lit("").alias(col))
                elif col == 'time':
                    # 时间填充当前时间戳
                    current_ts = int(datetime.now().timestamp() * 1000)
                    df = df.with_columns(pl.lit(current_ts).alias(col))
        
        return df
    
    @staticmethod
    def transform_pipeline(df: pl.DataFrame,
                          column_mapping: Optional[Dict[str, str]] = None) -> pl.DataFrame:
        """标准转换流程"""
        # 标准化列名
        df = DataTransformer.standardize_columns(df, column_mapping)
        
        # 确保必要列存在
        df = DataTransformer.ensure_required_columns(df)
        
        # 标准化数据类型
        df = DataTransformer.standardize_types(df)
        
        # 转换时间格式
        df = DataTransformer.convert_time_format(df)
        
        # 添加派生列
        df = DataTransformer.add_derived_columns(df)
        
        return df
#!/usr/bin/env python3
"""
数据清洗器 - 简洁抽象实现
"""

from typing import Optional
import polars as pl
import numpy as np


class DataCleaner:
    """
    数据清洗器 - 处理缺失值、异常值等
    
    设计理念：
    1. 简洁抽象 - 最常用的清洗方法
    2. 高性能 - 基于Polars操作
    3. 灵活配置 - 支持不同清洗策略
    """
    
    @staticmethod
    def remove_missing(df: pl.DataFrame, 
                      columns: Optional[list] = None) -> pl.DataFrame:
        """移除缺失值行"""
        if columns is None:
            columns = ['open', 'high', 'low', 'close', 'volume']
        
        # 移除指定列有缺失值的行
        for col in columns:
            if col in df.columns:
                df = df.filter(pl.col(col).is_not_null())
        
        return df
    
    @staticmethod
    def fill_missing(df: pl.DataFrame,
                    method: str = 'forward',
                    columns: Optional[list] = None) -> pl.DataFrame:
        """填充缺失值"""
        if columns is None:
            columns = ['open', 'high', 'low', 'close', 'volume']
        
        for col in columns:
            if col in df.columns:
                if method == 'forward':
                    df = df.with_columns(pl.col(col).forward_fill())
                elif method == 'backward':
                    df = df.with_columns(pl.col(col).backward_fill())
                elif method == 'mean':
                    mean_val = df[col].mean()
                    df = df.with_columns(pl.col(col).fill_null(mean_val))
        
        return df
    
    @staticmethod
    def remove_outliers(df: pl.DataFrame,
                       column: str = 'close',
                       method: str = 'iqr',
                       threshold: float = 3.0) -> pl.DataFrame:
        """移除异常值"""
        if column not in df.columns:
            return df
        
        if method == 'iqr':
            # 使用四分位数方法
            q1 = df[column].quantile(0.25)
            q3 = df[column].quantile(0.75)
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            
            df = df.filter(
                (pl.col(column) >= lower) & (pl.col(column) <= upper)
            )
            
        elif method == 'zscore':
            # 使用Z-score方法
            mean_val = df[column].mean()
            std_val = df[column].std()
            
            df = df.filter(
                (pl.col(column) - mean_val).abs() <= (threshold * std_val)
            )
        
        return df
    
    @staticmethod
    def validate_ohlc(df: pl.DataFrame) -> pl.DataFrame:
        """验证OHLC数据逻辑性"""
        if not all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            return df
        
        # 移除不符合OHLC逻辑的行
        df = df.filter(
            (pl.col('high') >= pl.col('open')) &
            (pl.col('high') >= pl.col('close')) &
            (pl.col('low') <= pl.col('open')) &
            (pl.col('low') <= pl.col('close')) &
            (pl.col('high') >= pl.col('low'))
        )
        
        return df
    
    @staticmethod
    def clean_pipeline(df: pl.DataFrame) -> pl.DataFrame:
        """标准清洗流程"""
        # 移除缺失值
        df = DataCleaner.remove_missing(df)
        
        # 验证OHLC逻辑
        df = DataCleaner.validate_ohlc(df)
        
        # 移除异常值(基于收盘价)
        df = DataCleaner.remove_outliers(df, 'close')
        
        # 按股票代码和时间排序
        if all(col in df.columns for col in ['symbol', 'time']):
            df = df.sort(['symbol', 'time'])
        
        return df
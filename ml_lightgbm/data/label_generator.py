#!/usr/bin/env python3
"""
标签生成器

功能：
1. 生成分类标签（涨跌、强弱势等）
2. 生成回归标签（未来收益率）
3. 支持多种时间窗口
4. 处理标签的时间对齐问题
"""

import polars as pl
import numpy as np
from typing import Dict, List, Optional, Tuple, Union
from enum import Enum


class LabelType(Enum):
    """标签类型枚举"""
    BINARY_RETURN = "binary_return"      # 二分类：涨跌
    MULTI_CLASS = "multi_class"          # 多分类：强涨、涨、跌、强跌  
    REGRESSION = "regression"            # 回归：未来收益率
    RANK = "rank"                        # 排名：相对排名百分位


class LabelGenerator:
    """
    标签生成器
    
    根据未来价格变化生成机器学习标签
    """
    
    def __init__(self):
        self.label_configs = {}
    
    def generate_return_labels(self, 
                              df: pl.DataFrame, 
                              price_col: str = 'close',
                              forward_periods: List[int] = [1, 3, 5, 10],
                              return_type: str = 'pct') -> pl.DataFrame:
        """
        生成未来收益率标签
        
        Args:
            df: 包含价格数据的DataFrame
            price_col: 价格列名
            forward_periods: 前瞻期数列表
            return_type: 收益率类型 ('pct', 'log')
            
        Returns:
            添加了收益率标签的DataFrame
        """
        result_df = df.clone()
        
        for period in forward_periods:
            if return_type == 'pct':
                # 计算百分比收益率
                future_return = (
                    df.select(pl.col(price_col).shift(-period).alias('future_price')) / 
                    df.select(pl.col(price_col).alias('current_price')) - 1
                ).select(pl.col('future_price').alias(f'return_{period}d'))
                
            elif return_type == 'log':
                # 计算对数收益率
                future_return = (
                    pl.col(price_col).shift(-period).log() - 
                    pl.col(price_col).log()
                ).alias(f'log_return_{period}d')
                future_return = df.select(future_return)
            
            # 合并到结果DataFrame
            result_df = result_df.with_columns(future_return.to_series().alias(f'return_{period}d'))
        
        return result_df
    
    def generate_binary_labels(self, 
                              df: pl.DataFrame,
                              return_columns: List[str],
                              threshold: float = 0.0) -> pl.DataFrame:
        """
        生成二分类标签
        
        Args:
            df: 包含收益率的DataFrame
            return_columns: 收益率列名列表
            threshold: 分类阈值
            
        Returns:
            添加了二分类标签的DataFrame
        """
        result_df = df.clone()
        
        for return_col in return_columns:
            if return_col in df.columns:
                # 生成二分类标签：1表示涨，0表示跌
                label_col = return_col.replace('return_', 'label_binary_')
                result_df = result_df.with_columns(
                    pl.when(pl.col(return_col) > threshold)
                    .then(1)
                    .otherwise(0)
                    .alias(label_col)
                )
        
        return result_df
    
    def generate_multi_class_labels(self, 
                                   df: pl.DataFrame,
                                   return_columns: List[str],
                                   thresholds: List[float] = [-0.02, -0.005, 0.005, 0.02]) -> pl.DataFrame:
        """
        生成多分类标签
        
        Args:
            df: 包含收益率的DataFrame  
            return_columns: 收益率列名列表
            thresholds: 分类阈值列表，用于划分不同类别
            
        Returns:
            添加了多分类标签的DataFrame
        """
        result_df = df.clone()
        
        for return_col in return_columns:
            if return_col in df.columns:
                label_col = return_col.replace('return_', 'label_multi_')
                
                # 创建多分类条件
                # 假设阈值为[-0.02, -0.005, 0.005, 0.02]
                # 则分类为：强跌(0), 跌(1), 平(2), 涨(3), 强涨(4)
                conditions = pl.col(return_col)
                
                label_expr = (
                    pl.when(conditions <= thresholds[0]).then(0)  # 强跌
                    .when(conditions <= thresholds[1]).then(1)    # 跌
                    .when(conditions <= thresholds[2]).then(2)    # 平
                    .when(conditions <= thresholds[3]).then(3)    # 涨
                    .otherwise(4)                                 # 强涨
                ).alias(label_col)
                
                result_df = result_df.with_columns(label_expr)
        
        return result_df
    
    def generate_rank_labels(self, 
                            df: pl.DataFrame,
                            return_columns: List[str],
                            cross_sectional: bool = True) -> pl.DataFrame:
        """
        生成排名标签
        
        Args:
            df: 包含收益率的DataFrame
            return_columns: 收益率列名列表  
            cross_sectional: 是否进行截面排名
            
        Returns:
            添加了排名标签的DataFrame
        """
        result_df = df.clone()
        
        for return_col in return_columns:
            if return_col in df.columns:
                label_col = return_col.replace('return_', 'label_rank_')
                
                if cross_sectional:
                    # 截面排名：在每个时间点对所有资产排名
                    # 这里简化处理，直接计算历史分位数
                    result_df = result_df.with_columns(
                        pl.col(return_col).rank(method='average').alias(f'{label_col}_raw')
                    )
                    
                    # 转换为百分位数
                    max_rank = result_df.select(pl.col(f'{label_col}_raw').max()).item()
                    result_df = result_df.with_columns(
                        (pl.col(f'{label_col}_raw') / max_rank).alias(label_col)
                    )
                    
                    # 删除临时列
                    result_df = result_df.drop(f'{label_col}_raw')
                else:
                    # 时间序列排名：基于历史分位数
                    result_df = result_df.with_columns(
                        pl.col(return_col).rank(method='average').alias(label_col)
                    )
        
        return result_df
    
    def generate_volatility_labels(self, 
                                  df: pl.DataFrame,
                                  price_col: str = 'close',
                                  window: int = 20) -> pl.DataFrame:
        """
        生成波动率标签
        
        Args:
            df: 包含价格数据的DataFrame
            price_col: 价格列名
            window: 计算窗口
            
        Returns:
            添加了波动率标签的DataFrame
        """
        # 计算收益率
        returns = df.select(
            (pl.col(price_col) / pl.col(price_col).shift(1) - 1).alias('returns')
        )
        
        # 计算滚动波动率
        volatility = returns.select(
            pl.col('returns').rolling_std(window).alias(f'volatility_{window}d')
        )
        
        # 合并到原DataFrame
        result_df = df.with_columns(volatility.to_series())
        
        return result_df
    
    def generate_all_labels(self, 
                           df: pl.DataFrame,
                           price_col: str = 'close',
                           forward_periods: List[int] = [1, 3, 5, 10],
                           label_types: List[LabelType] = None) -> pl.DataFrame:
        """
        生成所有类型的标签
        
        Args:
            df: 输入DataFrame
            price_col: 价格列名
            forward_periods: 前瞻期数
            label_types: 要生成的标签类型列表
            
        Returns:
            包含所有标签的DataFrame
        """
        if label_types is None:
            label_types = [LabelType.BINARY_RETURN, LabelType.REGRESSION]
        
        result_df = df.clone()
        
        # 1. 生成基础收益率
        result_df = self.generate_return_labels(
            result_df, price_col, forward_periods
        )
        
        return_columns = [f'return_{p}d' for p in forward_periods]
        
        # 2. 根据需要生成不同类型标签
        if LabelType.BINARY_RETURN in label_types:
            result_df = self.generate_binary_labels(result_df, return_columns)
        
        if LabelType.MULTI_CLASS in label_types:
            result_df = self.generate_multi_class_labels(result_df, return_columns)
        
        if LabelType.RANK in label_types:
            result_df = self.generate_rank_labels(result_df, return_columns)
        
        # 3. 生成波动率标签
        result_df = self.generate_volatility_labels(result_df, price_col)
        
        return result_df
    
    def clean_labels(self, df: pl.DataFrame, drop_na: bool = True) -> pl.DataFrame:
        """
        清理标签数据
        
        Args:
            df: 包含标签的DataFrame
            drop_na: 是否删除包含NA的行
            
        Returns:
            清理后的DataFrame
        """
        result_df = df.clone()
        
        if drop_na:
            # 删除标签为空的行
            label_columns = [col for col in df.columns if col.startswith('label_') or col.startswith('return_')]
            if label_columns:
                result_df = result_df.drop_nulls(subset=label_columns)
        
        # 移除最后几行（因为没有未来数据）
        # 这些行的标签会是null
        result_df = result_df.filter(pl.col('timestamp') < result_df['timestamp'].max())
        
        return result_df
    
    def split_by_time(self, 
                      df: pl.DataFrame,
                      train_ratio: float = 0.7,
                      val_ratio: float = 0.15) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
        """
        按时间顺序分割数据集
        
        Args:
            df: 输入DataFrame
            train_ratio: 训练集比例
            val_ratio: 验证集比例
            
        Returns:
            (训练集, 验证集, 测试集)
        """
        # 按时间排序
        df_sorted = df.sort('timestamp')
        
        n_total = len(df_sorted)
        n_train = int(n_total * train_ratio)
        n_val = int(n_total * val_ratio)
        
        train_df = df_sorted[:n_train]
        val_df = df_sorted[n_train:n_train + n_val]
        test_df = df_sorted[n_train + n_val:]
        
        print(f"数据分割完成:")
        print(f"  训练集: {len(train_df)} 条记录")
        print(f"  验证集: {len(val_df)} 条记录") 
        print(f"  测试集: {len(test_df)} 条记录")
        
        return train_df, val_df, test_df


if __name__ == "__main__":
    # 测试代码
    import random
    from datetime import datetime, timedelta
    
    # 创建测试数据
    n_rows = 1000
    start_date = datetime(2024, 1, 1)
    
    test_data = {
        'timestamp': [start_date + timedelta(hours=i) for i in range(n_rows)],
        'close': [100 + random.random() * 10 + i * 0.01 for i in range(n_rows)],
        'volume': [random.random() * 1000 for _ in range(n_rows)]
    }
    
    df = pl.DataFrame(test_data)
    
    # 测试标签生成
    generator = LabelGenerator()
    
    # 生成所有标签
    labeled_df = generator.generate_all_labels(
        df, 
        forward_periods=[1, 3, 5],
        label_types=[LabelType.BINARY_RETURN, LabelType.MULTI_CLASS, LabelType.REGRESSION]
    )
    
    print("生成的标签列:")
    label_columns = [col for col in labeled_df.columns if 'label_' in col or 'return_' in col]
    for col in label_columns:
        print(f"  {col}")
    
    # 清理并分割数据
    clean_df = generator.clean_labels(labeled_df)
    train_df, val_df, test_df = generator.split_by_time(clean_df)
    
    print(f"\n标签分布示例 (二分类标签):")
    if 'label_binary_1d' in clean_df.columns:
        label_counts = clean_df['label_binary_1d'].value_counts()
        print(label_counts)
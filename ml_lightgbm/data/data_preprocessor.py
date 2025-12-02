#!/usr/bin/env python3
"""
数据预处理器

功能：
1. 数据清洗和缺失值处理
2. 特征标准化和归一化
3. 异常值检测和处理
4. 特征选择和降维
"""

import polars as pl
import numpy as np
from typing import Dict, List, Optional, Tuple, Union, Any
from sklearn.preprocessing import StandardScaler, RobustScaler, MinMaxScaler
from sklearn.impute import SimpleImputer, KNNImputer
from sklearn.feature_selection import SelectKBest, f_classif, f_regression, mutual_info_classif
import warnings

warnings.filterwarnings('ignore')


class DataPreprocessor:
    """
    数据预处理器
    
    提供各种数据预处理功能
    """
    
    def __init__(self):
        self.scalers = {}
        self.imputers = {}
        self.feature_selectors = {}
        self.preprocessing_stats = {}
    
    def detect_missing_values(self, df: pl.DataFrame) -> Dict[str, float]:
        """
        检测缺失值
        
        Args:
            df: 输入DataFrame
            
        Returns:
            每列的缺失值比例
        """
        missing_stats = {}
        
        for col in df.columns:
            null_count = df[col].null_count()
            total_count = len(df)
            missing_ratio = null_count / total_count if total_count > 0 else 0
            missing_stats[col] = missing_ratio
        
        return missing_stats
    
    def handle_missing_values(self, 
                             df: pl.DataFrame,
                             method: str = 'forward_fill',
                             columns: Optional[List[str]] = None) -> pl.DataFrame:
        """
        处理缺失值
        
        Args:
            df: 输入DataFrame
            method: 处理方法 ('drop', 'forward_fill', 'backward_fill', 'mean', 'median', 'knn')
            columns: 要处理的列，None表示所有列
            
        Returns:
            处理后的DataFrame
        """
        if columns is None:
            columns = df.columns
        
        result_df = df.clone()
        
        if method == 'drop':
            # 删除包含缺失值的行
            result_df = result_df.drop_nulls(subset=columns)
            
        elif method == 'forward_fill':
            # 前向填充
            for col in columns:
                if col in result_df.columns:
                    result_df = result_df.with_columns(
                        pl.col(col).forward_fill().alias(col)
                    )
                    
        elif method == 'backward_fill':
            # 后向填充
            for col in columns:
                if col in result_df.columns:
                    result_df = result_df.with_columns(
                        pl.col(col).backward_fill().alias(col)
                    )
                    
        elif method == 'mean':
            # 均值填充
            for col in columns:
                if col in result_df.columns and result_df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]:
                    mean_val = result_df[col].mean()
                    result_df = result_df.with_columns(
                        pl.col(col).fill_null(mean_val).alias(col)
                    )
                    
        elif method == 'median':
            # 中位数填充
            for col in columns:
                if col in result_df.columns and result_df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]:
                    median_val = result_df[col].median()
                    result_df = result_df.with_columns(
                        pl.col(col).fill_null(median_val).alias(col)
                    )
        
        elif method == 'knn':
            # KNN填充（需要转换为pandas进行处理）
            numeric_columns = [col for col in columns if result_df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
            
            if numeric_columns:
                # 转换为pandas处理
                pandas_df = result_df.select(numeric_columns).to_pandas()
                
                # 使用KNN填充
                imputer = KNNImputer(n_neighbors=5)
                filled_data = imputer.fit_transform(pandas_df)
                
                # 转换回polars并更新
                filled_df = pl.DataFrame(filled_data, schema=numeric_columns)
                
                for i, col in enumerate(numeric_columns):
                    result_df = result_df.with_columns(
                        filled_df[col].alias(col)
                    )
        
        print(f"✅ 缺失值处理完成，方法: {method}")
        return result_df
    
    def detect_outliers(self, 
                       df: pl.DataFrame,
                       columns: Optional[List[str]] = None,
                       method: str = 'iqr',
                       threshold: float = 1.5) -> pl.DataFrame:
        """
        检测异常值
        
        Args:
            df: 输入DataFrame
            columns: 要检测的列
            method: 检测方法 ('iqr', 'zscore', 'quantile')
            threshold: 异常值阈值
            
        Returns:
            包含异常值标记的DataFrame
        """
        if columns is None:
            columns = [col for col in df.columns if df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
        
        result_df = df.clone()
        
        for col in columns:
            if col not in df.columns:
                continue
                
            if method == 'iqr':
                # IQR方法
                q1 = df[col].quantile(0.25)
                q3 = df[col].quantile(0.75)
                iqr = q3 - q1
                lower_bound = q1 - threshold * iqr
                upper_bound = q3 + threshold * iqr
                
                outlier_mask = (
                    (pl.col(col) < lower_bound) | 
                    (pl.col(col) > upper_bound)
                )
                
            elif method == 'zscore':
                # Z-score方法
                mean_val = df[col].mean()
                std_val = df[col].std()
                
                outlier_mask = (
                    ((pl.col(col) - mean_val) / std_val).abs() > threshold
                )
                
            elif method == 'quantile':
                # 分位数方法
                lower_quantile = (1 - threshold) / 2
                upper_quantile = 1 - lower_quantile
                
                lower_bound = df[col].quantile(lower_quantile)
                upper_bound = df[col].quantile(upper_quantile)
                
                outlier_mask = (
                    (pl.col(col) < lower_bound) | 
                    (pl.col(col) > upper_bound)
                )
            
            # 添加异常值标记列
            result_df = result_df.with_columns(
                outlier_mask.alias(f'{col}_outlier')
            )
        
        return result_df
    
    def handle_outliers(self, 
                       df: pl.DataFrame,
                       method: str = 'clip',
                       columns: Optional[List[str]] = None) -> pl.DataFrame:
        """
        处理异常值
        
        Args:
            df: 输入DataFrame（应该包含异常值标记）
            method: 处理方法 ('clip', 'remove', 'cap')
            columns: 要处理的列
            
        Returns:
            处理后的DataFrame
        """
        if columns is None:
            columns = [col for col in df.columns if not col.endswith('_outlier')]
        
        result_df = df.clone()
        
        for col in columns:
            outlier_col = f'{col}_outlier'
            if col not in df.columns or outlier_col not in df.columns:
                continue
            
            if method == 'clip':
                # 截断到正常范围
                q1 = df.filter(~pl.col(outlier_col))[col].quantile(0.25)
                q3 = df.filter(~pl.col(outlier_col))[col].quantile(0.75)
                
                result_df = result_df.with_columns(
                    pl.col(col).clip(q1, q3).alias(col)
                )
                
            elif method == 'remove':
                # 删除异常值行
                result_df = result_df.filter(~pl.col(outlier_col))
                
            elif method == 'cap':
                # 用边界值替换
                normal_data = df.filter(~pl.col(outlier_col))
                lower_bound = normal_data[col].quantile(0.05)
                upper_bound = normal_data[col].quantile(0.95)
                
                result_df = result_df.with_columns(
                    pl.when(pl.col(col) < lower_bound)
                    .then(lower_bound)
                    .when(pl.col(col) > upper_bound)
                    .then(upper_bound)
                    .otherwise(pl.col(col))
                    .alias(col)
                )
        
        # 删除异常值标记列
        outlier_columns = [col for col in result_df.columns if col.endswith('_outlier')]
        result_df = result_df.drop(outlier_columns)
        
        print(f"✅ 异常值处理完成，方法: {method}")
        return result_df
    
    def normalize_features(self, 
                          df: pl.DataFrame,
                          method: str = 'standard',
                          columns: Optional[List[str]] = None,
                          fit_data: Optional[pl.DataFrame] = None) -> pl.DataFrame:
        """
        特征标准化
        
        Args:
            df: 输入DataFrame
            method: 标准化方法 ('standard', 'robust', 'minmax')
            columns: 要标准化的列
            fit_data: 用于拟合scaler的数据，None表示使用df
            
        Returns:
            标准化后的DataFrame
        """
        if columns is None:
            columns = [col for col in df.columns if df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
        
        if fit_data is None:
            fit_data = df
        
        result_df = df.clone()
        
        # 选择scaler
        if method == 'standard':
            scaler = StandardScaler()
        elif method == 'robust':
            scaler = RobustScaler()
        elif method == 'minmax':
            scaler = MinMaxScaler()
        else:
            raise ValueError(f"不支持的标准化方法: {method}")
        
        # 转换为numpy进行标准化
        if columns:
            # 拟合scaler
            fit_array = fit_data.select(columns).to_numpy()
            scaler.fit(fit_array)
            
            # 转换数据
            transform_array = df.select(columns).to_numpy()
            scaled_array = scaler.transform(transform_array)
            
            # 更新DataFrame
            for i, col in enumerate(columns):
                result_df = result_df.with_columns(
                    pl.Series(scaled_array[:, i]).alias(col)
                )
            
            # 保存scaler用于后续预测
            self.scalers[method] = scaler
        
        print(f"✅ 特征标准化完成，方法: {method}, 处理列数: {len(columns)}")
        return result_df
    
    def select_features(self, 
                       df: pl.DataFrame,
                       target_column: str,
                       feature_columns: Optional[List[str]] = None,
                       method: str = 'univariate',
                       k: int = 20,
                       task_type: str = 'classification') -> Tuple[pl.DataFrame, List[str]]:
        """
        特征选择
        
        Args:
            df: 输入DataFrame
            target_column: 目标列名
            feature_columns: 特征列名，None表示自动选择
            method: 选择方法 ('univariate', 'correlation', 'variance')
            k: 选择的特征数量
            task_type: 任务类型 ('classification', 'regression')
            
        Returns:
            (选择后的DataFrame, 选中的特征列表)
        """
        if feature_columns is None:
            feature_columns = [col for col in df.columns 
                             if col != target_column and 
                             not col.startswith('timestamp') and
                             df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
        
        if method == 'univariate':
            # 单变量特征选择
            X = df.select(feature_columns).to_numpy()
            y = df[target_column].to_numpy()
            
            # 选择评分函数
            if task_type == 'classification':
                score_func = f_classif
            else:
                score_func = f_regression
            
            selector = SelectKBest(score_func=score_func, k=min(k, len(feature_columns)))
            X_selected = selector.fit_transform(X, y)
            
            # 获取选中的特征
            selected_indices = selector.get_support(indices=True)
            selected_features = [feature_columns[i] for i in selected_indices]
            
            self.feature_selectors['univariate'] = selector
            
        elif method == 'correlation':
            # 基于相关性的特征选择
            correlation_with_target = []
            
            for col in feature_columns:
                if col in df.columns and target_column in df.columns:
                    corr = df.select([pl.corr(col, target_column)]).item()
                    correlation_with_target.append((col, abs(corr) if corr is not None else 0))
            
            # 按相关性排序并选择top k
            correlation_with_target.sort(key=lambda x: x[1], reverse=True)
            selected_features = [col for col, _ in correlation_with_target[:k]]
            
        elif method == 'variance':
            # 基于方差的特征选择
            variances = []
            
            for col in feature_columns:
                if col in df.columns:
                    var = df[col].var()
                    variances.append((col, var if var is not None else 0))
            
            # 按方差排序并选择top k
            variances.sort(key=lambda x: x[1], reverse=True)
            selected_features = [col for col, _ in variances[:k]]
        
        else:
            raise ValueError(f"不支持的特征选择方法: {method}")
        
        # 创建选择后的DataFrame
        selected_columns = selected_features + [target_column, 'timestamp']
        selected_columns = [col for col in selected_columns if col in df.columns]
        result_df = df.select(selected_columns)
        
        print(f"✅ 特征选择完成，方法: {method}, 选择了 {len(selected_features)} 个特征")
        return result_df, selected_features
    
    def create_lag_features(self, 
                           df: pl.DataFrame,
                           columns: List[str],
                           lags: List[int] = [1, 2, 3, 5, 10]) -> pl.DataFrame:
        """
        创建滞后特征
        
        Args:
            df: 输入DataFrame
            columns: 要创建滞后特征的列
            lags: 滞后期数列表
            
        Returns:
            包含滞后特征的DataFrame
        """
        result_df = df.clone()
        
        for col in columns:
            if col not in df.columns:
                continue
                
            for lag in lags:
                lag_col = f'{col}_lag_{lag}'
                result_df = result_df.with_columns(
                    pl.col(col).shift(lag).alias(lag_col)
                )
        
        print(f"✅ 滞后特征创建完成，处理了 {len(columns)} 列，{len(lags)} 个滞后期")
        return result_df
    
    def create_rolling_features(self, 
                               df: pl.DataFrame,
                               columns: List[str],
                               windows: List[int] = [5, 10, 20],
                               functions: List[str] = ['mean', 'std', 'min', 'max']) -> pl.DataFrame:
        """
        创建滚动窗口特征
        
        Args:
            df: 输入DataFrame
            columns: 要处理的列
            windows: 窗口大小列表
            functions: 滚动函数列表
            
        Returns:
            包含滚动特征的DataFrame
        """
        result_df = df.clone()
        
        for col in columns:
            if col not in df.columns:
                continue
                
            for window in windows:
                for func in functions:
                    feature_col = f'{col}_rolling_{window}_{func}'
                    
                    if func == 'mean':
                        result_df = result_df.with_columns(
                            pl.col(col).rolling_mean(window).alias(feature_col)
                        )
                    elif func == 'std':
                        result_df = result_df.with_columns(
                            pl.col(col).rolling_std(window).alias(feature_col)
                        )
                    elif func == 'min':
                        result_df = result_df.with_columns(
                            pl.col(col).rolling_min(window).alias(feature_col)
                        )
                    elif func == 'max':
                        result_df = result_df.with_columns(
                            pl.col(col).rolling_max(window).alias(feature_col)
                        )
        
        print(f"✅ 滚动特征创建完成，处理了 {len(columns)} 列")
        return result_df
    
    def preprocess_pipeline(self, 
                           df: pl.DataFrame,
                           target_column: str,
                           steps: List[str] = ['missing', 'outliers', 'normalize', 'features']) -> pl.DataFrame:
        """
        完整的预处理流水线
        
        Args:
            df: 输入DataFrame
            target_column: 目标列名
            steps: 预处理步骤列表
            
        Returns:
            预处理后的DataFrame
        """
        result_df = df.clone()
        
        print("🚀 开始数据预处理流水线...")
        
        if 'missing' in steps:
            # 处理缺失值
            missing_stats = self.detect_missing_values(result_df)
            high_missing_cols = [col for col, ratio in missing_stats.items() if ratio > 0.5]
            if high_missing_cols:
                print(f"⚠️ 发现高缺失率列: {high_missing_cols}")
            
            result_df = self.handle_missing_values(result_df, method='forward_fill')
        
        if 'outliers' in steps:
            # 处理异常值
            result_df = self.detect_outliers(result_df)
            result_df = self.handle_outliers(result_df, method='clip')
        
        if 'features' in steps:
            # 特征工程
            numeric_columns = [col for col in result_df.columns 
                             if col != target_column and 
                             not col.startswith('timestamp') and
                             result_df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]][:10]  # 限制数量避免过多特征
            
            result_df = self.create_lag_features(result_df, numeric_columns[:5], lags=[1, 2, 3])
            result_df = self.create_rolling_features(result_df, numeric_columns[:5], windows=[5, 10])
        
        if 'normalize' in steps:
            # 标准化
            feature_columns = [col for col in result_df.columns 
                             if col != target_column and 
                             not col.startswith('timestamp') and
                             result_df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
            
            result_df = self.normalize_features(result_df, method='standard', columns=feature_columns)
        
        print("✅ 数据预处理流水线完成")
        return result_df


if __name__ == "__main__":
    # 测试代码
    import random
    from datetime import datetime, timedelta
    
    # 创建测试数据
    n_rows = 1000
    start_date = datetime(2024, 1, 1)
    
    test_data = {
        'timestamp': [start_date + timedelta(hours=i) for i in range(n_rows)],
        'feature1': [random.random() * 100 + i * 0.1 for i in range(n_rows)],
        'feature2': [random.random() * 50 - 25 for _ in range(n_rows)],
        'feature3': [random.random() * 10 for _ in range(n_rows)],
        'target': [random.randint(0, 1) for _ in range(n_rows)]
    }
    
    # 添加一些缺失值和异常值
    for i in range(0, n_rows, 100):
        test_data['feature1'][i] = None
        if i % 200 == 0:
            test_data['feature2'][i] = random.random() * 1000  # 异常值
    
    df = pl.DataFrame(test_data)
    
    # 测试预处理器
    preprocessor = DataPreprocessor()
    
    # 运行完整流水线
    processed_df = preprocessor.preprocess_pipeline(
        df, 
        target_column='target',
        steps=['missing', 'outliers', 'features', 'normalize']
    )
    
    print(f"\n原始数据形状: {df.shape}")
    print(f"处理后数据形状: {processed_df.shape}")
    print(f"新增特征数: {processed_df.shape[1] - df.shape[1]}")
    
    # 特征选择测试
    selected_df, selected_features = preprocessor.select_features(
        processed_df, 
        target_column='target',
        k=10,
        task_type='classification'
    )
    
    print(f"\n特征选择后形状: {selected_df.shape}")
    print(f"选中的特征: {selected_features[:5]}...")  # 显示前5个
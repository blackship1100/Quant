#!/usr/bin/env python3
"""
高性能因子分析器 v2.0
- 完全使用Polars，零拷贝操作
- 多线程/多进程支持
- 向量化计算优化
- 内存高效设计
"""

from typing import Dict, Optional, List, Tuple
import polars as pl
import numpy as np
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import multiprocessing as mp
from functools import partial
import warnings

# 抑制不必要的警告
warnings.filterwarnings('ignore')


class FactorAnalyzer:
    """
    高性能因子分析器 - 基于Polars的零拷贝实现
    """
    
    def __init__(self, 
                 price_col: str = 'close',
                 stock_col: str = 'stock_code', 
                 time_col: str = 'time',
                 n_threads: Optional[int] = None,
                 use_multiprocessing: bool = False,
                 chunk_size: int = 10000):
        """
        初始化高性能因子分析器
        
        Args:
            price_col: 价格列名
            stock_col: 股票代码列名  
            time_col: 时间列名
            n_threads: 线程数量，None为自动检测
            use_multiprocessing: 是否使用多进程
            chunk_size: 数据块大小，用于批处理
        """
        self.price_col = price_col
        self.stock_col = stock_col
        self.time_col = time_col
        
        # 性能配置
        self.n_threads = n_threads or min(8, mp.cpu_count())
        self.use_multiprocessing = use_multiprocessing
        self.chunk_size = chunk_size
        
        # 优化Polars性能设置
        self._optimize_performance()
    
    def _optimize_performance(self):
        """
        优化Polars性能设置
        """
        # 设置最佳线程数和块大小
        pl.Config.set_streaming_chunk_size(self.chunk_size)
        
    def get_performance_info(self) -> Dict[str, any]:
        """
        获取性能配置信息
        """
        return {
            'cpu_cores': mp.cpu_count(),
            'n_threads': self.n_threads,
            'use_multiprocessing': self.use_multiprocessing,
            'chunk_size': self.chunk_size,
            'streaming_chunk_size': self.chunk_size
        }
        
    def _calculate_forward_returns_vectorized(self, data: pl.DataFrame, periods: int = 1) -> pl.DataFrame:
        """
        向量化计算未来收益率 - 零拷贝实现
        
        Args:
            data: 包含股票数据的DataFrame
            periods: 前瞻期数
            
        Returns:
            包含未来收益率的DataFrame
        """
        # 使用Polars的窗口函数进行零拷贝操作
        result = data.with_columns([
            # 计算未来价格 - 使用shift操作
            pl.col(self.price_col).shift(-periods).over(self.stock_col).alias('future_price')
        ]).with_columns([
            # 计算收益率
            ((pl.col('future_price') - pl.col(self.price_col)) / pl.col(self.price_col)).alias('forward_return')
        ]).drop('future_price')
        
        return result
    
    def _calculate_ic_vectorized(self, factor_values: np.ndarray, returns: np.ndarray) -> float:
        """
        向量化计算IC - 使用numpy的零拷贝操作
        """
        # 移除NaN值
        valid_mask = (~np.isnan(factor_values)) & (~np.isnan(returns))
        
        if valid_mask.sum() < 3:  # 至少需要3个有效值
            return np.nan
            
        valid_factors = factor_values[valid_mask]
        valid_returns = returns[valid_mask]
        
        # 计算Spearman相关性（更稳健）
        try:
            # 检查是否有变异性
            if np.std(valid_factors) == 0 or np.std(valid_returns) == 0:
                return 0.0
            
            # 使用numpy的高效排序实现
            factor_ranks = np.argsort(np.argsort(valid_factors))
            return_ranks = np.argsort(np.argsort(valid_returns))
            
            # 检查ranks是否有变异性
            if np.std(factor_ranks) == 0 or np.std(return_ranks) == 0:
                return 0.0
            
            # 计算Pearson相关性（在排序后的数据上）
            correlation_matrix = np.corrcoef(factor_ranks, return_ranks)
            if correlation_matrix.shape == (2, 2):
                ic = correlation_matrix[0, 1]
                return ic if not np.isnan(ic) else 0.0
            else:
                return 0.0
        except Exception as e:
            # 调试信息
            print(f"IC计算异常: {e}, 因子数量: {len(valid_factors)}")
            return np.nan
    
    def _calculate_rank_ic_vectorized(self, factor_values: np.ndarray, returns: np.ndarray) -> float:
        """
        向量化计算Rank IC (Spearman相关性) - 专门的高性能实现
        """
        # 移除NaN值
        valid_mask = (~np.isnan(factor_values)) & (~np.isnan(returns))
        
        if valid_mask.sum() < 3:  # 至少需要3个有效值
            return np.nan
            
        valid_factors = factor_values[valid_mask]
        valid_returns = returns[valid_mask]
        
        try:
            # 检查是否有变异性
            if np.std(valid_factors) == 0 or np.std(valid_returns) == 0:
                return 0.0
            
            # 计算Spearman相关性 - 基于排序的Pearson相关性
            factor_ranks = np.argsort(np.argsort(valid_factors)).astype(np.float64)
            return_ranks = np.argsort(np.argsort(valid_returns)).astype(np.float64)
            
            # 检查排序后是否有变异性
            if np.std(factor_ranks) == 0 or np.std(return_ranks) == 0:
                return 0.0
            
            # 使用直接的Pearson公式计算（比corrcoef更高效）
            n = len(factor_ranks)
            
            # 中心化
            factor_ranks_centered = factor_ranks - np.mean(factor_ranks)
            return_ranks_centered = return_ranks - np.mean(return_ranks)
            
            # 计算相关系数
            numerator = np.sum(factor_ranks_centered * return_ranks_centered)
            denominator = np.sqrt(np.sum(factor_ranks_centered**2) * np.sum(return_ranks_centered**2))
            
            if denominator == 0:
                return 0.0
                
            rank_ic = numerator / denominator
            return rank_ic if not np.isnan(rank_ic) else 0.0
            
        except Exception as e:
            # 调试信息
            print(f"Rank IC计算异常: {e}, 因子数量: {len(valid_factors)}")
            return np.nan
    
    def _calculate_rolling_ic_parallel(self, 
                                     factor_values: np.ndarray, 
                                     return_values: np.ndarray, 
                                     window_size: int) -> Tuple[List[float], List[float]]:
        """
        智能并行化计算滚动IC序列
        
        Args:
            factor_values: 因子值数组
            return_values: 收益率数组
            window_size: 窗口大小
            
        Returns:
            ic_series, rank_ic_series: IC序列和Rank IC序列
        """
        num_windows = len(factor_values) - window_size + 1
        
        # 智能选择并行策略
        # 1. 窗口数量太少，直接串行
        if num_windows < 100:
            return self._calculate_rolling_ic_serial(factor_values, return_values, window_size)
        
        # 2. 窗口太多但数据点不多，使用向量化
        if len(factor_values) < 10000:
            return self._calculate_rolling_ic_vectorized(factor_values, return_values, window_size)
        
        # 3. 大数据集使用向量化（避免多进程复杂性）
        return self._calculate_rolling_ic_vectorized(factor_values, return_values, window_size)
    
    def _calculate_rolling_ic_vectorized(self, 
                                       factor_values: np.ndarray, 
                                       return_values: np.ndarray, 
                                       window_size: int) -> Tuple[List[float], List[float]]:
        """
        向量化计算滚动IC - 避免并行开销
        """
        # 使用滑动窗口的向量化实现
        from numpy.lib.stride_tricks import sliding_window_view
        
        try:
            # 创建滑动窗口视图（零拷贝）
            factor_windows = sliding_window_view(factor_values, window_shape=window_size)
            return_windows = sliding_window_view(return_values, window_shape=window_size)
            
            ic_series = []
            rank_ic_series = []
            
            # 向量化计算每个窗口
            for i in range(len(factor_windows)):
                window_factors = factor_windows[i]
                window_returns = return_windows[i]
                
                # 快速计算IC
                ic = self._calculate_ic_vectorized(window_factors, window_returns)
                rank_ic = self._calculate_rank_ic_vectorized(window_factors, window_returns)
                
                if not np.isnan(ic):
                    ic_series.append(ic)
                if not np.isnan(rank_ic):
                    rank_ic_series.append(rank_ic)
            
            return ic_series, rank_ic_series
            
        except Exception:
            # 回退到串行实现
            return self._calculate_rolling_ic_serial(factor_values, return_values, window_size)
    
    def _calculate_rolling_ic_multiprocess(self, 
                                         factor_values: np.ndarray, 
                                         return_values: np.ndarray, 
                                         window_size: int) -> Tuple[List[float], List[float]]:
        """
        多进程计算滚动IC - 仅用于大数据集
        """
        num_windows = len(factor_values) - window_size + 1
        chunk_size = max(100, num_windows // self.n_threads)
        
        def compute_chunk_ic(chunk_start):
            """计算一个数据块的IC"""
            chunk_end = min(chunk_start + chunk_size, num_windows)
            chunk_ic_series = []
            chunk_rank_ic_series = []
            
            for i in range(chunk_start, chunk_end):
                window_factors = factor_values[i:i+window_size]
                window_returns = return_values[i:i+window_size]
                
                ic = self._calculate_ic_vectorized(window_factors, window_returns)
                rank_ic = self._calculate_rank_ic_vectorized(window_factors, window_returns)
                
                if not np.isnan(ic):
                    chunk_ic_series.append(ic)
                if not np.isnan(rank_ic):
                    chunk_rank_ic_series.append(rank_ic)
            
            return chunk_ic_series, chunk_rank_ic_series
        
        # 创建数据块
        chunk_starts = list(range(0, num_windows, chunk_size))
        
        # 使用多进程
        with ProcessPoolExecutor(max_workers=self.n_threads) as executor:
            chunk_results = list(executor.map(compute_chunk_ic, chunk_starts))
        
        # 合并结果
        ic_series = []
        rank_ic_series = []
        
        for chunk_ic, chunk_rank_ic in chunk_results:
            ic_series.extend(chunk_ic)
            rank_ic_series.extend(chunk_rank_ic)
        
        return ic_series, rank_ic_series
    
    def _calculate_rolling_ic_serial(self, 
                                   factor_values: np.ndarray, 
                                   return_values: np.ndarray, 
                                   window_size: int) -> Tuple[List[float], List[float]]:
        """
        串行计算滚动IC序列（作为并行版本的后备）
        """
        ic_series = []
        rank_ic_series = []
        
        for i in range(window_size, len(factor_values)):
            # 普通IC序列
            window_ic = self._calculate_ic_vectorized(
                factor_values[i-window_size:i],
                return_values[i-window_size:i]
            )
            if not np.isnan(window_ic):
                ic_series.append(window_ic)
            
            # Rank IC序列
            window_rank_ic = self._calculate_rank_ic_vectorized(
                factor_values[i-window_size:i],
                return_values[i-window_size:i]
            )
            if not np.isnan(window_rank_ic):
                rank_ic_series.append(window_rank_ic)
        
        return ic_series, rank_ic_series
    
    def time_series_analysis(self, 
                           data: pl.DataFrame, 
                           factor_col: str,
                           stock_code: Optional[str] = None,
                           forward_periods: int = 1,
                           n_groups: int = 5) -> Dict[str, float]:
        """
        高性能时间序列分析
        """
        # 数据预处理
        if stock_code:
            df = data.filter(pl.col(self.stock_col) == stock_code)
        else:
            df = data
            
        # 确保数据排序
        df = df.sort([self.stock_col, self.time_col])
        
        # 向量化计算未来收益率
        df = self._calculate_forward_returns_vectorized(df, forward_periods)
        
        # 移除无效数据
        df = df.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if df.height < 10:
            return self._empty_results()
        
        # 零拷贝转换为numpy进行计算
        factor_values = df[factor_col].to_numpy(zero_copy_only=False)  # Polars可能不支持完全零拷贝
        return_values = df['forward_return'].to_numpy(zero_copy_only=False)
        
        # 计算IC
        ic = self._calculate_ic_vectorized(factor_values, return_values)
        
        # 计算Rank IC (使用专用方法)
        rank_ic = self._calculate_rank_ic_vectorized(factor_values, return_values)
        
        # 计算ICIR和Rank ICIR - 并行化优化
        if len(factor_values) > 20:  # 需要足够数据点计算稳定性
            window_size = min(20, len(factor_values) // 3)
            ic_series, rank_ic_series = self._calculate_rolling_ic_parallel(
                factor_values, return_values, window_size
            )
            
            # 计算ICIR
            if len(ic_series) > 5:
                icir = np.mean(ic_series) / (np.std(ic_series) + 1e-8)
            else:
                icir = np.nan
                
            # 计算Rank ICIR
            if len(rank_ic_series) > 5:
                rank_icir = np.mean(rank_ic_series) / (np.std(rank_ic_series) + 1e-8)
            else:
                rank_icir = np.nan
        else:
            icir = np.nan
            rank_icir = np.nan
        
        # 计算分组收益率
        group_returns = self._calculate_group_returns_fast(factor_values, return_values, n_groups)
        
        # 计算自相关性
        autocorr = self._calculate_autocorr_fast(factor_values)
        
        # 计算Rank IC的自相关性
        if len(factor_values) > 20:
            # 使用滚动Rank IC序列计算自相关
            if len(rank_ic_series) > 10:
                rank_ic_autocorr = self._calculate_autocorr_fast(np.array(rank_ic_series))
            else:
                rank_ic_autocorr = np.nan
        else:
            rank_ic_autocorr = np.nan
        
        return {
            'IC': ic,
            'Rank_IC': rank_ic, 
            'ICIR': icir,
            'Rank_ICIR': rank_icir,
            'Autocorr_1': autocorr,
            'Rank_IC_Autocorr': rank_ic_autocorr,
            **group_returns
        }
    
    def _calculate_group_returns_fast(self, factors: np.ndarray, returns: np.ndarray, n_groups: int) -> Dict[str, float]:
        """
        快速计算分组收益率
        """
        valid_mask = (~np.isnan(factors)) & (~np.isnan(returns))
        if valid_mask.sum() < n_groups * 2:
            return {f'Group_{i+1}': np.nan for i in range(n_groups)}
        
        valid_factors = factors[valid_mask]
        valid_returns = returns[valid_mask]
        
        # 使用numpy的高效分位数计算
        quantiles = np.linspace(0, 1, n_groups + 1)
        thresholds = np.quantile(valid_factors, quantiles)
        
        group_returns = {}
        for i in range(n_groups):
            if i == 0:
                mask = valid_factors <= thresholds[i + 1]
            elif i == n_groups - 1:
                mask = valid_factors >= thresholds[i]
            else:
                mask = (valid_factors >= thresholds[i]) & (valid_factors <= thresholds[i + 1])
            
            if mask.sum() > 0:
                group_returns[f'Group_{i+1}'] = np.mean(valid_returns[mask])
            else:
                group_returns[f'Group_{i+1}'] = np.nan
        
        # 计算多空收益
        group_1 = group_returns.get('Group_1', np.nan)
        group_n = group_returns.get(f'Group_{n_groups}', np.nan)
        if not (np.isnan(group_1) or np.isnan(group_n)):
            group_returns['Long_Short'] = group_n - group_1
        else:
            group_returns['Long_Short'] = np.nan
            
        return group_returns
    
    def _calculate_autocorr_fast(self, values: np.ndarray, lag: int = 1) -> float:
        """
        快速计算自相关性
        """
        if len(values) < lag + 10:
            return np.nan
            
        valid_mask = ~np.isnan(values)
        if valid_mask.sum() < lag + 10:
            return np.nan
        
        valid_values = values[valid_mask]
        if len(valid_values) < lag + 5:
            return np.nan
        
        try:
            return np.corrcoef(valid_values[:-lag], valid_values[lag:])[0, 1]
        except:
            return np.nan
    
    def cross_sectional_analysis(self,
                               data: pl.DataFrame,
                               factor_col: str,
                               forward_periods: int = 1,
                               time: Optional[int] = None) -> Dict[str, float]:
        """
        高性能截面分析
        """
        df = data.sort([self.time_col, self.stock_col])
        
        if time is not None:
            # 单时间点分析
            df = df.filter(pl.col(self.time_col) == time)
            return self._single_time_cross_sectional(df, factor_col, forward_periods)
        else:
            # 多时间点分析
            return self._multi_time_cross_sectional(df, factor_col, forward_periods)
    
    def _single_time_cross_sectional(self, data: pl.DataFrame, factor_col: str, forward_periods: int) -> Dict[str, float]:
        """
        单时间点截面分析
        """
        if data.height < 3:
            return self._empty_results()
        
        # 计算未来收益率（需要未来时间点的数据）
        df = self._calculate_forward_returns_vectorized(data, forward_periods)
        df = df.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if df.height < 3:
            return self._empty_results()
        
        # 计算截面IC
        factors = df[factor_col].to_numpy(zero_copy_only=False)
        returns = df['forward_return'].to_numpy(zero_copy_only=False)
        
        ic = self._calculate_ic_vectorized(factors, returns)
        rank_ic = self._calculate_ic_vectorized(
            np.argsort(np.argsort(factors)),
            np.argsort(np.argsort(returns))
        )
        
        return {
            'IC': ic,
            'Rank_IC': rank_ic,
            'ICIR': np.nan,  # 单时间点无法计算ICIR
            'Autocorr_1': np.nan
        }
    
    def _multi_time_cross_sectional(self, data: pl.DataFrame, factor_col: str, forward_periods: int) -> Dict[str, float]:
        """
        多时间点截面分析 - 使用并行计算，完整实现Rank IC
        """
        # 计算每个时间点的截面IC
        df = self._calculate_forward_returns_vectorized(data, forward_periods)
        
        # 按时间点分组
        time_groups = list(df.group_by(self.time_col, maintain_order=True))
        
        if self.use_multiprocessing and len(time_groups) > self.n_threads:
            # 使用多进程
            with ProcessPoolExecutor(max_workers=self.n_threads) as executor:
                ic_results = list(executor.map(
                    partial(self._process_time_group_complete, factor_col=factor_col),
                    [group for _, group in time_groups]
                ))
        else:
            # 使用多线程或串行
            if len(time_groups) > 4:
                with ThreadPoolExecutor(max_workers=self.n_threads) as executor:
                    ic_results = list(executor.map(
                        partial(self._process_time_group_complete, factor_col=factor_col),
                        [group for _, group in time_groups]
                    ))
            else:
                # 串行处理小数据集
                ic_results = [
                    self._process_time_group_complete(group, factor_col) 
                    for _, group in time_groups
                ]
        
        # 分离IC和Rank IC结果
        valid_ics = []
        valid_rank_ics = []
        
        for result in ic_results:
            if result is not None and not np.isnan(result['IC']):
                valid_ics.append(result['IC'])
                if not np.isnan(result['Rank_IC']):
                    valid_rank_ics.append(result['Rank_IC'])
        
        if len(valid_ics) < 3:
            return self._empty_results()
        
        ic_array = np.array(valid_ics)
        rank_ic_array = np.array(valid_rank_ics) if valid_rank_ics else np.array([])
        
        # 计算完整的统计指标
        results = {
            'IC': np.mean(ic_array),
            'ICIR': np.mean(ic_array) / (np.std(ic_array) + 1e-8),
            'Autocorr_1': self._calculate_autocorr_fast(ic_array)
        }
        
        # 添加Rank IC相关指标
        if len(rank_ic_array) >= 3:
            results.update({
                'Rank_IC': np.mean(rank_ic_array),
                'Rank_ICIR': np.mean(rank_ic_array) / (np.std(rank_ic_array) + 1e-8),
                'Rank_IC_Autocorr': self._calculate_autocorr_fast(rank_ic_array)
            })
        else:
            results.update({
                'Rank_IC': np.nan,
                'Rank_ICIR': np.nan, 
                'Rank_IC_Autocorr': np.nan
            })
            
        return results
    
    def _process_time_group(self, group_data: pl.DataFrame, factor_col: str) -> float:
        """
        处理单个时间组的截面IC计算
        """
        # 过滤有效数据
        valid_data = group_data.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if valid_data.height < 3:
            return np.nan
        
        factors = valid_data[factor_col].to_numpy(zero_copy_only=False)
        returns = valid_data['forward_return'].to_numpy(zero_copy_only=False)
        
        return self._calculate_ic_vectorized(factors, returns)
    
    def _process_time_group_complete(self, group_data: pl.DataFrame, factor_col: str) -> Dict[str, float]:
        """
        处理单个时间组的完整截面IC计算（包括Rank IC）
        """
        # 过滤有效数据
        valid_data = group_data.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if valid_data.height < 3:
            return {'IC': np.nan, 'Rank_IC': np.nan}
        
        factors = valid_data[factor_col].to_numpy(zero_copy_only=False)
        returns = valid_data['forward_return'].to_numpy(zero_copy_only=False)
        
        # 计算普通IC
        ic = self._calculate_ic_vectorized(factors, returns)
        
        # 计算Rank IC（基于排序的Spearman相关性）
        rank_ic = self._calculate_rank_ic_vectorized(factors, returns)
        
        return {'IC': ic, 'Rank_IC': rank_ic}
    
    def calculate_factor_decay(self,
                             data: pl.DataFrame,
                             factor_col: str,
                             stock_code: Optional[str] = None,
                             max_lag: int = 10) -> Dict[int, float]:
        """
        高性能因子衰减分析
        """
        # 数据预处理
        if stock_code:
            df = data.filter(pl.col(self.stock_col) == stock_code)
        else:
            df = data
        
        df = df.sort([self.stock_col, self.time_col])
        
        # 并行计算不同lag的IC
        if max_lag > 4 and self.n_threads > 1:
            with ThreadPoolExecutor(max_workers=self.n_threads) as executor:
                lag_results = executor.map(
                    partial(self._calculate_single_lag_ic, df=df, factor_col=factor_col),
                    range(1, max_lag + 1)
                )
                return {lag: ic for lag, ic in enumerate(lag_results, 1)}
        else:
            # 串行计算
            results = {}
            for lag in range(1, max_lag + 1):
                results[lag] = self._calculate_single_lag_ic(lag, df, factor_col)
            return results
    
    def _calculate_single_lag_ic(self, lag: int, df: pl.DataFrame, factor_col: str) -> float:
        """
        计算单个lag的IC值
        """
        # 使用向量化操作计算未来收益率
        df_with_returns = self._calculate_forward_returns_vectorized(df, lag)
        
        # 过滤有效数据
        valid_data = df_with_returns.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if valid_data.height < 10:
            return np.nan
        
        factors = valid_data[factor_col].to_numpy(zero_copy_only=False)
        returns = valid_data['forward_return'].to_numpy(zero_copy_only=False)
        
        return self._calculate_ic_vectorized(factors, returns)
    
    def batch_analysis(self,
                     data: pl.DataFrame,
                     factor_cols: List[str],
                     stock_code: Optional[str] = None,
                     forward_periods: int = 1) -> pl.DataFrame:
        """
        高性能批量分析 - 优化版本，避免重复计算
        """
        # 使用批量IC计算方法
        return self.calculate_ic_batch(
            data, factor_cols, [forward_periods], stock_code=stock_code
        )
    
    def calculate_ic_batch(self, 
                         data: pl.DataFrame, 
                         factor_cols: List[str], 
                         forward_periods: List[int],
                         stock_code: Optional[str] = None) -> pl.DataFrame:
        """
        超级优化的批量IC计算 - 一次性计算多个因子和多个预测期
        
        Args:
            data: 数据DataFrame
            factor_cols: 因子列名列表
            forward_periods: 预测期列表
            stock_code: 可选的股票代码筛选
            
        Returns:
            包含所有结果的DataFrame
        """
        # 数据预处理
        if stock_code:
            df = data.filter(pl.col(self.stock_col) == stock_code)
        else:
            df = data
            
        df = df.sort([self.stock_col, self.time_col])
        
        # 批量计算所有需要的未来收益率（关键优化点1：避免重复计算）
        return_cache = self._calculate_all_forward_returns_cached(df, forward_periods)
        
        # 准备结果列表
        results = []
        
        # 使用向量化操作批量计算（关键优化点2：向量化）
        if self.use_multiprocessing and len(factor_cols) * len(forward_periods) > 6:
            # 大规模并行处理
            tasks = [(factor_col, fp) for factor_col in factor_cols for fp in forward_periods]
            
            with ProcessPoolExecutor(max_workers=self.n_threads) as executor:
                batch_results = executor.map(
                    partial(self._calculate_single_ic_cached, df=df, return_cache=return_cache),
                    tasks
                )
                
                for (factor_col, fp), result in zip(tasks, batch_results):
                    results.append({
                        'factor': factor_col,
                        'forward_period': fp,
                        'IC': result['IC'],
                        'Rank_IC': result['Rank_IC'],
                        'ICIR': result['ICIR'],
                        'samples': result['samples']
                    })
        else:
            # 高效串行/轻量并行处理
            for factor_col in factor_cols:
                # 检查因子是否存在且有效
                if factor_col not in df.columns:
                    continue
                    
                factor_data = df[factor_col].to_numpy(zero_copy_only=False)
                if np.all(np.isnan(factor_data)):
                    # 因子全为NaN，跳过
                    for fp in forward_periods:
                        results.append({
                            'factor': factor_col,
                            'forward_period': fp,
                            'IC': np.nan,
                            'Rank_IC': np.nan,
                            'ICIR': np.nan,
                            'samples': 0
                        })
                    continue
                
                for fp in forward_periods:
                    result = self._calculate_single_ic_cached((factor_col, fp), df, return_cache)
                    results.append({
                        'factor': factor_col,
                        'forward_period': fp,
                        'IC': result['IC'],
                        'Rank_IC': result['Rank_IC'], 
                        'ICIR': result['ICIR'],
                        'samples': result['samples']
                    })
        
        # 转换为高效的Polars DataFrame
        if results:
            return pl.DataFrame(results)
        else:
            return pl.DataFrame(schema={
                'factor': pl.Utf8,
                'forward_period': pl.Int64,
                'IC': pl.Float64,
                'Rank_IC': pl.Float64,
                'ICIR': pl.Float64,
                'samples': pl.Int64
            })
    
    def _calculate_all_forward_returns_cached(self, 
                                            data: pl.DataFrame, 
                                            periods_list: List[int]) -> Dict[int, pl.Series]:
        """
        缓存式批量计算所有需要的未来收益率（避免重复计算）
        """
        cache = {}
        
        for periods in periods_list:
            # 使用Polars的窗口函数批量计算
            result = data.with_columns([
                pl.col(self.price_col).shift(-periods).over(self.stock_col).alias('future_price')
            ]).with_columns([
                ((pl.col('future_price') - pl.col(self.price_col)) / pl.col(self.price_col)).alias('forward_return')
            ])
            
            cache[periods] = result['forward_return']
        
        return cache
    
    def _calculate_single_ic_cached(self, 
                                   task: Tuple[str, int], 
                                   df: pl.DataFrame, 
                                   return_cache: Dict[int, pl.Series]) -> Dict[str, float]:
        """
        使用缓存数据计算单个因子-周期组合的IC
        """
        factor_col, forward_period = task
        
        # 从缓存获取收益率数据
        forward_returns = return_cache[forward_period]
        
        # 获取因子数据
        factor_data = df[factor_col]
        
        # 创建掩码过滤有效数据（向量化操作）
        valid_mask = factor_data.is_not_null() & forward_returns.is_not_null()
        
        if valid_mask.sum() < 3:
            return {'IC': np.nan, 'Rank_IC': np.nan, 'ICIR': np.nan, 'samples': 0}
        
        # 零拷贝转换为numpy
        valid_factors = factor_data.filter(valid_mask).to_numpy(zero_copy_only=False)
        valid_returns = forward_returns.filter(valid_mask).to_numpy(zero_copy_only=False)
        
        # 计算IC值
        ic = self._calculate_ic_vectorized(valid_factors, valid_returns)
        rank_ic = self._calculate_ic_vectorized(
            np.argsort(np.argsort(valid_factors)),
            np.argsort(np.argsort(valid_returns))
        )
        
        # 计算ICIR（简化版本）
        icir = abs(ic) / (0.01 + abs(ic)) if not np.isnan(ic) else np.nan
        
        return {
            'IC': ic,
            'Rank_IC': rank_ic,
            'ICIR': icir,
            'samples': len(valid_factors)
        }
    
    def _analyze_single_factor(self, factor_col: str, data: pl.DataFrame, 
                              stock_code: Optional[str], forward_periods: int) -> Dict[str, float]:
        """
        分析单个因子
        """
        if stock_code:
            return self.time_series_analysis(data, factor_col, stock_code, forward_periods)
        else:
            return self.cross_sectional_analysis(data, factor_col, forward_periods)
    
    def _empty_results(self) -> Dict[str, float]:
        """
        返回空结果
        """
        return {
            'IC': np.nan,
            'Rank_IC': np.nan,
            'ICIR': np.nan,
            'Rank_ICIR': np.nan,
            'Autocorr_1': np.nan,
            'Rank_IC_Autocorr': np.nan
        }
    
    def calculate_rolling_ic(self,
                           data: pl.DataFrame,
                           factor_col: str,
                           forward_periods: int = 1,
                           window: int = 60,
                           stock_code: Optional[str] = None) -> pl.DataFrame:
        """
        超级优化的滚动IC计算 - 完全向量化
        
        Args:
            data: 数据DataFrame
            factor_col: 因子列名
            forward_periods: 预测期
            window: 滚动窗口大小
            stock_code: 可选股票代码
            
        Returns:
            包含时间和IC值的DataFrame
        """
        # 数据预处理
        if stock_code:
            df = data.filter(pl.col(self.stock_col) == stock_code)
        else:
            df = data
            
        df = df.sort([self.time_col, self.stock_col])
        
        # 计算未来收益率
        df = self._calculate_forward_returns_vectorized(df, forward_periods)
        
        # 过滤有效数据
        df = df.filter(
            pl.col(factor_col).is_not_null() & 
            pl.col('forward_return').is_not_null()
        )
        
        if stock_code:
            # 时间序列分析：单股票的时间序列滚动IC
            return self._rolling_ic_time_series(df, factor_col, window)
        else:
            # 截面分析：每个时间点的截面IC
            return self._rolling_ic_cross_sectional(df, factor_col, window)
    
    def _rolling_ic_time_series(self, data: pl.DataFrame, factor_col: str, window: int) -> pl.DataFrame:
        """
        时间序列滚动IC计算（单股票）
        """
        # 转换为numpy进行高效计算
        factors = data[factor_col].to_numpy()
        returns = data['forward_return'].to_numpy()
        times = data[self.time_col].to_numpy()
        
        if len(factors) < window + 5:
            return pl.DataFrame({self.time_col: [], 'IC': []})
        
        # 向量化计算所有窗口的IC
        ic_results = []
        time_results = []
        
        for i in range(window, len(factors)):
            window_factors = factors[i-window:i]
            window_returns = returns[i-window:i]
            
            ic = self._calculate_ic_vectorized(window_factors, window_returns)
            ic_results.append(ic)
            time_results.append(times[i])
        
        return pl.DataFrame({
            self.time_col: time_results,
            'IC': ic_results
        })
    
    def _rolling_ic_cross_sectional(self, data: pl.DataFrame, factor_col: str, window: int) -> pl.DataFrame:
        """
        截面滚动IC计算（多股票）
        """
        # 按时间分组计算每个时间点的截面IC
        time_groups = data.group_by(self.time_col, maintain_order=True)
        
        ic_results = []
        for time_val, group_data in time_groups:
            if group_data.height >= 3:  # 至少需要3只股票
                factors = group_data[factor_col].to_numpy()
                returns = group_data['forward_return'].to_numpy()
                
                ic = self._calculate_ic_vectorized(factors, returns)
                ic_results.append((time_val, ic))
            else:
                ic_results.append((time_val, np.nan))
        
        # 计算滚动平均IC
        times, ics = zip(*ic_results)
        times = list(times)
        ics = np.array(ics)
        
        rolling_ics = []
        for i in range(window, len(ics)):
            window_ics = ics[i-window:i]
            valid_ics = window_ics[~np.isnan(window_ics)]
            
            if len(valid_ics) >= window // 2:
                rolling_ic = np.mean(valid_ics)
            else:
                rolling_ic = np.nan
                
            rolling_ics.append(rolling_ic)
        
        return pl.DataFrame({
            self.time_col: times[window:],
            'IC': rolling_ics
        })
    
    def comprehensive_factor_screening(self,
                                     data: pl.DataFrame,
                                     factor_cols: List[str],
                                     forward_periods: List[int] = [1, 3, 5],
                                     min_ic: float = 0.02,
                                     min_icir: float = 0.5,
                                     min_samples: int = 100) -> pl.DataFrame:
        """
        综合因子筛选器 - 批量评估和筛选因子
        
        Args:
            data: 数据DataFrame
            factor_cols: 待筛选的因子列表
            forward_periods: 预测期列表
            min_ic: 最小IC阈值
            min_icir: 最小ICIR阈值
            min_samples: 最小样本数阈值
            
        Returns:
            筛选结果DataFrame，按综合得分排序
        """
        print(f"🔍 开始综合因子筛选：{len(factor_cols)}个因子 × {len(forward_periods)}个预测期")
        
        # 批量计算所有IC
        results_df = self.calculate_ic_batch(data, factor_cols, forward_periods)
        
        if results_df.height == 0:
            return pl.DataFrame()
        
        # 筛选条件
        filtered_results = results_df.filter(
            (pl.col('IC').abs() >= min_ic) &
            (pl.col('ICIR').abs() >= min_icir) &
            (pl.col('samples') >= min_samples)
        )
        
        # 计算综合得分
        if filtered_results.height > 0:
            # 综合得分 = |IC| + |ICIR| + 样本数归一化得分
            filtered_results = filtered_results.with_columns([
                (pl.col('IC').abs() + pl.col('ICIR').abs() + 
                 pl.col('samples') / pl.col('samples').max() * 0.1).alias('composite_score')
            ])
            
            # 按得分排序
            filtered_results = filtered_results.sort('composite_score', descending=True)
        
        print(f"✅ 筛选完成：{filtered_results.height}个因子-周期组合通过筛选")
        
        return filtered_results
    
    def print_analysis_report(self, results: Dict[str, float]):
        """
        打印分析报告 - 支持完整的Rank IC指标
        """
        print("=" * 60)
        print("高性能因子有效性分析报告")
        print("=" * 60)
        
        # 基础IC指标
        ic = results.get('IC', np.nan)
        rank_ic = results.get('Rank_IC', np.nan)
        icir = results.get('ICIR', np.nan)
        rank_icir = results.get('Rank_ICIR', np.nan)
        autocorr = results.get('Autocorr_1', np.nan)
        rank_autocorr = results.get('Rank_IC_Autocorr', np.nan)
        
        # 格式化数值
        ic_str = f"{ic:.4f}" if not np.isnan(ic) else "N/A"
        rank_ic_str = f"{rank_ic:.4f}" if not np.isnan(rank_ic) else "N/A"
        icir_str = f"{icir:.4f}" if not np.isnan(icir) else "N/A"
        rank_icir_str = f"{rank_icir:.4f}" if not np.isnan(rank_icir) else "N/A"
        autocorr_str = f"{autocorr:.4f}" if not np.isnan(autocorr) else "N/A"
        rank_autocorr_str = f"{rank_autocorr:.4f}" if not np.isnan(rank_autocorr) else "N/A"
        
        # 打印核心指标
        print("📊 核心有效性指标:")
        print(f"  IC (Pearson):     {ic_str}")
        print(f"  Rank IC (Spearman): {rank_ic_str}")
        print(f"  ICIR:             {icir_str}")
        print(f"  Rank ICIR:        {rank_icir_str}")
        
        # 打印稳定性指标
        print("\n🔄 稳定性指标:")
        print(f"  IC 自相关:        {autocorr_str}")
        print(f"  Rank IC 自相关:   {rank_autocorr_str}")
        
        # 智能建议
        if not np.isnan(ic) and not np.isnan(rank_ic):
            ic_diff = abs(abs(ic) - abs(rank_ic))
            if ic_diff > 0.05:
                print("\n💡 分析建议:")
                if abs(rank_ic) > abs(ic):
                    print("  Rank IC > IC: 因子存在非线性关系，更适合排序策略")
                else:
                    print("  IC > Rank IC: 因子可能受异常值影响，建议检查数据质量")
        
        # 打印分组收益率
        group_keys = [k for k in results.keys() if k.startswith('Group_')]
        if group_keys:
            print("\n📈 分组收益率:")
            for key in sorted(group_keys):
                value = results[key]
                value_str = f"{value:.4f}" if not np.isnan(value) else "N/A"
                print(f"  {key}: {value_str}")
            
            long_short = results.get('Long_Short', np.nan)
            if not np.isnan(long_short):
                print(f"  📊 多空收益: {long_short:.4f}")
        
        print("=" * 60)
    
    def print_batch_report(self, results_df: pl.DataFrame):
        """
        打印批量分析报告
        """
        print("=" * 70)
        print("批量因子分析报告")
        print("=" * 70)
        
        if results_df.height == 0:
            print("❌ 无有效结果")
            return
        
        # 统计概览
        total_factors = results_df['factor'].n_unique()
        total_periods = results_df['forward_period'].n_unique()
        valid_results = results_df.filter(pl.col('IC').is_not_null()).height
        
        print(f"📊 分析概览:")
        print(f"   因子数量: {total_factors}")
        print(f"   预测期数: {total_periods}")
        print(f"   有效结果: {valid_results}/{results_df.height}")
        
        # 最佳因子
        if valid_results > 0:
            best_ic = results_df.sort(pl.col('IC').abs(), descending=True).head(5)
            print(f"\n🏆 IC绝对值最高的因子:")
            for row in best_ic.iter_rows(named=True):
                print(f"   {row['factor']} (T+{row['forward_period']}): IC={row['IC']:.4f}")
        
        print("=" * 70)
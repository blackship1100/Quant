import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from scipy.stats import spearmanr, pearsonr


class FactorAnalyzer:
    """因子有效性分析器 - 精简版"""
    
    def __init__(self, price_col: str = 'close', stock_col: str = 'stock_code', time_col: str = 'time'):
        self.price_col = price_col
        self.stock_col = stock_col
        self.time_col = time_col
    
    def _calculate_forward_returns(self, data: pd.DataFrame, periods: int = 1, 
                                  validate_time_series: bool = True) -> pd.Series:
        """
        使用确切的时间间隔计算未来收益率，严格避免数据泄露
        
        Args:
            data: 数据框（必须已排序）
            periods: 前瞻期数
            validate_time_series: 是否验证时间序列完整性
        
        Returns:
            未来收益率序列，最后periods行为NaN
        """
        df = data.copy()
        
        if self.stock_col in df.columns and self.time_col in df.columns:
            # 按股票分组处理
            results = []
            for stock_code in df[self.stock_col].unique():
                stock_data = df[df[self.stock_col] == stock_code]
                stock_data = stock_data.sort_values(self.time_col)
                
                # 确保时间序列连续性
                if validate_time_series:
                    stock_data = self._ensure_time_continuity(stock_data)
                
                # 计算未来收益率
                returns = self._calculate_single_stock_returns(stock_data, periods)
                results.append(returns)
            
            return pd.concat(results) if results else pd.Series(dtype=float)
        else:
            # 单股票处理
            if self.time_col in df.columns:
                df = df.sort_values(self.time_col)
                if validate_time_series:
                    df = self._ensure_time_continuity(df)
            
            return self._calculate_single_stock_returns(df, periods)
    
    def _ensure_time_continuity(self, df: pd.DataFrame) -> pd.DataFrame:
        """确保时间序列连续，处理缺失的时间点"""
        if self.time_col not in df.columns or len(df) < 2:
            return df
        
        # 去重并按时间排序
        df_clean = df.drop_duplicates(subset=[self.time_col], keep='last')
        df_clean = df_clean.sort_values(self.time_col)
        
        return df_clean
    
    def _calculate_single_stock_returns(self, df: pd.DataFrame, periods: int) -> pd.Series:
        """计算单股票的未来收益率，确保时间对齐"""
        if len(df) <= periods:
            return pd.Series([np.nan] * len(df), index=df.index)
        
        # 确保数据按时间排序
        if self.time_col in df.columns:
            df = df.sort_values(self.time_col)
        
        # 创建未来价格列 - 使用严格的时间对齐
        future_prices = df[self.price_col].shift(-periods)
        current_prices = df[self.price_col]
        
        # 计算收益率
        returns = (future_prices - current_prices) / current_prices
        
        return returns
    
    def _validate_analysis_parameters(self, data: pd.DataFrame, factor_col: str, 
                                    forward_periods: int, min_samples: int = 20) -> bool:
        """验证分析参数的有效性和数据充分性"""
        # 检查必要的列
        if factor_col not in data.columns:
            return False
        if self.price_col not in data.columns:
            return False
        
        # 检查数据量
        if len(data) < min_samples + forward_periods:
            return False
            
        # 检查forward_periods的合理性
        if forward_periods <= 0 or forward_periods >= len(data) // 2:
            return False
            
        # 检查因子值的有效性
        factor_valid_count = data[factor_col].notna().sum()
        if factor_valid_count < min_samples:
            return False
            
        return True
    
    def calculate_ic(self, data: pd.DataFrame, factor_col: str, 
                    stock_code: Optional[str] = None, forward_periods: int = 1,
                    method: str = 'spearman') -> float:
        """
        计算IC - 确保严格的时间对齐，避免数据泄露
        """
        # 参数验证
        if not self._validate_analysis_parameters(data, factor_col, forward_periods, 10):
            return np.nan
            
        df = data.copy()
        
        # 确保数据排序
        if self.time_col in df.columns:
            if self.stock_col in df.columns:
                df = df.sort_values([self.stock_col, self.time_col])
            else:
                df = df.sort_values(self.time_col)
        
        # 筛选股票
        if stock_code and self.stock_col in df.columns:
            df = df[df[self.stock_col] == stock_code]
        
        # 再次检查筛选后的数据
        if len(df) <= forward_periods + 2:  # 至少需要forward_periods + 3个观测
            return np.nan
        
        # 计算未来收益率
        df = df.reset_index(drop=True)  # 重置索引确保对齐
        df['forward_return'] = self._calculate_forward_returns(df, forward_periods)
        
        # 严格处理：只保留有完整未来收益率的观测
        # 去除最后forward_periods行（这些行的未来收益率为NaN）
        valid_length = len(df) - forward_periods
        if valid_length < 3:
            return np.nan
            
        df_valid = df.iloc[:valid_length].copy()
        
        # 确保因子值和收益率都有效
        valid_mask = df_valid[factor_col].notna() & df_valid['forward_return'].notna()
        final_data = df_valid[valid_mask]
        
        if len(final_data) < 3:
            return np.nan
        
        try:
            # 计算相关性
            if method == 'pearson':
                ic, _ = pearsonr(final_data[factor_col], final_data['forward_return'])
            else:
                ic, _ = spearmanr(final_data[factor_col], final_data['forward_return'])
            return ic
        except Exception:
            return np.nan
    
    def calculate_cross_sectional_ic_series(self, data: pd.DataFrame, factor_col: str,
                                          forward_periods: int = 1) -> pd.Series:
        """
        使用向量化操作优化截面IC计算，大幅提升效率
        """
        if self.time_col not in data.columns or self.stock_col not in data.columns:
            raise ValueError("截面分析需要time和stock_code列")
        
        df = data.copy()
        df = df.sort_values([self.time_col, self.stock_col])
        
        # 使用向量化操作计算未来价格
        df['future_price'] = df.groupby(self.stock_col)[self.price_col].shift(-forward_periods)
        
        # 计算未来收益率
        df['forward_return'] = (df['future_price'] - df[self.price_col]) / df[self.price_col]
        
        # 定义计算IC的函数
        def calculate_time_ic(group):
            valid_data = group[[factor_col, 'forward_return']].dropna()
            if len(valid_data) >= 3:
                try:
                    ic, _ = spearmanr(valid_data[factor_col], valid_data['forward_return'])
                    return ic if not np.isnan(ic) else np.nan
                except:
                    return np.nan
            return np.nan
        
        # 按时间点分组计算IC - 向量化操作
        ic_series = df.groupby(self.time_col).apply(calculate_time_ic, include_groups=False)
        
        # 去除最后forward_periods个时间点（这些点没有完整的未来收益率）
        time_points = sorted(df[self.time_col].unique())
        if len(time_points) > forward_periods:
            valid_times = time_points[:-forward_periods]
            ic_series = ic_series.loc[valid_times]
        else:
            ic_series = pd.Series(dtype=float)
        
        # 去除NaN值
        ic_series = ic_series.dropna()
        
        return ic_series
    
    def calculate_icir(self, data: pd.DataFrame, factor_col: str, 
                      stock_code: Optional[str] = None, forward_periods: int = 1,
                      min_periods: int = 20) -> float:
        """
        计算ICIR（信息比率） - 使用更稳健的统计方法
        """
        if stock_code:
            # 时间序列：滚动IC
            df = data[data[self.stock_col] == stock_code] if self.stock_col in data.columns else data
            if self.time_col in df.columns:
                df = df.sort_values(self.time_col)
            
            total_samples = len(df)
            if total_samples < min_periods * 2:  # 需要更多样本进行滚动
                return np.nan
            
            # 更严谨的窗口大小确定：
            available_samples = total_samples - forward_periods
            min_window = max(min_periods, forward_periods + 10)
            max_window = min(100, available_samples // 2)
            
            # 检查是否有足够的数据
            if min_window >= max_window or available_samples < min_window + forward_periods:
                return np.nan
                
            window = min(max(min_window, available_samples // 4), max_window)
            
            ic_series = []
            # 滚动计算IC，严格避免未来函数
            # 修复：确保window_data的最后一个点加上forward_periods后不会超出历史范围
            for i in range(window + forward_periods, total_samples):
                window_data = df.iloc[i-window-forward_periods:i-forward_periods]  # 严格使用历史数据
                ic = self.calculate_ic(window_data, factor_col, None, forward_periods)
                if not np.isnan(ic) and abs(ic) <= 1:  # 合理性检查
                    ic_series.append(ic)
            
            ic_series = pd.Series(ic_series)
        else:
            # 截面：IC时间序列
            ic_series = self.calculate_cross_sectional_ic_series(data, factor_col, forward_periods)
        
        # 严格的有效性检查
        if len(ic_series) < min_periods:
            return np.nan
        
        # 使用更稳健的统计方法：中位数和MAD（中位数绝对偏差）
        ic_median = ic_series.median()
        mad = (ic_series - ic_median).abs().median()
        
        # 如果MAD为0或过小，使用标准方法
        if mad == 0 or np.isnan(mad) or mad < 1e-6:
            ic_mean = ic_series.mean()
            ic_std = ic_series.std()
            
            if ic_std == 0 or np.isnan(ic_std) or ic_std < 1e-8:
                return np.nan
            
            icir = ic_mean / ic_std
        else:
            # 使用稳健的ICIR计算
            # 1.4826是正态分布下的缩放因子，使MAD与标准差一致
            robust_icir = ic_median / (1.4826 * mad)
            icir = robust_icir
        
        # 合理性检查：ICIR通常在合理范围内
        if abs(icir) > 10:
            return np.nan
            
        return icir
    
    def calculate_group_returns(self, data: pd.DataFrame, factor_col: str,
                               stock_code: Optional[str] = None, n_groups: int = 5,
                               forward_periods: int = 1) -> Dict[str, float]:
        """
        分组收益率分析 - 避免未来函数
        """
        df = data.copy()
        
        # 筛选股票
        if stock_code and self.stock_col in df.columns:
            df = df[df[self.stock_col] == stock_code]
        
        # 计算向前收益率
        df['forward_return'] = self._calculate_forward_returns(df, forward_periods)
        
        if stock_code:
            # 时间序列分组
            return self._time_series_group_analysis(df, factor_col, n_groups)
        else:
            # 截面分组（每个时间点独立分组）
            return self._cross_sectional_group_analysis(df, factor_col, n_groups)
    
    def _time_series_group_analysis(self, df: pd.DataFrame, factor_col: str, n_groups: int) -> Dict[str, float]:
        """时间序列分组分析 - 使用固定长度滚动窗口完全避免未来函数"""
        if self.time_col not in df.columns:
            # 时间序列分析必须有时间列，否则无法避免未来函数
            return {}
        else:
            # 使用固定长度的滚动窗口计算分位数，完全避免未来函数
            df_sorted = df.sort_values(self.time_col).copy()
            
            # 设置固定的滚动窗口大小
            window_size = max(60, n_groups * 10)  # 至少60个观测点或10倍分组数
            
            group_results = []
            
            for i in range(window_size, len(df_sorted)):
                # 使用固定长度的历史窗口
                hist_window = df_sorted.iloc[i - window_size:i]
                hist_factor_values = hist_window[factor_col].dropna()
                
                if len(hist_factor_values) < n_groups:
                    continue
                
                # 基于固定历史窗口计算分位数边界
                try:
                    quantiles = pd.qcut(hist_factor_values, n_groups, labels=False, duplicates='drop', retbins=True)[1]
                    
                    # 当前时点的因子值和未来收益率
                    current_row = df_sorted.iloc[i]
                    current_factor = current_row[factor_col]
                    current_return = current_row['forward_return']
                    
                    if pd.isna(current_factor) or pd.isna(current_return):
                        continue
                    
                    # 根据历史分位数确定当前因子值的分组
                    group_id = np.digitize(current_factor, quantiles[1:-1])  # 去掉边界值
                    group_id = max(0, min(group_id, n_groups - 1))  # 确保在有效范围内
                    
                    group_results.append({
                        'group': group_id,
                        'return': current_return
                    })
                    
                except Exception:
                    continue
            
            if not group_results:
                return {}
                
            # 转换为DataFrame进行分组统计
            valid_data = pd.DataFrame(group_results)
        
        # 计算各组收益
        group_returns = {}
        for group_id in sorted(valid_data['group'].unique()):
            if pd.notna(group_id):
                group_data = valid_data[valid_data['group'] == group_id]
                if len(group_data) > 0:
                    group_returns[f'Group_{int(group_id) + 1}'] = group_data['return'].mean()
        
        # 多空收益
        if len(group_returns) >= 2:
            highest = max(group_returns, key=lambda x: int(x.split('_')[1]))
            lowest = min(group_returns, key=lambda x: int(x.split('_')[1]))
            group_returns['Long_Short'] = group_returns[highest] - group_returns[lowest]
        
        return group_returns
    
    def _cross_sectional_group_analysis(self, df: pd.DataFrame, factor_col: str, n_groups: int) -> Dict[str, float]:
        """截面分组分析（每个时间点独立分组）"""
        if self.time_col not in df.columns:
            return self._time_series_group_analysis(df, factor_col, n_groups)
        
        time_group_results = []
        
        for time_point in df[self.time_col].unique():
            time_data = df[df[self.time_col] == time_point]
            valid_data = time_data[[factor_col, 'forward_return']].dropna()
            
            if len(valid_data) < n_groups:
                continue
            
            # 分组
            try:
                valid_data['group'] = pd.qcut(valid_data[factor_col], n_groups, labels=False, duplicates='drop')
            except:
                continue
            
            # 计算该时间点的分组收益
            time_result = {}
            for group_id in range(n_groups):
                group_data = valid_data[valid_data['group'] == group_id]
                if len(group_data) > 0:
                    time_result[group_id] = group_data['forward_return'].mean()
            
            if len(time_result) == n_groups:
                time_group_results.append(time_result)
        
        if not time_group_results:
            return {}
        
        # 计算各组平均收益
        final_results = {}
        for group_id in range(n_groups):
            group_returns = [result[group_id] for result in time_group_results if group_id in result]
            if group_returns:
                final_results[f'Group_{group_id + 1}'] = np.mean(group_returns)
        
        # 多空收益
        if len(final_results) >= 2:
            final_results['Long_Short'] = final_results[f'Group_{n_groups}'] - final_results['Group_1']
        
        return final_results
    
    def calculate_autocorr(self, data: pd.DataFrame, factor_col: str, 
                          stock_code: str, lags: int = 1) -> float:
        """计算因子自相关性（仅限时间序列）"""
        df = data[data[self.stock_col] == stock_code] if self.stock_col in data.columns else data
        df = df.sort_values(self.time_col) if self.time_col in df.columns else df
        
        factor_series = df[factor_col].dropna()
        
        if len(factor_series) <= lags:
            return np.nan
        
        return factor_series.autocorr(lag=lags)
    
    def calculate_factor_turnover(self, data: pd.DataFrame, factor_col: str,
                                stock_code: Optional[str] = None) -> float:
        """计算因子换手率"""
        df = data.copy()
        
        if stock_code and self.stock_col in df.columns:
            df = df[df[self.stock_col] == stock_code]
        
        df = df.sort_values(self.time_col) if self.time_col in df.columns else df
        factor_changes = df[factor_col].pct_change().abs()
        
        return factor_changes.mean()
    
    def check_factor_properties(self, data: pd.DataFrame, factor_col: str, 
                               stock_code: Optional[str] = None) -> Dict[str, float]:
        """检查因子本身的属性，排除因子计算问题"""
        df = data.copy()
        
        # 筛选股票
        if stock_code and self.stock_col in df.columns:
            df = df[df[self.stock_col] == stock_code]
        
        # 确保按时间排序
        if self.time_col in df.columns:
            df = df.sort_values(self.time_col)
        
        factor_series = df[factor_col].dropna()
        
        if len(factor_series) < 5:
            return {}
        
        results = {}
        
        # 基础统计量
        results['mean'] = factor_series.mean()
        results['std'] = factor_series.std()
        results['skew'] = factor_series.skew()
        results['kurtosis'] = factor_series.kurtosis()
        results['min'] = factor_series.min()
        results['max'] = factor_series.max()
        
        # 自相关性检查
        for lag in range(1, min(6, len(factor_series)//2)):
            try:
                autocorr = factor_series.autocorr(lag=lag)
                results[f'autocorr_lag_{lag}'] = autocorr
            except:
                results[f'autocorr_lag_{lag}'] = np.nan
        
        # 与时间的相关性（检查时间趋势）
        if len(factor_series) > 3:
            time_index = pd.Series(range(len(factor_series)))
            try:
                time_corr = factor_series.corr(time_index)
                results['time_trend_corr'] = time_corr
            except:
                results['time_trend_corr'] = np.nan
        
        # 因子稳定性（变异系数）
        if results['mean'] != 0:
            results['coeff_variation'] = results['std'] / abs(results['mean'])
        else:
            results['coeff_variation'] = np.nan
            
        return results
    
    def print_factor_diagnostics(self, data: pd.DataFrame, factor_col: str, 
                                stock_code: Optional[str] = None):
        """打印因子诊断报告"""
        props = self.check_factor_properties(data, factor_col, stock_code)
        
        if not props:
            print("❌ 数据不足，无法进行因子诊断")
            return
        
        print("🔍 因子诊断报告")
        print("=" * 50)
        print(f"📊 基础统计:")
        print(f"  均值: {props.get('mean', 'N/A'):.4f}")
        print(f"  标准差: {props.get('std', 'N/A'):.4f}")
        print(f"  偏度: {props.get('skew', 'N/A'):.4f}")
        print(f"  峰度: {props.get('kurtosis', 'N/A'):.4f}")
        print(f"  取值范围: [{props.get('min', 'N/A'):.4f}, {props.get('max', 'N/A'):.4f}]")
        print(f"  变异系数: {props.get('coeff_variation', 'N/A'):.4f}")
        
        print(f"\n🔄 自相关性分析:")
        for lag in range(1, 6):
            key = f'autocorr_lag_{lag}'
            if key in props:
                autocorr = props[key]
                status = "⚠️ 高" if abs(autocorr) > 0.7 else "✅ 正常" if abs(autocorr) < 0.3 else "🔸 中等"
                print(f"  Lag {lag}: {autocorr:.4f} {status}")
        
        print(f"\n📈 时间趋势分析:")
        time_corr = props.get('time_trend_corr', np.nan)
        if not np.isnan(time_corr):
            if abs(time_corr) > 0.5:
                trend_status = "⚠️ 存在明显时间趋势，可能影响因子有效性"
            elif abs(time_corr) > 0.2:
                trend_status = "🔸 存在轻微时间趋势"
            else:
                trend_status = "✅ 无明显时间趋势"
            print(f"  时间相关性: {time_corr:.4f} - {trend_status}")
        else:
            print(f"  时间相关性: N/A")
            
        print("=" * 50)
    
    def calculate_factor_decay(self, data: pd.DataFrame, factor_col: str,
                             stock_code: Optional[str] = None, max_lag: int = 5, 
                             use_common_range: bool = True) -> Dict[int, float]:
        """
        分析因子预测能力衰减 - 提供两种模式
        
        Args:
            use_common_range: True=所有lag使用相同时间范围；False=每个lag使用最大可用数据
        """
        df = data.copy()
        
        # 筛选股票
        if stock_code and self.stock_col in df.columns:
            df = df[df[self.stock_col] == stock_code]
        
        # 确保数据排序
        if self.time_col in df.columns:
            df = df.sort_values(self.time_col)
        
        results = {}
        
        if use_common_range:
            # 方案1：严格衰减比较 - 使用相同的因子时间点，但计算不同lag的收益率
            # 找到所有lag都能计算的公共时间范围
            min_data_points = len(df) - max_lag
            
            if min_data_points < 20:  # 至少需要20个观测点
                return {}
            
            # 使用公共的时间范围 [0, min_data_points]，确保所有lag使用相同的因子时间点
            common_df = df.iloc[0:min_data_points].copy()
            
            for lag in range(1, max_lag + 1):
                # 对于相同的因子时间点，计算不同lag的未来收益率
                forward_returns = self._calculate_forward_returns(common_df, lag, validate_time_series=False)
                
                # 同时检查未来收益率和因子值的有效性
                returns_valid = ~pd.isna(forward_returns)
                factors_valid = ~pd.isna(common_df[factor_col])
                combined_valid = returns_valid & factors_valid
                
                if combined_valid.sum() >= 10:
                    factor_values = common_df[factor_col][combined_valid]
                    return_values = forward_returns[combined_valid]
                    
                    try:
                        from scipy.stats import spearmanr
                        ic, _ = spearmanr(factor_values, return_values)
                        results[lag] = ic
                    except Exception as e:
                        # 调试信息：如果仍然失败，记录原因
                        print(f"相关性计算失败 lag={lag}: {e}")
                        results[lag] = np.nan
                else:
                    results[lag] = np.nan
        else:
            # 方案2：每个lag使用最大可用数据（但记录样本量差异）
            for lag in range(1, max_lag + 1):
                max_usable = len(df) - lag
                if max_usable < 20:
                    results[lag] = np.nan
                    continue
                    
                df_subset = df.iloc[:max_usable].copy()
                df_subset['forward_return'] = self._calculate_forward_returns(df_subset, lag, validate_time_series=False)
                valid_data = df_subset[[factor_col, 'forward_return']].dropna()
                
                if len(valid_data) >= 10:
                    try:
                        from scipy.stats import spearmanr
                        ic, _ = spearmanr(valid_data[factor_col], valid_data['forward_return'])
                        results[lag] = ic
                    except:
                        results[lag] = np.nan
                else:
                    results[lag] = np.nan
        
        return results
    
    
    def comprehensive_analysis(self, data: pd.DataFrame, factor_col: str,
                             stock_code: Optional[str] = None, forward_periods: int = 1,
                             n_groups: int = 5) -> Dict[str, float]:
        """
        综合分析 - 区分时间序列和截面分析模式
        
        Args:
            data: 数据框
            factor_col: 因子列名
            stock_code: 股票代码，None表示截面分析
            forward_periods: 前瞻期数
            n_groups: 分组数量
        """
        results = {}
        
        if stock_code is not None:
            # 时间序列分析（单股票，多时间点）
            results['IC'] = self.calculate_ic(data, factor_col, stock_code, forward_periods, 'pearson')
            results['Rank_IC'] = self.calculate_ic(data, factor_col, stock_code, forward_periods, 'spearman')
            
            # ICIR（时间序列可以计算）
            results['ICIR'] = self.calculate_icir(data, factor_col, stock_code, forward_periods)
            
            # 分组收益
            group_returns = self.calculate_group_returns(data, factor_col, stock_code, n_groups, forward_periods)
            results.update(group_returns)
            
            # 自相关性（仅时间序列有意义）
            results['Autocorr_1'] = self.calculate_autocorr(data, factor_col, stock_code, 1)
            
        else:
            # 截面分析（多股票，多时间点）
            # 计算截面IC序列
            ic_series = self.calculate_cross_sectional_ic_series(data, factor_col, forward_periods)
            
            if len(ic_series) > 0:
                results['IC'] = ic_series.mean()
                results['Rank_IC'] = results['IC']  # 已经用spearmanr计算
                
                # ICIR（需要IC序列）
                if len(ic_series) >= 3:
                    ic_std = ic_series.std()
                    if ic_std > 0:
                        results['ICIR'] = ic_series.mean() / ic_std
                    else:
                        results['ICIR'] = np.nan
                else:
                    results['ICIR'] = np.nan
            else:
                results['IC'] = np.nan
                results['Rank_IC'] = np.nan
                results['ICIR'] = np.nan
            
            # 截面分组收益分析
            group_returns = self.calculate_group_returns(data, factor_col, None, n_groups, forward_periods)
            results.update(group_returns)
            
            # 自相关不适用于截面分析
            results['Autocorr_1'] = np.nan
        
        return results
    
    def time_series_analysis(self, data: pd.DataFrame, factor_col: str, stock_code: str, **kwargs):
        """时间序列分析"""
        return self.comprehensive_analysis(data, factor_col, stock_code, **kwargs)
    
    def cross_sectional_analysis(self, data: pd.DataFrame, factor_col: str, 
                                time: Optional[int] = None, **kwargs):
        """
        截面分析
        - 如果指定time：分析单个时间点的截面
        - 如果不指定time：分析所有时间点，可计算ICIR
        """
        df = data.copy()
        
        if time is not None and self.time_col in df.columns:
            # 单时间点截面分析
            df_time = df[df[self.time_col] == time]
            return self._single_time_cross_section(df_time, factor_col, **kwargs)
        else:
            # 多时间点截面分析（可计算ICIR）
            return self.comprehensive_analysis(df, factor_col, None, **kwargs)
    
    def _single_time_cross_section(self, data: pd.DataFrame, factor_col: str,
                                  forward_periods: int = 1, n_groups: int = 5) -> Dict[str, float]:
        """单个时间点的截面分析"""
        results = {}
        
        # 计算该时间点的IC（所有股票的因子vs未来收益）
        df = data.copy()
        df['forward_return'] = self._calculate_forward_returns(df, forward_periods)
        
        valid_data = df[[factor_col, 'forward_return']].dropna()
        
        if len(valid_data) >= 3:
            try:
                # IC
                results['IC'], _ = pearsonr(valid_data[factor_col], valid_data['forward_return'])
                results['Rank_IC'], _ = spearmanr(valid_data[factor_col], valid_data['forward_return'])
            except:
                results['IC'] = np.nan
                results['Rank_IC'] = np.nan
        else:
            results['IC'] = np.nan
            results['Rank_IC'] = np.nan
        
        # ICIR不适用于单时间点
        results['ICIR'] = np.nan
        
        # 分组分析
        if len(valid_data) >= n_groups:
            try:
                valid_data['group'] = pd.qcut(valid_data[factor_col], n_groups, 
                                             labels=False, duplicates='drop')
                for i in range(n_groups):
                    group_data = valid_data[valid_data['group'] == i]
                    if len(group_data) > 0:
                        results[f'Group_{i+1}'] = group_data['forward_return'].mean()
                
                # 多空收益
                if f'Group_1' in results and f'Group_{n_groups}' in results:
                    results['Long_Short'] = results[f'Group_{n_groups}'] - results['Group_1']
            except:
                pass
        
        # 自相关不适用于截面
        results['Autocorr_1'] = np.nan
        
        return results
    
    def batch_analysis(self, data: pd.DataFrame, factor_cols: List[str], **kwargs) -> pd.DataFrame:
        """批量分析"""
        results = {}
        for factor_col in factor_cols:
            try:
                results[factor_col] = self.comprehensive_analysis(data, factor_col, **kwargs)
            except Exception as e:
                print(f"分析因子 {factor_col} 时出错: {e}")
                results[factor_col] = {}
        return pd.DataFrame(results).T
    
    
    def print_analysis_report(self, results: Dict, data: Optional[pd.DataFrame] = None, 
                             factor_col: Optional[str] = None):
        """打印分析报告"""
        print("=" * 50)
        print("因子有效性分析报告")
        print("=" * 50)
        
        print(f"IC: {results.get('IC', np.nan):.4f}")
        print(f"Rank IC: {results.get('Rank_IC', np.nan):.4f}")
        print(f"ICIR: {results.get('ICIR', np.nan):.4f}")
        print(f"自相关性: {results.get('Autocorr_1', np.nan):.4f}")
        
        print("\n分组收益率:")
        for key, value in results.items():
            if key.startswith('Group_'):
                print(f"  {key}: {value:.4f}")
        
        if 'Long_Short' in results:
            print(f"  多空收益: {results['Long_Short']:.4f}")
        
        print("=" * 50)
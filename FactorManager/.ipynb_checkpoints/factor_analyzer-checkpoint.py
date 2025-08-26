import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
from scipy.stats import spearmanr, pearsonr


class FactorAnalyzer:
    """因子有效性分析器，提供多种分析指标"""
    
    def __init__(self):
        pass
    
    def calculate_ic(self, factor_values: pd.Series, returns: pd.Series, 
                    method: str = 'pearson') -> float:
        """
        计算信息系数(IC)
        
        Args:
            factor_values: 因子值序列
            returns: 收益率序列
            method: 相关性计算方法，'pearson'或'spearman'
            
        Returns:
            IC值
        """
        if len(factor_values) != len(returns):
            raise ValueError("因子值和收益率序列长度不匹配")
        
        # 去除NaN值
        valid_mask = ~(pd.isna(factor_values) | pd.isna(returns))
        if valid_mask.sum() < 2:
            return np.nan
            
        factor_clean = factor_values[valid_mask]
        returns_clean = returns[valid_mask]
        
        if method == 'pearson':
            ic, _ = pearsonr(factor_clean, returns_clean)
        elif method == 'spearman':
            ic, _ = spearmanr(factor_clean, returns_clean)
        else:
            raise ValueError("method必须是'pearson'或'spearman'")
            
        return ic
    
    def calculate_rank_ic(self, factor_values: pd.Series, returns: pd.Series) -> float:
        """
        计算秩相关信息系数(Rank IC)
        
        Args:
            factor_values: 因子值序列
            returns: 收益率序列
            
        Returns:
            Rank IC值
        """
        return self.calculate_ic(factor_values, returns, method='spearman')
    
    def calculate_icir(self, factor_values: pd.DataFrame, returns: pd.DataFrame,
                      method: str = 'pearson') -> float:
        """
        计算信息比率(ICIR = IC均值/IC标准差)
        
        Args:
            factor_values: 因子值DataFrame，index为时间，columns为股票
            returns: 收益率DataFrame，index为时间，columns为股票
            method: 相关性计算方法
            
        Returns:
            ICIR值
        """
        if factor_values.shape != returns.shape:
            raise ValueError("因子值和收益率DataFrame形状不匹配")
        
        ic_series = []
        
        # 逐期计算IC
        for date in factor_values.index:
            if date in returns.index:
                factor_cross = factor_values.loc[date].dropna()
                return_cross = returns.loc[date].dropna()
                
                # 取交集
                common_stocks = factor_cross.index.intersection(return_cross.index)
                if len(common_stocks) > 2:
                    ic = self.calculate_ic(
                        factor_cross[common_stocks], 
                        return_cross[common_stocks], 
                        method
                    )
                    if not pd.isna(ic):
                        ic_series.append(ic)
        
        if len(ic_series) == 0:
            return np.nan
            
        ic_series = pd.Series(ic_series)
        icir = ic_series.mean() / ic_series.std() if ic_series.std() != 0 else np.nan
        
        return icir
    
    def calculate_group_returns(self, factor_values: pd.Series, returns: pd.Series,
                               n_groups: int = 5) -> Dict[str, float]:
        """
        计算分组收益率
        
        Args:
            factor_values: 因子值序列
            returns: 收益率序列
            n_groups: 分组数量
            
        Returns:
            各组收益率字典
        """
        if len(factor_values) != len(returns):
            raise ValueError("因子值和收益率序列长度不匹配")
        
        # 创建DataFrame并去除NaN
        df = pd.DataFrame({
            'factor': factor_values,
            'return': returns
        }).dropna()
        
        if len(df) < n_groups:
            return {}
        
        # 按因子值分组
        df['group'] = pd.qcut(df['factor'], n_groups, labels=False, duplicates='drop')
        
        # 计算各组收益率
        group_returns = {}
        for group_id in sorted(df['group'].unique()):
            group_return = df[df['group'] == group_id]['return'].mean()
            group_returns[f'Group_{group_id + 1}'] = group_return
        
        # 计算多空收益(最高组-最低组)
        if len(group_returns) >= 2:
            highest_group = max(group_returns.keys(), key=lambda x: int(x.split('_')[1]))
            lowest_group = min(group_returns.keys(), key=lambda x: int(x.split('_')[1]))
            group_returns['Long_Short'] = group_returns[highest_group] - group_returns[lowest_group]
        
        return group_returns
    
    def calculate_autocorr(self, factor_values: pd.Series, lags: int = 1) -> float:
        """
        计算因子自相关性
        
        Args:
            factor_values: 因子值序列
            lags: 滞后期数
            
        Returns:
            自相关系数
        """
        factor_clean = factor_values.dropna()
        
        if len(factor_clean) <= lags:
            return np.nan
        
        return factor_clean.autocorr(lag=lags)
    
    def comprehensive_analysis(self, factor_values: pd.Series, returns: pd.Series,
                             factor_panel: Optional[pd.DataFrame] = None,
                             return_panel: Optional[pd.DataFrame] = None,
                             n_groups: int = 5) -> Dict[str, float]:
        """
        综合分析因子有效性
        
        Args:
            factor_values: 因子值序列(截面)
            returns: 收益率序列(截面)
            factor_panel: 因子值面板数据(时间序列，用于计算ICIR)
            return_panel: 收益率面板数据(时间序列，用于计算ICIR)
            n_groups: 分组数量
            
        Returns:
            包含所有分析指标的字典
        """
        results = {}
        
        # 1. IC
        ic = self.calculate_ic(factor_values, returns, method='pearson')
        results['IC'] = ic
        
        # 2. Rank IC
        rank_ic = self.calculate_rank_ic(factor_values, returns)
        results['Rank_IC'] = rank_ic
        
        # 3. ICIR (需要面板数据)
        if factor_panel is not None and return_panel is not None:
            icir = self.calculate_icir(factor_panel, return_panel)
            results['ICIR'] = icir
        else:
            results['ICIR'] = np.nan
        
        # 4. 分组收益
        group_returns = self.calculate_group_returns(factor_values, returns, n_groups)
        results.update(group_returns)
        
        # 5. 自相关性
        autocorr = self.calculate_autocorr(factor_values)
        results['Autocorr_1'] = autocorr
        
        return results
    
    def print_analysis_report(self, results: Dict[str, float]):
        """
        打印分析报告
        
        Args:
            results: 分析结果字典
        """
        print("=" * 50)
        print("因子有效性分析报告")
        print("=" * 50)
        
        print(f"IC (信息系数): {results.get('IC', np.nan):.4f}")
        print(f"Rank IC (秩相关IC): {results.get('Rank_IC', np.nan):.4f}")
        print(f"ICIR (信息比率): {results.get('ICIR', np.nan):.4f}")
        print(f"自相关性(滞后1期): {results.get('Autocorr_1', np.nan):.4f}")
        
        print("\n分组收益率:")
        for key, value in results.items():
            if key.startswith('Group_'):
                print(f"  {key}: {value:.4f}")
        
        if 'Long_Short' in results:
            print(f"  多空收益: {results['Long_Short']:.4f}")
        
        print("=" * 50)
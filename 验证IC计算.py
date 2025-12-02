#!/usr/bin/env python3
"""
验证IC值计算的正确性

对比多种IC计算方法：
1. Scipy的spearmanr
2. Pandas的corr
3. 手动实现的Spearman相关系数
"""

import pandas as pd
import numpy as np
from scipy.stats import spearmanr, pearsonr
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("IC计算验证工具")
print("=" * 80)
print()

# 生成测试数据
np.random.seed(42)
n_samples = 1000

# 模拟因子值和收益率
factor_values = np.random.randn(n_samples)
returns = 0.3 * factor_values + 0.7 * np.random.randn(n_samples)  # 有一定相关性

df = pd.DataFrame({
    'factor': factor_values,
    'return': returns
})

print("测试数据：")
print(f"  样本数: {n_samples}")
print(f"  因子均值: {df['factor'].mean():.4f}")
print(f"  收益均值: {df['return'].mean():.4f}")
print()

# ============================================================================
# 方法1: 使用scipy.stats.spearmanr (您当前使用的方法)
# ============================================================================
print("【方法1】Scipy Spearman Rank IC")
print("-" * 80)

ic_scipy, p_value_scipy = spearmanr(df['factor'], df['return'])
print(f"  IC值: {ic_scipy:.6f}")
print(f"  p-value: {p_value_scipy:.6f}")
print(f"  显著性: {'显著 ✅' if p_value_scipy < 0.05 else '不显著 ❌'}")
print()

# ============================================================================
# 方法2: 使用pandas.corr (Spearman)
# ============================================================================
print("【方法2】Pandas Spearman Correlation")
print("-" * 80)

ic_pandas_spearman = df['factor'].corr(df['return'], method='spearman')
print(f"  IC值: {ic_pandas_spearman:.6f}")
print(f"  与方法1差异: {abs(ic_scipy - ic_pandas_spearman):.10f}")
print()

# ============================================================================
# 方法3: 使用pandas.corr (Pearson) - 线性相关
# ============================================================================
print("【方法3】Pandas Pearson Correlation (线性IC)")
print("-" * 80)

ic_pandas_pearson = df['factor'].corr(df['return'], method='pearson')
pearson_ic, pearson_p = pearsonr(df['factor'], df['return'])
print(f"  IC值: {ic_pandas_pearson:.6f}")
print(f"  p-value: {pearson_p:.6f}")
print(f"  显著性: {'显著 ✅' if pearson_p < 0.05 else '不显著 ❌'}")
print()

# ============================================================================
# 方法4: 手动实现Spearman秩相关系数
# ============================================================================
print("【方法4】手动实现Spearman Rank Correlation")
print("-" * 80)

def manual_spearman_ic(factor, returns):
    """手动计算Spearman秩相关系数"""
    # 计算秩
    factor_rank = factor.rank()
    return_rank = returns.rank()

    # 计算Pearson相关系数（对秩的相关）
    n = len(factor_rank)
    mean_factor_rank = factor_rank.mean()
    mean_return_rank = return_rank.mean()

    numerator = ((factor_rank - mean_factor_rank) * (return_rank - mean_return_rank)).sum()
    denominator = np.sqrt(((factor_rank - mean_factor_rank) ** 2).sum() *
                         ((return_rank - mean_return_rank) ** 2).sum())

    return numerator / denominator

ic_manual = manual_spearman_ic(df['factor'], df['return'])
print(f"  IC值: {ic_manual:.6f}")
print(f"  与方法1差异: {abs(ic_scipy - ic_manual):.10f}")
print()

# ============================================================================
# 方法5: WorldQuant Alpha101风格的IC计算
# ============================================================================
print("【方法5】WorldQuant风格的Rank IC")
print("-" * 80)

def worldquant_rank_ic(factor, returns):
    """
    WorldQuant风格的RankIC计算
    对因子值和收益率都进行排名，然后计算相关性
    """
    # 标准化到[-1, 1]区间
    factor_rank = (factor.rank() - 1) / (len(factor) - 1) * 2 - 1
    return_rank = (returns.rank() - 1) / (len(returns) - 1) * 2 - 1

    # 计算相关系数
    return factor_rank.corr(return_rank, method='pearson')

ic_wq = worldquant_rank_ic(df['factor'], df['return'])
print(f"  Rank IC值: {ic_wq:.6f}")
print(f"  与方法1差异: {abs(ic_scipy - ic_wq):.10f}")
print()

# ============================================================================
# 对比总结
# ============================================================================
print("=" * 80)
print("【总结】各方法对比")
print("=" * 80)
print(f"{'方法':<30} {'IC值':<15} {'与Scipy差异':<15}")
print("-" * 80)
print(f"{'Scipy Spearman (标准)':<30} {ic_scipy:>14.6f} {0.0:>14.10f}")
print(f"{'Pandas Spearman':<30} {ic_pandas_spearman:>14.6f} {abs(ic_scipy - ic_pandas_spearman):>14.10f}")
print(f"{'Pandas Pearson (线性)':<30} {ic_pandas_pearson:>14.6f} {abs(ic_scipy - ic_pandas_pearson):>14.10f}")
print(f"{'手动Spearman':<30} {ic_manual:>14.6f} {abs(ic_scipy - ic_manual):>14.10f}")
print(f"{'WorldQuant Rank IC':<30} {ic_wq:>14.6f} {abs(ic_scipy - ic_wq):>14.10f}")
print()

# ============================================================================
# 验证您的测试结果
# ============================================================================
print("=" * 80)
print("【验证您的IC计算】")
print("=" * 80)
print()

# 读取您的IC结果文件进行验证
import os

if os.path.exists('converted_factors_v3_IC详细数据.csv'):
    your_ic_df = pd.read_csv('converted_factors_v3_IC详细数据.csv')

    print(f"已读取您的IC测试结果: {len(your_ic_df)} 条记录")
    print()

    # 显示一些示例
    print("示例IC值（前10条）：")
    print("-" * 80)
    sample = your_ic_df.head(10)[['symbol', 'factor', 'timeframe', 'forward_periods', 'ic', 'p_value']]
    print(sample.to_string(index=False))
    print()

    # 统计分析
    print("IC值统计分析：")
    print("-" * 80)
    print(f"  IC均值: {your_ic_df['ic'].mean():.6f}")
    print(f"  IC中位数: {your_ic_df['ic'].median():.6f}")
    print(f"  IC标准差: {your_ic_df['ic'].std():.6f}")
    print(f"  IC最大值: {your_ic_df['ic'].max():.6f}")
    print(f"  IC最小值: {your_ic_df['ic'].min():.6f}")
    print(f"  IC绝对值均值: {your_ic_df['ic'].abs().mean():.6f}")
    print()

    # 显著性统计
    significant = (your_ic_df['p_value'] < 0.05).sum()
    total = len(your_ic_df)
    print(f"  显著IC数量: {significant}/{total} ({significant/total*100:.1f}%)")
    print()

    # 与行业标准对比
    print("与行业标准对比：")
    print("-" * 80)
    avg_ic = your_ic_df['ic'].abs().mean()

    if avg_ic > 0.10:
        print(f"  ✅ 优秀！IC绝对值均值 {avg_ic:.4f} > 0.10")
    elif avg_ic > 0.05:
        print(f"  ✅ 良好！IC绝对值均值 {avg_ic:.4f} > 0.05")
    elif avg_ic > 0.03:
        print(f"  ⚠️  一般。IC绝对值均值 {avg_ic:.4f} > 0.03")
    else:
        print(f"  ❌ 偏低。IC绝对值均值 {avg_ic:.4f} < 0.03")

    print()
    print("  行业标准参考：")
    print("    - IC绝对值 > 0.10: 非常好的alpha因子")
    print("    - IC绝对值 > 0.05: 有效的alpha因子")
    print("    - IC绝对值 > 0.03: 具有一定预测能力")
    print("    - IC绝对值 < 0.03: 预测能力较弱")
    print()

else:
    print("⚠️  未找到IC测试结果文件")
    print("   请确保 'converted_factors_v3_IC详细数据.csv' 文件存在")
    print()

# ============================================================================
# 结论和建议
# ============================================================================
print("=" * 80)
print("【结论】")
print("=" * 80)
print()
print("✅ IC计算方法验证：")
print("   - Scipy的spearmanr是标准且正确的实现")
print("   - Pandas的corr(method='spearman')结果一致")
print("   - 手动实现的Spearman相关系数与标准实现完全一致")
print()
print("📚 推荐使用的方法：")
print("   1. scipy.stats.spearmanr - 最标准的实现（您目前使用的）✅")
print("   2. pandas.corr(method='spearman') - 简洁高效")
print("   3. WorldQuant Rank IC - 适合股票多因子模型")
print()
print("⚠️  注意事项：")
print("   - Spearman秩相关适合非线性关系")
print("   - Pearson相关适合线性关系")
print("   - 加密货币市场IC值通常低于股票市场")
print("   - 需要考虑IC的时间稳定性（IC_IR）")
print()
print("=" * 80)

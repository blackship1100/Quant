#!/usr/bin/env python3
"""
因子有效性筛选系统
用于LightGBM训练前的因子质量评估和筛选
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime, timedelta
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score
from scipy.stats import pearsonr, spearmanr
# import matplotlib.pyplot as plt  # 暂时注释掉
import warnings
warnings.filterwarnings('ignore')

print("🔍 因子有效性筛选系统...")

class FactorValidator:
    """因子有效性验证器"""
    
    def __init__(self):
        self.factor_stats = {}
        self.valid_factors = []
        self.invalid_factors = []
        
    def calculate_ic(self, factor_values, labels):
        """计算信息系数(IC)"""
        try:
            # 去除NaN值
            mask = ~(pd.isna(factor_values) | pd.isna(labels))
            if mask.sum() < 10:  # 至少需要10个有效样本
                return 0, 0
            
            factor_clean = factor_values[mask]
            labels_clean = labels[mask]
            
            # Pearson相关系数
            pearson_ic, p_pearson = pearsonr(factor_clean, labels_clean)
            
            # Spearman相关系数
            spearman_ic, p_spearman = spearmanr(factor_clean, labels_clean)
            
            return pearson_ic, spearman_ic
            
        except Exception as e:
            print(f"IC计算错误: {e}")
            return 0, 0
    
    def calculate_factor_stats(self, factor_values, factor_name):
        """计算因子统计特性"""
        stats = {
            'name': factor_name,
            'count': len(factor_values),
            'valid_count': np.sum(~pd.isna(factor_values)),
            'missing_rate': np.sum(pd.isna(factor_values)) / len(factor_values),
            'mean': np.nanmean(factor_values),
            'std': np.nanstd(factor_values),
            'min': np.nanmin(factor_values),
            'max': np.nanmax(factor_values),
            'zero_rate': np.sum(factor_values == 0) / len(factor_values),
            'unique_values': len(np.unique(factor_values[~pd.isna(factor_values)])),
            'outlier_rate': 0,  # 后续计算
        }
        
        # 异常值比例 (3倍标准差)
        if stats['std'] > 0:
            z_scores = np.abs((factor_values - stats['mean']) / stats['std'])
            stats['outlier_rate'] = np.sum(z_scores > 3) / len(factor_values)
        
        return stats
    
    def validate_factor_quality(self, factor_values, labels, factor_name):
        """验证因子质量"""
        print(f"   检查因子: {factor_name}")
        
        # 1. 基础统计
        stats = self.calculate_factor_stats(factor_values, factor_name)
        
        # 2. IC计算
        pearson_ic, spearman_ic = self.calculate_ic(factor_values, labels)
        stats['pearson_ic'] = pearson_ic
        stats['spearman_ic'] = spearman_ic
        stats['abs_ic'] = abs(pearson_ic)
        
        # 3. 质量评估
        quality_score = 0
        issues = []
        
        # 检查项目1: 缺失值过多
        if stats['missing_rate'] > 0.3:
            issues.append(f"缺失值过多({stats['missing_rate']:.1%})")
        else:
            quality_score += 20
            
        # 检查项目2: 零值过多
        if stats['zero_rate'] > 0.8:
            issues.append(f"零值过多({stats['zero_rate']:.1%})")
        else:
            quality_score += 15
            
        # 检查项目3: 方差过小
        if stats['std'] < 1e-6:
            issues.append("方差过小(近似常数)")
        else:
            quality_score += 15
            
        # 检查项目4: 异常值过多
        if stats['outlier_rate'] > 0.1:
            issues.append(f"异常值过多({stats['outlier_rate']:.1%})")
        else:
            quality_score += 10
            
        # 检查项目5: 唯一值过少
        unique_ratio = stats['unique_values'] / stats['valid_count']
        if unique_ratio < 0.01:  # 唯一值少于1%
            issues.append(f"唯一值过少({unique_ratio:.1%})")
        else:
            quality_score += 10
            
        # 检查项目6: IC绝对值
        if stats['abs_ic'] > 0.02:
            quality_score += 30
        elif stats['abs_ic'] > 0.01:
            quality_score += 20
        elif stats['abs_ic'] > 0.005:
            quality_score += 10
        else:
            issues.append(f"IC过低({stats['abs_ic']:.4f})")
        
        stats['quality_score'] = quality_score
        stats['issues'] = issues
        
        # 判断是否有效
        is_valid = quality_score >= 50 and len(issues) <= 2
        stats['is_valid'] = is_valid
        
        status = "✅" if is_valid else "❌"
        print(f"      {status} 质量分数: {quality_score}/100, IC: {pearson_ic:.4f}")
        if issues:
            print(f"         问题: {', '.join(issues)}")
        
        self.factor_stats[factor_name] = stats
        
        if is_valid:
            self.valid_factors.append(factor_name)
        else:
            self.invalid_factors.append(factor_name)
            
        return is_valid
    
    def generate_report(self):
        """生成筛选报告"""
        print(f"\n📊 因子筛选报告:")
        print("=" * 80)
        
        total_factors = len(self.factor_stats)
        valid_count = len(self.valid_factors)
        invalid_count = len(self.invalid_factors)
        
        print(f"总因子数量: {total_factors}")
        print(f"有效因子: {valid_count} ({valid_count/total_factors:.1%})")
        print(f"无效因子: {invalid_count} ({invalid_count/total_factors:.1%})")
        
        # 按质量分数排序
        sorted_factors = sorted(self.factor_stats.values(), 
                              key=lambda x: x['quality_score'], reverse=True)
        
        print(f"\n🏆 TOP 10 最佳因子:")
        for i, factor in enumerate(sorted_factors[:10]):
            print(f"{i+1:2d}. {factor['name']:<20} 分数:{factor['quality_score']:3d} IC:{factor['pearson_ic']:+.4f}")
        
        print(f"\n❌ 被排除的因子:")
        for factor in sorted_factors:
            if not factor['is_valid']:
                print(f"    {factor['name']:<20} 分数:{factor['quality_score']:3d} 问题:{', '.join(factor['issues'])}")
        
        return {
            'valid_factors': self.valid_factors,
            'invalid_factors': self.invalid_factors,
            'factor_stats': self.factor_stats,
            'summary': {
                'total': total_factors,
                'valid': valid_count,
                'invalid': invalid_count,
                'valid_rate': valid_count / total_factors
            }
        }

def generate_test_data_with_features(samples=1000):
    """生成包含多个因子的测试数据"""
    print(f"📊 生成{samples}样本的测试数据...")
    
    np.random.seed(42)
    
    # 生成价格序列
    prices = []
    base_price = 67000
    
    for i in range(samples):
        # 趋势 + 随机波动
        trend = 0.0001 * np.sin(i / samples * 4 * np.pi)
        noise = np.random.normal(0, 0.01)
        base_price = base_price * (1 + trend + noise)
        prices.append(base_price)
    
    df = pd.DataFrame({'price': prices})
    
    # 计算各种技术因子
    features = {}
    
    # 1. 收益率系列
    features['returns'] = df['price'].pct_change()
    features['log_returns'] = np.log(df['price'] / df['price'].shift(1))
    features['returns_5d'] = df['price'].pct_change(5)
    features['returns_10d'] = df['price'].pct_change(10)
    
    # 2. 移动平均系列
    for period in [5, 10, 20, 50]:
        features[f'sma_{period}'] = df['price'].rolling(period).mean()
        features[f'price_to_sma_{period}'] = df['price'] / features[f'sma_{period}']
    
    # 3. 波动率系列
    for period in [5, 10, 20]:
        features[f'volatility_{period}'] = features['returns'].rolling(period).std()
        features[f'price_std_{period}'] = df['price'].rolling(period).std()
    
    # 4. 动量系列
    for period in [3, 5, 10, 20]:
        features[f'momentum_{period}'] = df['price'] - df['price'].shift(period)
        features[f'momentum_pct_{period}'] = features[f'momentum_{period}'] / df['price'].shift(period)
    
    # 5. RSI系列 (简化版)
    def calculate_rsi(prices, period=14):
        delta = prices.diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    for period in [7, 14, 21]:
        features[f'rsi_{period}'] = calculate_rsi(df['price'], period)
    
    # 6. 布林带系列
    for period in [10, 20]:
        sma = df['price'].rolling(period).mean()
        std = df['price'].rolling(period).std()
        features[f'bb_upper_{period}'] = sma + 2 * std
        features[f'bb_lower_{period}'] = sma - 2 * std
        features[f'bb_position_{period}'] = (df['price'] - sma) / (2 * std)
        features[f'bb_width_{period}'] = (features[f'bb_upper_{period}'] - features[f'bb_lower_{period}']) / sma
    
    # 7. 高低点系列
    for period in [5, 10, 20]:
        features[f'high_{period}'] = df['price'].rolling(period).max()
        features[f'low_{period}'] = df['price'].rolling(period).min()
        features[f'price_to_high_{period}'] = df['price'] / features[f'high_{period}']
        features[f'price_to_low_{period}'] = df['price'] / features[f'low_{period}']
    
    # 8. 人工无效因子 (用于测试筛选功能)
    features['noise_factor'] = np.random.normal(0, 1, samples)  # 纯噪声
    features['constant_factor'] = np.ones(samples)  # 常数
    features['zero_factor'] = np.zeros(samples)  # 全零
    features['missing_factor'] = np.full(samples, np.nan)  # 全缺失
    
    # 添加一些缺失值
    for col in ['sma_50', 'volatility_20', 'rsi_21']:
        if col in features:
            mask = np.random.random(samples) < 0.4  # 40%缺失
            features[col][mask] = np.nan
    
    # 9. 创建标签 (未来3期收益率 > 0)
    future_returns = df['price'].shift(-3).pct_change()
    labels = (future_returns > 0).astype(int)
    
    # 转换为DataFrame
    factor_df = pd.DataFrame(features)
    
    print(f"   生成了{len(features)}个因子")
    print(f"   标签分布: 上涨{labels.sum()}/{len(labels)} ({labels.mean():.1%})")
    
    return factor_df, labels

def test_factor_selection():
    """测试因子筛选功能"""
    print("🧪 测试因子有效性筛选...")
    
    # 生成测试数据
    factor_df, labels = generate_test_data_with_features(800)
    
    # 创建筛选器
    validator = FactorValidator()
    
    print(f"\n🔍 开始筛选{len(factor_df.columns)}个因子...")
    
    # 逐个验证因子
    for factor_name in factor_df.columns:
        factor_values = factor_df[factor_name].values
        validator.validate_factor_quality(factor_values, labels.values, factor_name)
    
    # 生成报告
    report = validator.generate_report()
    
    # 使用有效因子训练模型
    if len(validator.valid_factors) > 5:
        print(f"\n🤖 使用{len(validator.valid_factors)}个有效因子训练LightGBM...")
        
        # 准备数据
        X_valid = factor_df[validator.valid_factors].fillna(0)  # 填充缺失值
        y = labels.values
        
        # 去除无效样本
        valid_mask = ~pd.isna(y)
        X_valid = X_valid[valid_mask]
        y = y[valid_mask]
        
        if len(X_valid) > 100:
            # 分割数据
            X_train, X_test, y_train, y_test = train_test_split(
                X_valid, y, test_size=0.3, random_state=42
            )
            
            # 训练模型
            params = {
                'objective': 'binary',
                'metric': 'binary_logloss',
                'boosting_type': 'gbdt',
                'num_leaves': 15,
                'learning_rate': 0.1,
                'feature_fraction': 0.8,
                'verbose': -1
            }
            
            train_data = lgb.Dataset(X_train, label=y_train)
            valid_data = lgb.Dataset(X_test, label=y_test, reference=train_data)
            
            model = lgb.train(
                params,
                train_data,
                num_boost_round=50,
                valid_sets=[valid_data],
                callbacks=[lgb.early_stopping(10), lgb.log_evaluation(0)]
            )
            
            # 评估
            pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, pred > 0.5)
            
            try:
                auc = roc_auc_score(y_test, pred)
                print(f"   ✅ 模型训练成功: 精度{accuracy:.4f}, AUC{auc:.4f}")
            except:
                print(f"   ✅ 模型训练成功: 精度{accuracy:.4f}")
            
            # 特征重要性
            feature_importance = model.feature_importance(importance_type='gain')
            feature_names = validator.valid_factors
            
            print(f"\n📊 TOP 5 重要特征:")
            importance_pairs = list(zip(feature_names, feature_importance))
            importance_pairs.sort(key=lambda x: x[1], reverse=True)
            
            for i, (name, importance) in enumerate(importance_pairs[:5]):
                print(f"{i+1}. {name:<20} 重要性: {importance:8.0f}")
    
    # 保存筛选结果
    result_file = 'factor_validation_report.json'
    with open(result_file, 'w', encoding='utf-8') as f:
        # 序列化numpy类型
        serializable_report = {}
        for key, value in report.items():
            if key == 'factor_stats':
                serializable_stats = {}
                for factor_name, stats in value.items():
                    serializable_stats[factor_name] = {
                        k: float(v) if isinstance(v, np.floating) else 
                           int(v) if isinstance(v, np.integer) else v 
                        for k, v in stats.items()
                    }
                serializable_report[key] = serializable_stats
            else:
                serializable_report[key] = value
        
        json.dump(serializable_report, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 筛选报告已保存: {result_file}")
    
    return validator.valid_factors

def create_factor_screening_config():
    """创建因子筛选配置"""
    screening_config = {
        'quality_thresholds': {
            'missing_rate_max': 0.3,      # 最大缺失率
            'zero_rate_max': 0.8,         # 最大零值率
            'min_std': 1e-6,              # 最小标准差
            'outlier_rate_max': 0.1,      # 最大异常值率
            'min_unique_ratio': 0.01,     # 最小唯一值比例
            'min_ic_abs': 0.005,          # 最小IC绝对值
            'min_quality_score': 50       # 最小质量分数
        },
        'ic_calculation': {
            'method': 'pearson',          # IC计算方法
            'min_samples': 10             # 最小样本数
        },
        'feature_engineering': {
            'fill_na_method': 'zero',     # 缺失值填充方法
            'outlier_treatment': 'cap',   # 异常值处理方法
            'standardization': True       # 是否标准化
        }
    }
    
    with open('factor_screening_config.json', 'w', encoding='utf-8') as f:
        json.dump(screening_config, f, indent=2, ensure_ascii=False)
    
    print("📋 因子筛选配置已生成: factor_screening_config.json")

if __name__ == "__main__":
    print("🚀 因子有效性筛选系统测试...")
    
    # 创建配置
    create_factor_screening_config()
    
    # 运行测试
    valid_factors = test_factor_selection()
    
    print(f"\n✅ 筛选完成!")
    print(f"💡 建议:")
    print(f"   1. 使用{len(valid_factors)}个有效因子进行模型训练")
    print(f"   2. 定期重新评估因子有效性")
    print(f"   3. 根据市场变化调整筛选阈值")
    print(f"\n📈 下一步: 使用筛选后的因子训练LightGBM模型!")
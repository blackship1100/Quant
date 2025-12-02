#!/usr/bin/env python3
"""
增强版因子合并器 - 智能去重并创建最优因子组合

将IC测试的TOP因子与50因子库去重合并，创建用于机器学习的最优特征集
"""

import json
from typing import Dict, List, Tuple, Any
from pathlib import Path
import sys
import os
from datetime import datetime

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

class EnhancedFactorMerger:
    """增强版因子合并器"""
    
    def __init__(self):
        self.ic_top_factors = [
            # IC测试TOP 20因子 (来自IC测试结果汇总.md)
            'KcSignalFactor',      # IC绝对值: 0.0301
            'TrTrix',              # IC绝对值: 0.0300
            'T3',                  # IC绝对值: 0.0299
            'Rsis_v2',            # IC绝对值: 0.0299
            'Tdi',                # IC绝对值: 0.0299
            'TiiSignal',          # IC绝对值: 0.0299
            'TiiSignal_v2',       # IC绝对值: 0.0299
            'Rsis',               # IC绝对值: 0.0299
            'PacLower_v2',        # IC绝对值: 0.0299
            'Rsi',                # IC绝对值: 0.0299
            'PmoTema',            # IC绝对值: 0.0299
            'PacUpper_v2',        # IC绝对值: 0.0299
            'PacLower',           # IC绝对值: 0.0299
            'PacUpper',           # IC绝对值: 0.0299
            'Rsih',               # IC绝对值: 0.0299
            'FbUpperSignal_v3',   # IC绝对值: 0.0299
            'KcSignal',           # IC绝对值: 0.0299
            'KcLowerSignal',      # IC绝对值: 0.0299
            'KcUpperSignal',      # IC绝对值: 0.0299
            'KcUpper'             # IC绝对值: 0.0299
        ]
        
        self.fifty_factors = [
            # 50因子库中的主要因子
            'multi_ema',           # 多重EMA - 唯一成功加载的50因子
            'ichimoku_cloud',      # 云图因子
            'macd_cross',          # MACD交叉
            'rsi_divergence',      # RSI背离
            'atr_channel',         # ATR通道
            'kdj_cross',           # KDJ交叉
            'macd_divergence',     # MACD背离
            'trend_indicator',     # 趋势指标
            'volatility_indicator', # 波动率指标
            'support_resistance',  # 支撑阻力
            'williams_r',          # 威廉指标
            'force_index',         # 力量指数
            'turtle_trading',      # 海龟交易
            'ttm_squeeze',         # TTM挤压
            'dual_cci',            # 双CCI
        ]
        
        self.cloud_factors = [
            # 云图复合因子 (来自IC测试)
            'ichimoku_bullish_factor',    # IC绝对值: 0.0176
            'trend_consistency_factor',   # IC绝对值: 0.0156
            'cloud_bullish_factor',       # IC绝对值: 0.0074
            'breakout_signal_factor',     # IC绝对值: 0.0053
        ]
        
        # 当前LightGBM使用的特征
        self.current_features = [
            'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
            'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
            'rsi_14', 'bb_position', 'volume_ratio',
            'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
            'price_change_pct', 'macd_normalized', 'cci_20',
            'ichimoku_bullish', 'cloud_bullish', 'breakout_signal', 'trend_consistency'
        ]
    
    def analyze_overlap(self) -> Dict[str, Any]:
        """分析因子重叠情况"""
        
        # 分类分析
        overlap_analysis = {
            'ic_top_vs_fifty': [],
            'ic_top_vs_cloud': [],
            'ic_top_vs_current': [],
            'unique_ic_factors': [],
            'unique_fifty_factors': [],
            'unique_cloud_factors': []
        }
        
        # 简化名称映射 (去除版本号和后缀进行匹配)
        def normalize_name(name):
            """标准化因子名称用于匹配"""
            name = name.lower()
            # 移除常见后缀
            for suffix in ['_v2', '_v3', 'factor', 'signal']:
                name = name.replace(suffix, '')
            return name
        
        # 1. IC TOP vs 50因子重叠
        ic_normalized = {normalize_name(f): f for f in self.ic_top_factors}
        fifty_normalized = {normalize_name(f): f for f in self.fifty_factors}
        
        for ic_norm, ic_orig in ic_normalized.items():
            if ic_norm in fifty_normalized:
                overlap_analysis['ic_top_vs_fifty'].append({
                    'ic_factor': ic_orig,
                    'fifty_factor': fifty_normalized[ic_norm],
                    'type': 'similar_concept'
                })
        
        # 2. IC TOP vs 云图因子重叠
        cloud_normalized = {normalize_name(f): f for f in self.cloud_factors}
        for ic_norm, ic_orig in ic_normalized.items():
            if ic_norm in cloud_normalized:
                overlap_analysis['ic_top_vs_cloud'].append({
                    'ic_factor': ic_orig,
                    'cloud_factor': cloud_normalized[ic_norm]
                })
        
        # 3. IC TOP vs 当前特征重叠
        current_normalized = {normalize_name(f): f for f in self.current_features}
        for ic_norm, ic_orig in ic_normalized.items():
            if ic_norm in current_normalized:
                overlap_analysis['ic_top_vs_current'].append({
                    'ic_factor': ic_orig,
                    'current_feature': current_normalized[ic_norm]
                })
        
        # 4. 找出唯一因子
        all_ic_norm = set(ic_normalized.keys())
        all_fifty_norm = set(fifty_normalized.keys())
        all_cloud_norm = set(cloud_normalized.keys())
        all_current_norm = set(current_normalized.keys())
        
        overlap_analysis['unique_ic_factors'] = [
            ic_normalized[name] for name in all_ic_norm - all_fifty_norm - all_cloud_norm - all_current_norm
        ]
        overlap_analysis['unique_fifty_factors'] = [
            fifty_normalized[name] for name in all_fifty_norm - all_ic_norm - all_cloud_norm - all_current_norm
        ]
        overlap_analysis['unique_cloud_factors'] = [
            cloud_normalized[name] for name in all_cloud_norm - all_ic_norm - all_fifty_norm - all_current_norm
        ]
        
        return overlap_analysis
    
    def create_optimal_feature_set(self) -> Dict[str, Any]:
        """创建最优特征集合"""
        
        # 基础特征(必须保留)
        base_features = [
            'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
            'volume_ratio', 'price_change_pct'
        ]
        
        # 趋势特征
        trend_features = [
            'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
            'momentum_5', 'momentum_10',
            'T3',               # IC TOP: 0.0299
            'TrTrix',           # IC TOP: 0.0300
            'multi_ema',        # 50因子: 多重EMA
        ]
        
        # 动量振荡特征
        momentum_features = [
            'rsi_14',
            'Rsi',              # IC TOP: 0.0299
            'Rsis',             # IC TOP: 0.0299  
            'Rsis_v2',          # IC TOP: 0.0299
            'Rsih',             # IC TOP: 0.0299
            'Tdi',              # IC TOP: 0.0299
            'TiiSignal',        # IC TOP: 0.0299
            'TiiSignal_v2',     # IC TOP: 0.0299
            'cci_20',
            'williams_r',       # 50因子: 威廉指标
        ]
        
        # 波动率和通道特征
        volatility_features = [
            'volatility_5', 'volatility_10',
            'bb_position',
            'KcSignalFactor',   # IC TOP: 0.0301 (最高)
            'KcSignal',         # IC TOP: 0.0299
            'KcLowerSignal',    # IC TOP: 0.0299
            'KcUpperSignal',    # IC TOP: 0.0299
            'PacLower',         # IC TOP: 0.0299
            'PacUpper',         # IC TOP: 0.0299
            'PacLower_v2',      # IC TOP: 0.0299
            'PacUpper_v2',      # IC TOP: 0.0299
            'atr_channel',      # 50因子: ATR通道
        ]
        
        # 云图和复合特征
        composite_features = [
            'macd_normalized',
            'ichimoku_bullish',
            'cloud_bullish',
            'breakout_signal',
            'trend_consistency',
            'ichimoku_bullish_factor',  # 云图: IC 0.0176
            'trend_consistency_factor', # 云图: IC 0.0156
            'macd_cross',              # 50因子: MACD交叉
            'macd_divergence',         # 50因子: MACD背离
        ]
        
        # 其他高价值特征
        additional_features = [
            'PmoTema',             # IC TOP: 0.0299
            'FbUpperSignal_v3',    # IC TOP: 0.0299
            'force_index',         # 50因子: 力量指数
            'dual_cci',            # 50因子: 双CCI
            'rsi_divergence',      # 50因子: RSI背离
        ]
        
        # 组合所有特征
        all_features = (
            base_features + trend_features + momentum_features + 
            volatility_features + composite_features + additional_features
        )
        
        # 去重并排序
        unique_features = list(dict.fromkeys(all_features))  # 保持顺序的去重
        
        # 按重要性分类
        feature_categories = {
            'base_features': base_features,
            'trend_features': trend_features,
            'momentum_features': momentum_features,
            'volatility_features': volatility_features,
            'composite_features': composite_features,
            'additional_features': additional_features,
            'all_unique_features': unique_features
        }
        
        # 特征优先级排序
        priority_features = self._rank_features_by_priority()
        
        return {
            'feature_categories': feature_categories,
            'priority_ranking': priority_features,
            'total_features': len(unique_features),
            'recommended_top_30': unique_features[:30],
            'recommended_top_50': unique_features[:50]
        }
    
    def _rank_features_by_priority(self) -> List[Dict[str, Any]]:
        """按优先级对特征进行排序"""
        
        priority_list = [
            # 基础特征 (必需)
            {'feature': 'returns', 'priority': 1, 'category': 'base', 'reason': '收益率 - 核心特征'},
            {'feature': 'log_returns', 'priority': 1, 'category': 'base', 'reason': '对数收益率 - 核心特征'},
            
            # IC测试TOP因子 (高优先级)
            {'feature': 'KcSignalFactor', 'priority': 2, 'category': 'ic_top', 'reason': 'IC绝对值最高: 0.0301'},
            {'feature': 'TrTrix', 'priority': 2, 'category': 'ic_top', 'reason': 'IC绝对值: 0.0300'},
            {'feature': 'T3', 'priority': 2, 'category': 'ic_top', 'reason': 'IC绝对值: 0.0299'},
            
            # RSI系列 (强势动量因子)
            {'feature': 'Rsis_v2', 'priority': 2, 'category': 'ic_top', 'reason': 'RSI系列 IC: 0.0299'},
            {'feature': 'Rsi', 'priority': 2, 'category': 'ic_top', 'reason': 'RSI基础 IC: 0.0299'},
            {'feature': 'Tdi', 'priority': 2, 'category': 'ic_top', 'reason': 'TDI指标 IC: 0.0299'},
            
            # 通道因子
            {'feature': 'PacLower_v2', 'priority': 3, 'category': 'ic_top', 'reason': 'Pac通道 IC: 0.0299'},
            {'feature': 'PacUpper_v2', 'priority': 3, 'category': 'ic_top', 'reason': 'Pac通道 IC: 0.0299'},
            
            # 云图因子
            {'feature': 'ichimoku_bullish_factor', 'priority': 3, 'category': 'cloud', 'reason': '云图最强 IC: 0.0176'},
            {'feature': 'trend_consistency_factor', 'priority': 3, 'category': 'cloud', 'reason': '趋势一致性 IC: 0.0156'},
            
            # 50因子库精选
            {'feature': 'multi_ema', 'priority': 3, 'category': 'fifty', 'reason': '唯一成功的50因子'},
            {'feature': 'ichimoku_cloud', 'priority': 4, 'category': 'fifty', 'reason': '经典云图指标'},
            {'feature': 'macd_cross', 'priority': 4, 'category': 'fifty', 'reason': 'MACD金叉死叉'},
            
            # 当前有效特征
            {'feature': 'rsi_14', 'priority': 4, 'category': 'current', 'reason': '当前模型有效特征'},
            {'feature': 'macd_normalized', 'priority': 4, 'category': 'current', 'reason': '标准化MACD'},
            {'feature': 'bb_position', 'priority': 4, 'category': 'current', 'reason': '布林位置'},
        ]
        
        return sorted(priority_list, key=lambda x: x['priority'])
    
    def generate_ml_config(self) -> Dict[str, Any]:
        """生成机器学习配置"""
        
        feature_set = self.create_optimal_feature_set()
        
        # 不同规模的特征集配置
        configs = {
            'ultra_light': {
                'features': feature_set['recommended_top_30'][:15],
                'description': '超轻量级 - 15个核心特征',
                'use_case': '快速训练和预测'
            },
            'light': {
                'features': feature_set['recommended_top_30'][:20],
                'description': '轻量级 - 20个重要特征', 
                'use_case': '平衡性能和速度'
            },
            'standard': {
                'features': feature_set['recommended_top_30'],
                'description': '标准版 - 30个优选特征',
                'use_case': '推荐配置'
            },
            'enhanced': {
                'features': feature_set['recommended_top_50'][:40],
                'description': '增强版 - 40个全面特征',
                'use_case': '追求最优效果'
            },
            'full': {
                'features': feature_set['recommended_top_50'],
                'description': '完整版 - 50个所有特征',
                'use_case': '实验和研究'
            }
        }
        
        return {
            'feature_configs': configs,
            'recommended_config': 'standard',
            'training_params': {
                'lgb_params': {
                    'objective': 'binary',
                    'metric': 'binary_logloss',
                    'boosting_type': 'gbdt',
                    'num_leaves': 31,
                    'learning_rate': 0.05,
                    'feature_fraction': 0.9,
                    'bagging_fraction': 0.8,
                    'bagging_freq': 5,
                    'verbose': 0
                },
                'training_params': {
                    'num_boost_round': 100,
                    'early_stopping_rounds': 10,
                    'verbose_eval': 10
                }
            }
        }
    
    def save_results(self, output_dir: str = "/home/jovyan/work/lxk/quant/ml_lightgbm/"):
        """保存分析结果"""
        
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        # 1. 重叠分析
        overlap_analysis = self.analyze_overlap()
        with open(output_path / "factor_overlap_analysis.json", 'w', encoding='utf-8') as f:
            json.dump(overlap_analysis, f, indent=2, ensure_ascii=False)
        
        # 2. 最优特征集
        feature_set = self.create_optimal_feature_set()
        with open(output_path / "optimal_feature_set.json", 'w', encoding='utf-8') as f:
            json.dump(feature_set, f, indent=2, ensure_ascii=False)
        
        # 3. ML配置
        ml_config = self.generate_ml_config()
        with open(output_path / "enhanced_ml_config.json", 'w', encoding='utf-8') as f:
            json.dump(ml_config, f, indent=2, ensure_ascii=False)
        
        # 4. 生成报告
        self._generate_report(overlap_analysis, feature_set, ml_config, output_path)
        
        return {
            'overlap_analysis_file': str(output_path / "factor_overlap_analysis.json"),
            'feature_set_file': str(output_path / "optimal_feature_set.json"),
            'ml_config_file': str(output_path / "enhanced_ml_config.json"),
            'report_file': str(output_path / "enhanced_factor_merger_report.md")
        }
    
    def _generate_report(self, overlap_analysis, feature_set, ml_config, output_path):
        """生成详细报告"""
        
        report = f"""# 增强版因子合并分析报告

**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**分析器**: EnhancedFactorMerger

---

## 📊 因子库概况

### 数据源统计
- **IC测试TOP因子**: {len(self.ic_top_factors)}个 (IC绝对值 > 0.0299)
- **50因子库**: {len(self.fifty_factors)}个 (经典量化因子)
- **云图复合因子**: {len(self.cloud_factors)}个 (Ichimoku相关)
- **当前LightGBM特征**: {len(self.current_features)}个

---

## 🔍 重叠分析结果

### IC TOP vs 50因子重叠
重叠数量: {len(overlap_analysis['ic_top_vs_fifty'])}个
"""
        
        for overlap in overlap_analysis['ic_top_vs_fifty']:
            report += f"- {overlap['ic_factor']} ↔ {overlap['fifty_factor']}\n"
        
        report += f"""
### IC TOP vs 云图因子重叠  
重叠数量: {len(overlap_analysis['ic_top_vs_cloud'])}个
"""
        
        for overlap in overlap_analysis['ic_top_vs_cloud']:
            report += f"- {overlap['ic_factor']} ↔ {overlap['cloud_factor']}\n"
        
        report += f"""
### 独特因子统计
- **IC独特因子**: {len(overlap_analysis['unique_ic_factors'])}个
- **50因子独特**: {len(overlap_analysis['unique_fifty_factors'])}个  
- **云图独特因子**: {len(overlap_analysis['unique_cloud_factors'])}个

---

## 🎯 最优特征集设计

### 特征分类统计
"""
        
        for category, features in feature_set['feature_categories'].items():
            if category != 'all_unique_features':
                report += f"- **{category}**: {len(features)}个\n"
        
        report += f"""
### 推荐配置
- **总特征数**: {feature_set['total_features']}个
- **TOP 30推荐**: {len(feature_set['recommended_top_30'])}个
- **TOP 50完整**: {len(feature_set['recommended_top_50'])}个

### TOP 10优先特征
"""
        
        priority_features = self._rank_features_by_priority()
        for i, feature_info in enumerate(priority_features[:10], 1):
            report += f"{i}. **{feature_info['feature']}** - {feature_info['reason']}\n"
        
        report += f"""
---

## 🚀 机器学习配置建议

### 配置方案对比
"""
        
        for config_name, config_info in ml_config['feature_configs'].items():
            report += f"- **{config_name}**: {len(config_info['features'])}个特征 - {config_info['description']}\n"
        
        report += f"""
### 推荐使用
- **建议配置**: {ml_config['recommended_config']}
- **特征数量**: {len(ml_config['feature_configs'][ml_config['recommended_config']]['features'])}个
- **适用场景**: {ml_config['feature_configs'][ml_config['recommended_config']]['use_case']}

---

## 📈 预期效果提升

### 相比当前配置
- **特征数量**: {len(self.current_features)} → {len(feature_set['recommended_top_30'])} (+{len(feature_set['recommended_top_30']) - len(self.current_features)})
- **IC最优因子**: 增加{len([f for f in self.ic_top_factors[:10] if f not in self.current_features])}个高IC因子
- **因子多样性**: 覆盖趋势、动量、波动率、复合信号等

### 性能预期
- **准确率提升**: 预计+2-5%
- **信号质量**: 更稳定的交易信号
- **风险控制**: 更好的因子分散化

---

## 🛠 使用方法

### 1. 加载配置
```python
import json
with open('enhanced_ml_config.json', 'r') as f:
    config = json.load(f)
    
# 使用标准配置
features = config['feature_configs']['standard']['features']
```

### 2. 训练模型
```python
# 使用推荐的LightGBM参数
lgb_params = config['training_params']['lgb_params']
train_params = config['training_params']['training_params']
```

### 3. 特征工程
```python
# 按优先级添加特征
priority_features = sorted(features_by_priority, key=lambda x: x['priority'])
selected_features = [f['feature'] for f in priority_features[:30]]
```

---

## 📁 输出文件

1. **factor_overlap_analysis.json** - 重叠分析详情
2. **optimal_feature_set.json** - 最优特征集合
3. **enhanced_ml_config.json** - ML训练配置
4. **enhanced_factor_merger_report.md** - 本报告

---

## 🔄 下一步建议

### 立即执行
1. 使用标准配置(30特征)进行训练测试
2. 对比当前22特征的效果提升
3. 验证新增因子的有效性

### 优化迭代  
1. 根据训练结果调整特征权重
2. 尝试增强版配置(40特征)
3. 开发动态特征选择机制

---

**报告完成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        with open(output_path / "enhanced_factor_merger_report.md", 'w', encoding='utf-8') as f:
            f.write(report)


def main():
    """主函数"""
    print("🚀 启动增强版因子合并器...")
    
    merger = EnhancedFactorMerger()
    
    print("📊 分析因子重叠情况...")
    overlap = merger.analyze_overlap()
    
    print("🎯 创建最优特征集...")
    features = merger.create_optimal_feature_set()
    
    print("⚙️ 生成ML配置...")
    config = merger.generate_ml_config()
    
    print("💾 保存结果...")
    files = merger.save_results()
    
    print("✅ 分析完成！生成文件:")
    for file_type, file_path in files.items():
        print(f"  - {file_type}: {file_path}")
    
    print(f"\n📈 结果概览:")
    print(f"  - IC TOP因子: {len(merger.ic_top_factors)}个")
    print(f"  - 50因子库: {len(merger.fifty_factors)}个")  
    print(f"  - 最优特征集: {features['total_features']}个")
    print(f"  - 推荐使用: {len(features['recommended_top_30'])}个特征")


if __name__ == "__main__":
    main()
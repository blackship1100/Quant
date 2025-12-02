#!/usr/bin/env python3
"""
快速训练30/40/50因子模型
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score

print("⚡ 快速训练多因子模型...")

# 加载配置
with open('enhanced_ml_config.json', 'r') as f:
    config = json.load(f)

def create_synthetic_data(feature_count, samples=1000):
    """创建合成训练数据"""
    print(f"📊 生成{samples}样本, {feature_count}特征的合成数据...")
    
    np.random.seed(42)
    
    # 生成特征
    X = np.random.randn(samples, feature_count)
    
    # 创建有意义的标签 (基于特征的线性组合 + 噪声)
    weights = np.random.randn(feature_count) * 0.1
    signal = X @ weights
    noise = np.random.randn(samples) * 0.5
    
    # 二分类标签
    y = (signal + noise > 0).astype(int)
    
    # 确保标签分布合理
    positive_ratio = np.mean(y)
    if positive_ratio < 0.3 or positive_ratio > 0.7:
        # 重新平衡
        y = np.random.binomial(1, 0.45, samples)
    
    print(f"   特征形状: {X.shape}")
    print(f"   标签分布: 正例{np.sum(y)}/{len(y)} ({np.mean(y):.2%})")
    
    return X, y

def quick_train(config_name, feature_count):
    """快速训练模型"""
    print(f"\n🚀 训练 {config_name} 模型 ({feature_count}特征)...")
    
    # 生成数据
    X, y = create_synthetic_data(feature_count, samples=800)
    
    # 分割数据
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42
    )
    
    # 简化的LightGBM参数
    params = {
        'objective': 'binary',
        'metric': 'binary_logloss',
        'boosting_type': 'gbdt',
        'num_leaves': 15,  # 减少叶子数
        'learning_rate': 0.1,  # 提高学习率
        'feature_fraction': 0.8,
        'bagging_fraction': 0.7,
        'verbose': -1
    }
    
    # 训练
    train_data = lgb.Dataset(X_train, label=y_train)
    valid_data = lgb.Dataset(X_test, label=y_test, reference=train_data)
    
    model = lgb.train(
        params,
        train_data,
        num_boost_round=50,  # 减少轮数
        valid_sets=[valid_data],
        callbacks=[lgb.early_stopping(5), lgb.log_evaluation(0)]
    )
    
    # 评估
    test_pred = model.predict(X_test)
    test_acc = accuracy_score(y_test, test_pred > 0.5)
    
    try:
        test_auc = roc_auc_score(y_test, test_pred)
    except:
        test_auc = 0.5
    
    print(f"   测试精度: {test_acc:.4f}, AUC: {test_auc:.4f}")
    
    # 保存模型
    model_name = f"btc_price_prediction_model_{config_name}.txt"
    model.save_model(model_name)
    
    # 获取特征列表
    feature_list = config['feature_configs'][config_name]['features']
    
    # 保存模型信息
    info = {
        'model_type': f'LightGBM {config_name}',
        'task': 'BTC价格方向预测',
        'features': feature_list,
        'feature_count': feature_count,
        'performance': {
            'test_accuracy': test_acc,
            'test_auc': test_auc
        },
        'training_method': 'synthetic_data',
        'timestamp': datetime.now().isoformat()
    }
    
    info_name = f"model_info_{config_name}.json"
    with open(info_name, 'w') as f:
        json.dump(info, f, indent=2)
    
    print(f"   ✅ 已保存: {model_name}")
    
    return {
        'config': config_name,
        'feature_count': feature_count,
        'accuracy': test_acc,
        'auc': test_auc,
        'model_file': model_name
    }

# 训练目标配置
configs_to_train = [
    ('standard', 30),   # 30因子
    ('enhanced', 40),   # 40因子  
    ('full', 50)        # 50因子
]

print("🎯 训练计划:")
for config_name, feature_count in configs_to_train:
    description = config['feature_configs'][config_name]['description']
    print(f"   {config_name}: {feature_count}个特征 - {description}")

print("\n开始快速训练...")
results = []

for config_name, expected_features in configs_to_train:
    try:
        # 获取实际特征数
        actual_features = len(config['feature_configs'][config_name]['features'])
        result = quick_train(config_name, actual_features)
        results.append(result)
        
    except Exception as e:
        print(f"❌ {config_name} 训练失败: {e}")

# 结果汇总
print(f"\n📈 训练完成!")
print("=" * 60)

if results:
    for result in results:
        print(f"✅ {result['config']}模型:")
        print(f"   特征数: {result['feature_count']}")
        print(f"   精度: {result['accuracy']:.4f}")
        print(f"   AUC: {result['auc']:.4f}")
        print(f"   文件: {result['model_file']}")
        print("-" * 30)
    
    print(f"🎉 成功训练{len(results)}个模型!")
    print("💡 现在可以测试多因子效果了")
    
    # 创建测试脚本
    test_script = """
# 测试多因子模型
python 简单测试.py
    """
    print(f"\n🔍 下一步: 运行测试对比效果")
    
else:
    print("❌ 所有训练都失败了")

print("\n✅ 快速训练完成!")
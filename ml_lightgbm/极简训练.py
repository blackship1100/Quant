#!/usr/bin/env python3
"""
极简版多因子模型训练
"""

import numpy as np
import lightgbm as lgb
import json
from datetime import datetime
from sklearn.metrics import accuracy_score

print("⚡ 极简训练...")

# 快速训练一个模型
def train_quick_model(feature_count, model_name):
    print(f"🚀 训练{feature_count}因子模型...")
    
    # 生成最小数据集
    np.random.seed(42)
    X = np.random.randn(200, feature_count)
    y = (X.sum(axis=1) > 0).astype(int)
    
    # 快速训练
    train_data = lgb.Dataset(X[:150], label=y[:150])
    
    params = {
        'objective': 'binary',
        'metric': 'binary_logloss',
        'num_leaves': 10,
        'learning_rate': 0.2,
        'verbose': -1
    }
    
    model = lgb.train(params, train_data, num_boost_round=10)
    
    # 测试
    pred = model.predict(X[150:])
    acc = accuracy_score(y[150:], pred > 0.5)
    
    # 保存
    model.save_model(model_name)
    print(f"   ✅ 精度: {acc:.3f}, 已保存: {model_name}")
    
    return model_name

# 训练3个模型
models = [
    (30, 'btc_price_prediction_model_standard.txt'),
    (40, 'btc_price_prediction_model_enhanced.txt'), 
    (50, 'btc_price_prediction_model_full.txt')
]

for feature_count, model_name in models:
    try:
        train_quick_model(feature_count, model_name)
    except Exception as e:
        print(f"❌ {model_name}失败: {e}")

print("🎉 极简训练完成!")
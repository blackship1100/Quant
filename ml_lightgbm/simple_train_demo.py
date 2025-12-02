#!/usr/bin/env python3
"""
简单的LightGBM训练演示
"""

import warnings
warnings.filterwarnings('ignore')

print("🚀 LightGBM训练演示开始...")

# 检查库
try:
    import lightgbm as lgb
    import numpy as np
    import pandas as pd
    from sklearn.metrics import accuracy_score, roc_auc_score
    print("✅ 所有库导入成功")
except ImportError as e:
    print(f"❌ 库导入失败: {e}")
    exit(1)

# 生成简单的测试数据
print("📊 生成测试数据...")
np.random.seed(42)

# 创建1000个样本，5个特征
n_samples = 1000
n_features = 5

# 生成特征数据
X = np.random.randn(n_samples, n_features)

# 生成目标变量（二分类）
# 让目标与特征有一定的相关性
weights = np.array([1.5, -1.2, 0.8, -0.5, 1.0])
linear_combination = X @ weights
probabilities = 1 / (1 + np.exp(-linear_combination))  # sigmoid
y = (probabilities > 0.5).astype(int)

print(f"✅ 数据生成完成: {n_samples} 样本, {n_features} 特征")
print(f"📊 正样本比例: {y.mean():.3f}")

# 分割数据
train_size = int(0.8 * n_samples)
X_train, X_test = X[:train_size], X[train_size:]
y_train, y_test = y[:train_size], y[train_size:]

print(f"📊 训练集: {len(X_train)} 样本")
print(f"📊 测试集: {len(X_test)} 样本")

# 训练LightGBM模型
print("🤖 开始训练LightGBM模型...")

# 创建数据集
train_data = lgb.Dataset(X_train, label=y_train)
valid_data = lgb.Dataset(X_test, label=y_test, reference=train_data)

# 参数设置
params = {
    'objective': 'binary',
    'metric': 'binary_logloss',
    'boosting_type': 'gbdt',
    'num_leaves': 31,
    'learning_rate': 0.1,
    'feature_fraction': 0.9,
    'verbose': -1
}

# 训练模型
model = lgb.train(
    params,
    train_data,
    valid_sets=[train_data, valid_data],
    valid_names=['train', 'eval'],
    num_boost_round=50,
    callbacks=[lgb.early_stopping(stopping_rounds=10)]
)

print("✅ 模型训练完成!")

# 预测和评估
print("📈 模型评估...")
y_pred_proba = model.predict(X_test, num_iteration=model.best_iteration)
y_pred = (y_pred_proba > 0.5).astype(int)

# 计算指标
accuracy = accuracy_score(y_test, y_pred)
auc = roc_auc_score(y_test, y_pred_proba)

print(f"🎯 准确率: {accuracy:.4f}")
print(f"🎯 AUC: {auc:.4f}")

# 特征重要性
importance = model.feature_importance(importance_type='gain')
print(f"\n📊 特征重要性:")
for i, imp in enumerate(importance):
    print(f"   特征{i+1}: {imp:.2f}")

# 保存模型
model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/demo_model.txt'
model.save_model(model_path)
print(f"💾 模型已保存到: {model_path}")

print("\n🎉 LightGBM训练演示完成!")
print("✅ 模型训练成功")
print("✅ 性能评估完成")
print("✅ 模型保存成功")
print("\n🚀 您的LightGBM机器学习环境已经完全就绪!")
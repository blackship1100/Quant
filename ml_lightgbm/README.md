# LightGBM机器学习量化交易框架

基于现有回测框架，集成LightGBM机器学习算法的完整量化交易解决方案。

## 🎯 主要功能

### 1. 数据处理 (`data/`)
- **因子收集器** (`factor_collector.py`): 从现有因子库收集和整理因子数据
- **标签生成器** (`label_generator.py`): 生成分类/回归标签（涨跌、收益率等）
- **数据预处理器** (`data_preprocessor.py`): 数据清洗、标准化、特征工程
- **数据集构建器** (`dataset_builder.py`): 统一管理从数据到ML数据集的完整流程

### 2. 模型训练 (`models/`)
- **LightGBM训练器** (`lgb_trainer.py`): 支持分类和回归的LightGBM模型训练
- **超参数优化器** (`hyperopt_optimizer.py`): 贝叶斯优化、网格搜索、随机搜索
- **模型评估器** (`model_evaluator.py`): 全面的模型性能评估和可视化
- **模型管理器** (`model_manager.py`): 模型版本管理和部署

### 3. 交易策略 (`strategies/`)
- **ML策略基类** (`ml_strategy_base.py`): 集成LightGBM的策略基础框架
- **多因子策略** (`multi_factor_strategy.py`): 基于多个LightGBM模型的选股策略
- **信号生成器** (`ml_signal_generator.py`): ML驱动的交易信号生成
- **策略组合器** (`strategy_combiner.py`): 多策略组合和风险分散

### 4. 实验框架 (`experiments/`)
- **快速开始** (`quick_start.py`): 一键运行完整的ML量化流程
- **实验运行器** (`experiment_runner.py`): 自动化实验管道
- **策略回测器** (`strategy_backtester.py`): 集成现有回测框架
- **结果分析器** (`result_analyzer.py`): 实验结果对比和分析

## 🚀 快速开始

### 1. 基础依赖安装

```bash
pip install lightgbm hyperopt polars scikit-learn matplotlib seaborn
```

### 2. 运行快速实验

```python
from ml_lightgbm.experiments.quick_start import QuickStart

# 创建快速开始实例
quick_start = QuickStart()

# 运行分类实验
result = quick_start.run_quick_experiment(
    symbols=['BTCUSDT'],
    days=90,
    task_type='classification',
    optimize=True,
    max_evals=50
)

print(f"实验完成! 结果保存在: {result['experiment_dir']}")
```

### 3. 自定义实验

```python
from ml_lightgbm.data.dataset_builder import DatasetBuilder
from ml_lightgbm.models.lgb_trainer import LGBTrainer
from ml_lightgbm.models.hyperopt_optimizer import HyperoptOptimizer

# 1. 构建数据集
builder = DatasetBuilder()
config = {
    'symbols': ['BTCUSDT', 'ETHUSDT'],
    'start_date': '2024-01-01',
    'end_date': '2024-12-31',
    'factor_configs': {
        'rsi_14': {'period': 14},
        'sma_20': {'period': 20},
        'macd': {'fast': 12, 'slow': 26, 'signal': 9}
    },
    'label_config': {
        'forward_periods': [1, 3, 5],
        'label_types': ['binary', 'regression']
    }
}

dataset_name = builder.build_dataset(config)['dataset_name']

# 2. 加载数据
train_df, val_df, test_df, metadata = builder.load_dataset(dataset_name)

# 3. 超参数优化
optimizer = HyperoptOptimizer('classification')
opt_results = optimizer.optimize_hyperopt(
    train_df, metadata['target_column'], metadata['selected_features'],
    val_df, max_evals=100
)

# 4. 训练最优模型
trainer = LGBTrainer('classification')
model = trainer.train(
    train_df, val_df, 
    metadata['target_column'], 
    metadata['selected_features'],
    opt_results['best_params']
)

# 5. 评估模型
eval_results = trainer.evaluate(test_df, metadata['target_column'])
print(f"模型性能: {eval_results}")
```

### 4. 多因子策略回测

```python
from ml_lightgbm.strategies.multi_factor_strategy import MultiFactorStrategy

# 配置多个模型
model_configs = [
    {
        'name': 'trend_model',
        'model_path': '/path/to/trend_model.txt',
        'feature_columns': ['rsi_14', 'sma_20', 'macd'],
        'weight': 0.4
    },
    {
        'name': 'momentum_model',
        'model_path': '/path/to/momentum_model.txt', 
        'feature_columns': ['rsi_7', 'ema_12', 'volume_ratio'],
        'weight': 0.6
    }
]

# 创建多因子策略
strategy = MultiFactorStrategy(
    name="MultiFactorML",
    model_configs=model_configs,
    combination_method='weighted_average',
    top_k_selection=10
)

# 集成到现有回测框架
# (具体集成代码参考strategies/README.md)
```

## 📊 框架架构

```
ml_lightgbm/
├── data/                    # 数据处理模块
│   ├── factor_collector.py     # 因子数据收集
│   ├── label_generator.py      # 标签生成
│   ├── data_preprocessor.py    # 数据预处理
│   └── dataset_builder.py      # 数据集构建
├── models/                  # 模型训练模块
│   ├── lgb_trainer.py          # LightGBM训练器
│   ├── hyperopt_optimizer.py   # 超参数优化
│   ├── model_evaluator.py      # 模型评估
│   └── model_manager.py        # 模型管理
├── strategies/              # 交易策略模块
│   ├── ml_strategy_base.py     # ML策略基类
│   ├── multi_factor_strategy.py # 多因子策略
│   ├── ml_signal_generator.py  # 信号生成器
│   └── strategy_combiner.py    # 策略组合器
├── experiments/             # 实验框架
│   ├── quick_start.py          # 快速开始
│   ├── experiment_runner.py    # 实验运行器
│   └── strategy_backtester.py  # 策略回测器
├── utils/                   # 工具函数
├── configs/                 # 配置文件
└── results/                 # 实验结果
    ├── datasets/               # 数据集
    ├── models/                 # 训练好的模型
    ├── plots/                  # 图表
    └── reports/                # 实验报告
```

## 🔧 配置说明

### 1. 因子配置

```python
factor_configs = {
    'rsi_14': {'period': 14},
    'rsi_7': {'period': 7},
    'sma_20': {'period': 20},
    'sma_50': {'period': 50}, 
    'ema_12': {'period': 12},
    'ema_26': {'period': 26},
    'macd': {'fast': 12, 'slow': 26, 'signal': 9},
    'bollinger': {'period': 20, 'std': 2}
}
```

### 2. 标签配置

```python
label_config = {
    'forward_periods': [1, 3, 5, 10],  # 前瞻期数
    'label_types': [
        LabelType.BINARY_RETURN,    # 二分类
        LabelType.MULTI_CLASS,      # 多分类 
        LabelType.REGRESSION,       # 回归
        LabelType.RANK             # 排名
    ],
    'target_column': 'label_binary_1d'
}
```

### 3. 预处理配置

```python
preprocessing_config = {
    'steps': ['missing', 'outliers', 'features', 'normalize'],
    'feature_selection': True,
    'k_features': 50,
    'train_ratio': 0.7,
    'val_ratio': 0.15
}
```

### 4. 模型配置

```python
model_config = {
    'task_type': 'classification',  # 或 'regression'
    'num_leaves': 31,
    'learning_rate': 0.05,
    'feature_fraction': 0.9,
    'bagging_fraction': 0.8,
    'early_stopping_rounds': 100
}
```

## 📈 性能指标

### 分类任务
- **准确率 (Accuracy)**: 预测正确的比例
- **精确率 (Precision)**: 预测为正例中实际为正例的比例
- **召回率 (Recall)**: 实际正例中被预测为正例的比例
- **F1分数**: 精确率和召回率的调和平均
- **AUC**: ROC曲线下面积

### 回归任务
- **R²**: 决定系数，解释方差比例
- **RMSE**: 均方根误差
- **MAE**: 平均绝对误差
- **方向准确率**: 预测方向与实际方向一致的比例

### 交易性能
- **总收益率**: 策略总收益
- **夏普比率**: 风险调整后收益
- **最大回撤**: 最大亏损幅度
- **胜率**: 盈利交易比例
- **交易次数**: 总交易次数

## 🛠️ 高级功能

### 1. 动态因子权重

```python
# 根据因子IC动态调整权重
strategy.update_factor_weights(ic_scores)
```

### 2. 多时间框架预测

```python
# 不同时间窗口的预测组合
time_frames = ['1h', '4h', '1d']
for tf in time_frames:
    model = load_model(f'model_{tf}.txt')
    predictions[tf] = model.predict(features)
```

### 3. 在线学习

```python
# 增量更新模型
trainer.incremental_train(new_data, model)
```

### 4. 模型集成

```python
# Stacking集成
ensemble = StackingEnsemble([model1, model2, model3])
predictions = ensemble.predict(features)
```

## 📝 使用案例

### 案例1: 单因子效果验证

```python
# 验证RSI因子的预测能力
quick_start = QuickStart()
result = quick_start.run_quick_experiment(
    symbols=['BTCUSDT'],
    days=180,
    task_type='classification'
)

# 分析因子重要性
importance = result['trainer'].get_feature_importance()
print("因子重要性:", importance)
```

### 案例2: 多币种选股策略

```python
# 从多个币种中选择最优的10个
symbols = ['BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'DOTUSDT', 'LINKUSDT']

strategy = MultiFactorStrategy(
    name="CryptoSelector",
    model_configs=model_configs,
    top_k_selection=3,
    rebalance_frequency='weekly'
)

# 回测策略
backtest_results = run_backtest(strategy, symbols, start_date, end_date)
```

### 案例3: 参数敏感性分析

```python
# 测试不同参数组合的效果
param_grid = {
    'num_leaves': [15, 31, 63],
    'learning_rate': [0.01, 0.05, 0.1],
    'feature_fraction': [0.7, 0.8, 0.9]
}

optimizer = HyperoptOptimizer('classification')
results = optimizer.grid_search(train_df, target, features, param_grid)
```

## 🔍 调试和优化

### 1. 数据质量检查

```python
from ml_lightgbm.utils.data_validator import DataValidator

validator = DataValidator()
validator.check_data_quality(df)
validator.check_label_distribution(df, target_column)
```

### 2. 模型诊断

```python
# 检查过拟合
trainer.plot_validation_curve(train_scores, val_scores)

# 特征重要性分析
trainer.plot_feature_importance()

# 预测分布分析
evaluator.plot_prediction_distribution(predictions, y_true)
```

### 3. 策略分析

```python
# 信号质量分析
strategy.analyze_signal_quality()

# 持仓分析
strategy.analyze_position_distribution()

# 收益归因分析
strategy.analyze_return_attribution()
```

## 📚 扩展开发

### 1. 自定义因子

```python
class CustomFactor(BaseFactor):
    def __init__(self, **params):
        super().__init__("custom_factor", **params)
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> float:
        # 实现自定义因子计算逻辑
        return calculated_value
```

### 2. 自定义策略

```python
class CustomMLStrategy(MLStrategyBase):
    def generate_signal(self, symbol: str, current_price: float) -> SignalEvent:
        # 实现自定义信号生成逻辑
        return signal_event
```

### 3. 自定义评估指标

```python
def custom_metric(y_true, y_pred):
    # 实现自定义评估指标
    return metric_value

evaluator.add_custom_metric('custom_metric', custom_metric)
```

## ❓ 常见问题

### Q1: 如何处理数据不足的问题？
A: 可以使用数据增强技术，或者调整时间窗口获取更多历史数据。

### Q2: 模型过拟合怎么办？
A: 使用交叉验证、early stopping、正则化参数调优等方法。

### Q3: 如何提高预测准确率？
A: 尝试特征工程、模型集成、超参数优化等方法。

### Q4: 如何集成到现有交易系统？
A: 通过策略接口集成到现有的回测和实盘交易框架中。

## 🤝 贡献指南

1. Fork本项目
2. 创建功能分支
3. 提交更改
4. 发起Pull Request

## 📄 许可证

MIT License

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交Issue
- 发起Discussion
- 邮件联系

---

**Happy Trading! 🚀📈**
#!/usr/bin/env python3
"""
简化测试 - 快速验证多因子LightGBM策略
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime, timedelta

print("🚀 开始测试多因子LightGBM策略...")

# 1. 检查模型文件
model_files = [
    'btc_price_prediction_model.txt',
    'btc_price_prediction_model_enhanced.txt'
]

model = None
for model_file in model_files:
    try:
        model = lgb.Booster(model_file=model_file)
        print(f"✅ 成功加载模型: {model_file}")
        break
    except:
        print(f"❌ 无法加载模型: {model_file}")

if model is None:
    print("❌ 所有模型文件加载失败")
    exit(1)

# 2. 加载多因子配置
try:
    with open('enhanced_ml_config.json', 'r') as f:
        config = json.load(f)
    
    # 使用标准30因子配置
    features_30 = config['feature_configs']['standard']['features']
    print(f"✅ 加载30因子配置: {len(features_30)}个特征")
    
    # 使用完整51因子配置
    features_51 = config['feature_configs']['full']['features']
    print(f"✅ 加载51因子配置: {len(features_51)}个特征")
    
except Exception as e:
    print(f"❌ 配置加载失败: {e}")
    # 使用基础16因子
    features_30 = ['returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
                   'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20', 'rsi_14', 'bb_position',
                   'volume_ratio', 'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10', 'price_change_pct']
    print(f"✅ 使用基础配置: {len(features_30)}个特征")

# 3. 生成简化测试数据
def generate_test_data(days=2):
    """生成测试数据"""
    np.random.seed(42)
    points = days * 144  # 每10分钟一个点
    
    data = []
    base_price = 67000
    
    for i in range(points):
        # 简单趋势 + 随机波动
        trend = 0.0001 * np.sin(i / points * 2 * np.pi)
        noise = np.random.normal(0, 0.005)
        
        price = base_price * (1 + (trend + noise))
        base_price = price
        
        data.append({
            'timestamp': datetime(2024, 11, 1) + timedelta(minutes=i*10),
            'open': price * (1 + np.random.normal(0, 0.001)),
            'high': price * (1 + abs(np.random.normal(0, 0.002))),
            'low': price * (1 - abs(np.random.normal(0, 0.002))),
            'close': price,
            'volume': np.random.uniform(100, 200)
        })
    
    return pd.DataFrame(data)

# 4. 简化特征计算
def calc_features(df, idx):
    """计算基础特征"""
    if idx < 20:
        return None
        
    window = df.iloc[max(0, idx-25):idx+1]
    if len(window) < 15:
        return None
    
    features = {}
    
    # 基础特征
    features['returns'] = (window['close'].iloc[-1] - window['close'].iloc[-2]) / window['close'].iloc[-2]
    features['log_returns'] = np.log(window['close'].iloc[-1] / window['close'].iloc[-2])
    features['high_low_ratio'] = window['high'].iloc[-1] / window['low'].iloc[-1]
    features['close_open_ratio'] = window['close'].iloc[-1] / window['open'].iloc[-1]
    features['price_change_pct'] = (window['close'].iloc[-1] - window['open'].iloc[-1]) / window['open'].iloc[-1]
    
    # 均线
    features['sma_5'] = window['close'].tail(5).mean()
    features['sma_10'] = window['close'].tail(10).mean()
    features['sma_20'] = window['close'].tail(20).mean()
    features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20']
    
    # RSI
    price_diff = window['close'].diff()
    gains = price_diff.where(price_diff > 0, 0).tail(14).mean()
    losses = (-price_diff.where(price_diff < 0, 0)).tail(14).mean()
    rs = gains / losses if losses > 0 else 1
    features['rsi_14'] = 100 - (100 / (1 + rs))
    
    # 布林带位置
    sma_20 = window['close'].tail(20).mean()
    std_20 = window['close'].tail(20).std()
    if std_20 > 0:
        features['bb_position'] = (window['close'].iloc[-1] - sma_20) / (2 * std_20)
    else:
        features['bb_position'] = 0
    
    # 成交量比率
    vol_avg = window['volume'].tail(5).mean()
    features['volume_ratio'] = window['volume'].iloc[-1] / vol_avg if vol_avg > 0 else 1
    
    # 动量
    features['momentum_5'] = window['close'].iloc[-1] - window['close'].iloc[-6] if len(window) > 5 else 0
    features['momentum_10'] = window['close'].iloc[-1] - window['close'].iloc[-11] if len(window) > 10 else 0
    
    # 波动率
    returns_series = window['close'].pct_change()
    features['volatility_5'] = returns_series.tail(5).std()
    features['volatility_10'] = returns_series.tail(10).std()
    
    # 处理异常值
    for k, v in features.items():
        if pd.isna(v) or np.isinf(v):
            features[k] = 0
    
    return features

# 5. 简单回测
def simple_backtest(df, feature_list):
    """简单回测"""
    capital = 100000
    position = 0
    entry_price = 0
    trades = []
    signals = 0
    
    threshold = 0.51  # 较低阈值
    position_pct = 0.25
    stop_loss = 0.02
    take_profit = 0.04
    
    for idx in range(len(df)):
        current_price = df['close'].iloc[idx]
        
        # 风险管理
        if position > 0:
            pnl_pct = (current_price - entry_price) / entry_price
            
            if pnl_pct <= -stop_loss:  # 止损
                capital += position * current_price - position * current_price * 0.001
                trades.append({'type': 'STOP', 'pnl': position * (current_price - entry_price)})
                position = 0
                continue
            elif pnl_pct >= take_profit:  # 止盈
                capital += position * current_price - position * current_price * 0.001
                trades.append({'type': 'PROFIT', 'pnl': position * (current_price - entry_price)})
                position = 0
                continue
        
        # 特征计算
        features = calc_features(df, idx)
        if not features:
            continue
        
        try:
            # 只使用模型支持的特征
            available_features = []
            for feat in feature_list:
                if feat in features:
                    available_features.append(features[feat])
                else:
                    available_features.append(0)  # 缺失特征用0填充
            
            # 预测
            X = np.array(available_features).reshape(1, -1)
            pred = model.predict(X)[0]
            signals += 1
            
            # 交易逻辑
            if pred > threshold and position == 0:  # 开多
                trade_value = capital * position_pct
                position = trade_value / current_price
                entry_price = current_price
                capital -= trade_value * 0.001  # 手续费
                trades.append({'type': 'BUY', 'price': current_price, 'pred': pred})
                
            elif pred < (1 - threshold) and position > 0:  # 平多
                capital += position * current_price - position * current_price * 0.001
                trades.append({'type': 'SELL', 'pnl': position * (current_price - entry_price)})
                position = 0
                
        except Exception as e:
            continue
    
    # 最终平仓
    if position > 0:
        final_price = df['close'].iloc[-1]
        capital += position * final_price - position * final_price * 0.001
        trades.append({'type': 'FINAL', 'pnl': position * (final_price - entry_price)})
    
    return_pct = (capital - 100000) / 100000 * 100
    profitable_trades = len([t for t in trades if 'pnl' in t and t['pnl'] > 0])
    total_trades = len([t for t in trades if 'pnl' in t])
    
    return {
        'return_pct': return_pct,
        'final_capital': capital,
        'total_trades': total_trades,
        'profitable_trades': profitable_trades,
        'win_rate': profitable_trades / total_trades if total_trades > 0 else 0,
        'signals': signals
    }

# 6. 执行测试
print("\n📊 生成测试数据...")
test_data = generate_test_data(days=3)
print(f"✅ 生成 {len(test_data)} 条测试数据")

print("\n🔍 测试不同因子配置...")

configs = [
    ('基础16因子', features_30[:16]),
    ('标准30因子', features_30),
]

# 如果51因子配置存在，也测试
if 'features_51' in locals():
    configs.append(('完整51因子', features_51))

results = []
for name, feature_list in configs:
    print(f"   测试 {name} ({len(feature_list)}个特征)...")
    try:
        result = simple_backtest(test_data, feature_list)
        result['name'] = name
        result['feature_count'] = len(feature_list)
        results.append(result)
        
        status = "🟢" if result['return_pct'] > 0 else "🔴"
        print(f"   {status} {name}: 收益率 {result['return_pct']:+.2f}%, 交易 {result['total_trades']}次, 胜率 {result['win_rate']:.1%}")
        
    except Exception as e:
        print(f"   ❌ {name} 测试失败: {e}")

# 7. 输出结果
print(f"\n📈 测试结果汇总:")
print("=" * 80)

if results:
    # 按收益率排序
    results.sort(key=lambda x: x['return_pct'], reverse=True)
    
    for i, result in enumerate(results):
        status = "🟢 盈利" if result['return_pct'] > 0 else "🔴 亏损"
        print(f"{status} {result['name']}:")
        print(f"   特征数量: {result['feature_count']}个")
        print(f"   收益率: {result['return_pct']:+.2f}%")
        print(f"   最终资金: ${result['final_capital']:,.0f}")
        print(f"   交易次数: {result['total_trades']}")
        print(f"   胜率: {result['win_rate']:.1%}")
        print(f"   信号生成: {result['signals']}")
        print("-" * 40)
    
    best = results[0]
    if best['return_pct'] > 0:
        print(f"\n🎉 最佳策略: {best['name']}")
        print(f"   预期收益: {best['return_pct']:+.2f}%")
        print(f"   推荐使用: {best['feature_count']}因子配置")
    else:
        print(f"\n⚠️  所有配置均产生亏损，建议:")
        print(f"   1. 降低预测阈值 (< 0.51)")
        print(f"   2. 调整止损止盈参数")
        print(f"   3. 重新训练模型")

else:
    print("❌ 所有测试失败")

print(f"\n✅ 测试完成!")
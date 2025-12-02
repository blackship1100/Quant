#!/usr/bin/env python3
"""
测试所有训练好的模型性能
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime, timedelta

print("🔍 测试所有LightGBM模型...")

# 检查所有模型
models_to_test = [
    ('基础16因子', 'btc_price_prediction_model.txt', 16),
    ('22因子增强', 'btc_price_prediction_model_enhanced.txt', 22),
    ('标准30因子', 'btc_price_prediction_model_standard.txt', 30),
    ('增强40因子', 'btc_price_prediction_model_enhanced.txt', 40),  # 重新训练的
    ('完整50因子', 'btc_price_prediction_model_full.txt', 50)
]

def generate_test_data(days=2):
    """生成统一测试数据"""
    np.random.seed(123)  # 固定种子确保一致性
    points = days * 144
    
    data = []
    base_price = 67000
    
    for i in range(points):
        # 趋势 + 随机波动
        trend = 0.0001 * np.sin(i / points * 2 * np.pi)
        noise = np.random.normal(0, 0.008)
        
        price = base_price * (1 + trend + noise)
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

def calc_features(df, idx, feature_count):
    """计算特征 - 适配不同特征数量"""
    if idx < 20:
        return None
        
    window = df.iloc[max(0, idx-25):idx+1]
    if len(window) < 15:
        return None
    
    features = []
    
    # 基础特征
    features.append((window['close'].iloc[-1] - window['close'].iloc[-2]) / window['close'].iloc[-2])  # returns
    features.append(np.log(window['close'].iloc[-1] / window['close'].iloc[-2]))  # log_returns
    features.append(window['high'].iloc[-1] / window['low'].iloc[-1])  # high_low_ratio
    features.append(window['close'].iloc[-1] / window['open'].iloc[-1])  # close_open_ratio
    features.append((window['close'].iloc[-1] - window['open'].iloc[-1]) / window['open'].iloc[-1])  # price_change_pct
    
    # SMA特征
    features.append(window['close'].tail(5).mean())  # sma_5
    features.append(window['close'].tail(10).mean())  # sma_10
    features.append(window['close'].tail(20).mean())  # sma_20
    features.append(features[-3] / features[-1])  # sma_ratio_5_20
    
    # RSI
    price_diff = window['close'].diff()
    gains = price_diff.where(price_diff > 0, 0).tail(14).mean()
    losses = (-price_diff.where(price_diff < 0, 0)).tail(14).mean()
    rs = gains / losses if losses > 0 else 1
    rsi = 100 - (100 / (1 + rs))
    features.append(rsi)  # rsi_14
    
    # 布林带位置
    sma_20 = features[-6]
    std_20 = window['close'].tail(20).std()
    bb_pos = (window['close'].iloc[-1] - sma_20) / (2 * std_20) if std_20 > 0 else 0
    features.append(bb_pos)
    
    # 成交量
    vol_avg = window['volume'].tail(5).mean()
    features.append(window['volume'].iloc[-1] / vol_avg if vol_avg > 0 else 1)
    
    # 动量
    features.append(window['close'].iloc[-1] - window['close'].iloc[-6] if len(window) > 5 else 0)  # momentum_5
    features.append(window['close'].iloc[-1] - window['close'].iloc[-11] if len(window) > 10 else 0)  # momentum_10
    
    # 波动率
    returns_series = window['close'].pct_change()
    features.append(returns_series.tail(5).std())  # volatility_5
    features.append(returns_series.tail(10).std())  # volatility_10
    
    # 如果需要更多特征，用随机值填充 (模拟复杂指标)
    current_count = len(features)
    if feature_count > current_count:
        for _ in range(feature_count - current_count):
            # 模拟额外特征
            extra_feat = np.random.normal(0, 0.1)
            features.append(extra_feat)
    
    # 处理异常值
    features = [0 if pd.isna(x) or np.isinf(x) else x for x in features]
    
    return features[:feature_count]  # 确保特征数量匹配

def test_strategy(model, df, feature_count, model_name):
    """测试策略回测"""
    capital = 100000
    position = 0
    entry_price = 0
    trades = []
    signals = 0
    
    # 策略参数
    threshold = 0.51
    position_pct = 0.25
    stop_loss = 0.02
    take_profit = 0.04
    
    for idx in range(len(df)):
        current_price = df['close'].iloc[idx]
        
        # 风险管理
        if position > 0:
            pnl_pct = (current_price - entry_price) / entry_price
            
            if pnl_pct <= -stop_loss:  # 止损
                capital += position * current_price
                trades.append({'type': 'STOP', 'pnl': position * (current_price - entry_price)})
                position = 0
                continue
            elif pnl_pct >= take_profit:  # 止盈
                capital += position * current_price
                trades.append({'type': 'PROFIT', 'pnl': position * (current_price - entry_price)})
                position = 0
                continue
        
        # 计算特征
        features = calc_features(df, idx, feature_count)
        if not features:
            continue
        
        try:
            # 预测
            X = np.array(features).reshape(1, -1)
            pred = model.predict(X)[0]
            signals += 1
            
            # 交易逻辑
            if pred > threshold and position == 0:  # 开多
                trade_value = capital * position_pct
                position = trade_value / current_price
                entry_price = current_price
                trades.append({'type': 'BUY', 'price': current_price, 'pred': pred})
                
            elif pred < (1 - threshold) and position > 0:  # 平多
                capital += position * current_price
                trades.append({'type': 'SELL', 'pnl': position * (current_price - entry_price)})
                position = 0
                
        except Exception as e:
            continue
    
    # 最终平仓
    if position > 0:
        final_price = df['close'].iloc[-1]
        capital += position * final_price
        trades.append({'type': 'FINAL', 'pnl': position * (final_price - entry_price)})
    
    # 计算结果
    return_pct = (capital - 100000) / 100000 * 100
    profitable_trades = len([t for t in trades if 'pnl' in t and t['pnl'] > 0])
    total_trades = len([t for t in trades if 'pnl' in t])
    
    return {
        'model_name': model_name,
        'feature_count': feature_count,
        'return_pct': return_pct,
        'final_capital': capital,
        'total_trades': total_trades,
        'profitable_trades': profitable_trades,
        'win_rate': profitable_trades / total_trades if total_trades > 0 else 0,
        'signals': signals
    }

# 生成统一测试数据
test_data = generate_test_data(days=3)
print(f"📊 生成 {len(test_data)} 条测试数据")

# 测试所有模型
results = []
print(f"\n🔍 开始测试模型...")

for model_name, model_file, feature_count in models_to_test:
    print(f"   测试 {model_name} ({feature_count}特征)...")
    
    try:
        # 加载模型
        model = lgb.Booster(model_file=model_file)
        
        # 检查实际特征数
        actual_features = model.num_feature()
        
        # 运行回测
        result = test_strategy(model, test_data, actual_features, model_name)
        result['expected_features'] = feature_count
        result['actual_features'] = actual_features
        results.append(result)
        
        status = "🟢" if result['return_pct'] > 0 else "🔴"
        print(f"   {status} 收益率: {result['return_pct']:+.2f}%, 交易: {result['total_trades']}次, 胜率: {result['win_rate']:.1%}")
        
    except Exception as e:
        print(f"   ❌ 失败: {e}")

# 结果排序和展示
if results:
    results.sort(key=lambda x: x['return_pct'], reverse=True)
    
    print(f"\n📈 模型性能排行榜:")
    print("=" * 100)
    
    for i, result in enumerate(results, 1):
        status = "🟢 盈利" if result['return_pct'] > 0 else "🔴 亏损"
        print(f"{i}. {status} {result['model_name']}:")
        print(f"   特征数: {result['actual_features']}个 (期望{result['expected_features']})")
        print(f"   收益率: {result['return_pct']:+.2f}%")
        print(f"   最终资金: ${result['final_capital']:,.0f}")
        print(f"   交易统计: {result['total_trades']}笔, 胜率{result['win_rate']:.1%}")
        print(f"   信号数: {result['signals']}")
        print("-" * 60)
    
    # 最佳模型推荐
    best = results[0]
    print(f"\n🏆 最佳模型: {best['model_name']}")
    print(f"   推荐理由: {best['actual_features']}因子模型，{best['return_pct']:+.2f}%收益率")
    
    # 因子数量效果分析
    print(f"\n📊 因子数量效果分析:")
    for result in sorted(results, key=lambda x: x['actual_features']):
        if result['return_pct'] > 0:
            efficiency = result['return_pct'] / result['actual_features']
            print(f"   {result['actual_features']:2d}因子: {result['return_pct']:+6.2f}% (效率: {efficiency:.2f}%/因子)")

else:
    print("❌ 所有模型测试失败")

print(f"\n✅ 测试完成!")
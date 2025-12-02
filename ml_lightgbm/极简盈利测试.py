#!/usr/bin/env python3
"""
极简盈利测试 - 最简化的参数测试
"""

import warnings
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
import lightgbm as lgb
from datetime import datetime, timedelta

print("🚀 极简盈利测试...")

# 加载模型
model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
try:
    model = lgb.Booster(model_file=model_path)
    print("✅ 模型加载成功")
except:
    print("❌ 模型加载失败")
    exit(1)

def generate_simple_data(points=500):
    """生成简单测试数据"""
    np.random.seed(42)
    
    base_price = 67000
    data = []
    current_price = base_price
    
    for i in range(points):
        # 简单价格波动
        change = np.random.normal(0, 0.01)
        current_price = current_price * (1 + change)
        
        data.append({
            'timestamp': datetime(2024, 10, 1) + timedelta(minutes=i*5),
            'open': current_price * 0.9995,
            'high': current_price * 1.001,
            'low': current_price * 0.999,
            'close': current_price,
            'volume': 100 + np.random.uniform(-20, 20)
        })
    
    return pd.DataFrame(data)

def simple_features(df, idx):
    """计算简化特征"""
    if idx < 20:
        return None
    
    window = df.iloc[max(0, idx-20):idx+1]
    
    features = {
        'returns': (window['close'].iloc[-1] - window['close'].iloc[-2]) / window['close'].iloc[-2],
        'log_returns': np.log(window['close'].iloc[-1] / window['close'].iloc[-2]),
        'high_low_ratio': window['high'].iloc[-1] / window['low'].iloc[-1],
        'close_open_ratio': window['close'].iloc[-1] / window['open'].iloc[-1],
        'price_change_pct': (window['close'].iloc[-1] - window['open'].iloc[-1]) / window['open'].iloc[-1],
        'sma_5': window['close'].tail(5).mean(),
        'sma_10': window['close'].tail(10).mean(),
        'sma_20': window['close'].tail(20).mean(),
        'sma_ratio_5_20': window['close'].tail(5).mean() / window['close'].tail(20).mean(),
        'rsi_14': 50,  # 简化RSI
        'bb_position': 0,  # 简化布林带
        'volume_ratio': window['volume'].iloc[-1] / window['volume'].tail(5).mean(),
        'momentum_5': window['close'].iloc[-1] - window['close'].iloc[-6] if len(window) > 5 else 0,
        'momentum_10': window['close'].iloc[-1] - window['close'].iloc[-11] if len(window) > 10 else 0,
        'volatility_5': window['close'].pct_change().tail(5).std(),
        'volatility_10': window['close'].pct_change().tail(10).std()
    }
    
    # 处理NaN
    for k, v in features.items():
        if pd.isna(v) or np.isnan(v):
            features[k] = 0
    
    return features

def test_simple_strategy(df, threshold, position_pct):
    """测试简化策略"""
    
    feature_cols = ['returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
                   'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20', 'rsi_14', 'bb_position',
                   'volume_ratio', 'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10', 'price_change_pct']
    
    capital = 100000
    position = 0
    entry_price = 0
    trades = 0
    profitable = 0
    
    for idx in range(len(df)):
        price = df.iloc[idx]['close']
        
        # 简单止损止盈
        if position > 0:
            return_pct = (price - entry_price) / entry_price
            if return_pct <= -0.03 or return_pct >= 0.05:  # 固定止损止盈
                pnl = position * price - position * entry_price
                capital += pnl
                if pnl > 0:
                    profitable += 1
                trades += 1
                position = 0
                continue
        
        # 计算特征
        features = simple_features(df, idx)
        if not features:
            continue
        
        # 预测
        X = np.array([features[col] for col in feature_cols]).reshape(1, -1)
        pred_prob = model.predict(X)[0]
        
        # 交易逻辑
        if pred_prob > threshold and position == 0:  # 买入
            trade_value = capital * position_pct
            position = trade_value / price
            entry_price = price
            
        elif pred_prob < (1 - threshold) and position > 0:  # 卖出
            pnl = position * price - position * entry_price
            capital += pnl
            if pnl > 0:
                profitable += 1
            trades += 1
            position = 0
    
    # 最终平仓
    if position > 0:
        final_price = df['close'].iloc[-1]
        pnl = position * final_price - position * entry_price
        capital += pnl
        if pnl > 0:
            profitable += 1
        trades += 1
    
    total_return = (capital - 100000) / 100000
    win_rate = profitable / trades if trades > 0 else 0
    
    return {
        'threshold': threshold,
        'position_pct': position_pct,
        'total_return_pct': total_return * 100,
        'trades': trades,
        'win_rate': win_rate
    }

def main():
    print("📊 生成测试数据...")
    df = generate_simple_data(200)  # 减少数据量
    print(f"✅ 生成 {len(df)} 条数据")
    
    print("🔍 测试策略配置...")
    
    # 测试简化配置
    configs = [
        {'threshold': 0.55, 'position_pct': 0.2},
        {'threshold': 0.5, 'position_pct': 0.25},
        {'threshold': 0.45, 'position_pct': 0.3},
        {'threshold': 0.6, 'position_pct': 0.15}
    ]
    
    results = []
    
    for i, config in enumerate(configs):
        print(f"   测试 {i+1}/{len(configs)}: threshold={config['threshold']}, position={config['position_pct']:.0%}")
        
        result = test_simple_strategy(df, config['threshold'], config['position_pct'])
        results.append(result)
    
    # 排序结果
    results.sort(key=lambda x: x['total_return_pct'], reverse=True)
    
    print(f"\n📈 测试结果:")
    print("=" * 60)
    
    for i, result in enumerate(results):
        status = "🟢 盈利" if result['total_return_pct'] > 0 else "🔴 亏损"
        print(f"{status} 配置{i+1}: 收益率 {result['total_return_pct']:+.2f}%")
        print(f"   阈值: {result['threshold']}, 仓位: {result['position_pct']:.0%}")
        print(f"   交易: {result['trades']}次, 胜率: {result['win_rate']:.1%}")
        print("-" * 60)
    
    # 最佳配置
    best = results[0]
    if best['total_return_pct'] > 0:
        print(f"\n🎉 找到盈利配置!")
        print(f"✅ 最佳参数: threshold={best['threshold']}, position={best['position_pct']:.0%}")
        print(f"💰 预期收益: {best['total_return_pct']:+.2f}%")
        print(f"📊 交易次数: {best['trades']}, 胜率: {best['win_rate']:.1%}")
    else:
        print(f"\n⚠️ 所有配置都亏损")

if __name__ == "__main__":
    main()
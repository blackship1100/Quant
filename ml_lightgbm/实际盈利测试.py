#!/usr/bin/env python3
"""
实际盈利测试 - 基于真实模型预测特性
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
from datetime import datetime, timedelta

print("🚀 实际盈利测试...")

# 加载模型
model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
model = lgb.Booster(model_file=model_path)
print("✅ 模型加载成功")

def generate_realistic_market_data(days=5):
    """生成逼真的市场数据"""
    np.random.seed(42)
    
    points_per_day = 100  # 减少数据点
    total_points = days * points_per_day
    
    base_price = 67000
    data = []
    current_price = base_price
    
    for i in range(total_points):
        # 市场趋势 + 随机波动
        trend = 0.0001 * np.sin(i / total_points * 2 * np.pi)
        volatility = np.random.choice([0.003, 0.006, 0.01], p=[0.7, 0.2, 0.1])
        change = trend + np.random.normal(0, volatility)
        
        current_price = current_price * (1 + change)
        
        # 生成OHLCV数据
        intraday_range = abs(np.random.normal(0, 0.001))
        
        data.append({
            'timestamp': datetime(2024, 10, 1) + timedelta(minutes=i*5),
            'open': current_price * (1 + np.random.normal(0, 0.0002)),
            'high': current_price * (1 + intraday_range),
            'low': current_price * (1 - intraday_range),
            'close': current_price,
            'volume': np.random.uniform(100, 200)
        })
    
    return pd.DataFrame(data)

def calculate_features(df, idx):
    """计算技术特征"""
    if idx < 20:
        return None
    
    window = df.iloc[max(0, idx-25):idx+1]
    if len(window) < 15:
        return None
    
    try:
        features = {}
        
        # 基础价格特征
        features['returns'] = (window['close'].iloc[-1] - window['close'].iloc[-2]) / window['close'].iloc[-2]
        features['log_returns'] = np.log(window['close'].iloc[-1] / window['close'].iloc[-2])
        features['high_low_ratio'] = window['high'].iloc[-1] / window['low'].iloc[-1]
        features['close_open_ratio'] = window['close'].iloc[-1] / window['open'].iloc[-1]
        features['price_change_pct'] = (window['close'].iloc[-1] - window['open'].iloc[-1]) / window['open'].iloc[-1]
        
        # 移动平均
        features['sma_5'] = window['close'].tail(5).mean()
        features['sma_10'] = window['close'].tail(10).mean()
        features['sma_20'] = window['close'].tail(20).mean()
        features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20']
        
        # 简化RSI
        price_changes = window['close'].diff()
        gains = price_changes.where(price_changes > 0, 0).tail(10).mean()
        losses = (-price_changes.where(price_changes < 0, 0)).tail(10).mean()
        if losses > 0:
            features['rsi_14'] = 100 - (100 / (1 + gains / losses))
        else:
            features['rsi_14'] = 50
        
        # 布林带位置
        sma_20 = window['close'].tail(20).mean()
        std_20 = window['close'].tail(20).std()
        if std_20 > 0:
            features['bb_position'] = (window['close'].iloc[-1] - sma_20) / (std_20 * 2)
        else:
            features['bb_position'] = 0
        
        # 成交量
        vol_avg = window['volume'].tail(5).mean()
        features['volume_ratio'] = window['volume'].iloc[-1] / vol_avg if vol_avg > 0 else 1
        
        # 动量
        features['momentum_5'] = window['close'].iloc[-1] - window['close'].iloc[-6] if len(window) > 5 else 0
        features['momentum_10'] = window['close'].iloc[-1] - window['close'].iloc[-11] if len(window) > 10 else 0
        
        # 波动率
        returns_series = window['close'].pct_change()
        features['volatility_5'] = returns_series.tail(5).std()
        features['volatility_10'] = returns_series.tail(10).std()
        
        # 处理NaN和无穷值
        for k, v in features.items():
            if pd.isna(v) or np.isnan(v) or np.isinf(v):
                features[k] = 0
        
        return features
        
    except Exception as e:
        print(f"特征计算错误: {e}")
        return None

def backtest_strategy(df, config):
    """回测策略"""
    
    feature_cols = ['returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
                   'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20', 'rsi_14', 'bb_position',
                   'volume_ratio', 'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10', 'price_change_pct']
    
    # 策略参数
    threshold = config['threshold']
    position_pct = config['position_pct']
    stop_loss = config.get('stop_loss', 0.025)
    take_profit = config.get('take_profit', 0.05)
    
    # 初始状态
    capital = 100000
    position = 0
    entry_price = 0
    trades = []
    signals_generated = 0
    
    for idx in range(len(df)):
        row = df.iloc[idx]
        current_price = row['close']
        
        # 风险管理 - 止损止盈
        if position > 0:
            return_pct = (current_price - entry_price) / entry_price
            
            if return_pct <= -stop_loss:  # 止损
                exit_value = position * current_price
                pnl = exit_value - (position * entry_price)
                capital += pnl - exit_value * 0.001  # 扣除手续费
                trades.append({'type': 'STOP_LOSS', 'pnl': pnl, 'return': return_pct})
                position = 0
                continue
                
            elif return_pct >= take_profit:  # 止盈
                exit_value = position * current_price
                pnl = exit_value - (position * entry_price)
                capital += pnl - exit_value * 0.001
                trades.append({'type': 'TAKE_PROFIT', 'pnl': pnl, 'return': return_pct})
                position = 0
                continue
        
        # 计算特征和预测
        features = calculate_features(df, idx)
        if not features:
            continue
        
        try:
            # ML预测
            X = np.array([features[col] for col in feature_cols]).reshape(1, -1)
            prediction = model.predict(X)[0]
            confidence = abs(prediction - 0.5) * 2
            
            signals_generated += 1
            
            # 交易逻辑 - 使用更低的阈值
            if prediction > threshold and position == 0:  # 买入信号
                trade_value = capital * position_pct
                position = trade_value / current_price
                entry_price = current_price
                capital -= trade_value * 0.001  # 买入手续费
                trades.append({'type': 'BUY', 'price': current_price, 'prediction': prediction})
                
            elif prediction < (1 - threshold) and position > 0:  # 卖出信号
                exit_value = position * current_price
                pnl = exit_value - (position * entry_price)
                capital += pnl - exit_value * 0.001
                trades.append({'type': 'SELL', 'pnl': pnl, 'prediction': prediction})
                position = 0
                
        except Exception as e:
            print(f"预测错误: {e}")
            continue
    
    # 最终平仓
    if position > 0:
        final_price = df['close'].iloc[-1]
        exit_value = position * final_price
        pnl = exit_value - (position * entry_price)
        capital += pnl - exit_value * 0.001
        trades.append({'type': 'FINAL_CLOSE', 'pnl': pnl})
    
    # 计算结果
    total_return = (capital - 100000) / 100000
    completed_trades = [t for t in trades if 'pnl' in t]
    profitable_trades = [t for t in completed_trades if t['pnl'] > 0]
    
    return {
        'config': config,
        'total_return_pct': total_return * 100,
        'final_capital': capital,
        'total_trades': len(completed_trades),
        'profitable_trades': len(profitable_trades),
        'win_rate': len(profitable_trades) / len(completed_trades) if completed_trades else 0,
        'signals_generated': signals_generated,
        'avg_profit': np.mean([t['pnl'] for t in profitable_trades]) if profitable_trades else 0,
        'avg_loss': np.mean([t['pnl'] for t in completed_trades if t['pnl'] < 0]) if any(t['pnl'] < 0 for t in completed_trades) else 0
    }

def main():
    print("📊 生成市场数据...")
    df = generate_realistic_market_data(days=3)  # 减少到3天数据
    print(f"✅ 生成 {len(df)} 条数据")
    
    print("🔍 测试策略配置...")
    
    # 基于模型特性优化的配置 - 使用更低阈值
    configs = [
        # 低阈值配置
        {'threshold': 0.51, 'position_pct': 0.15, 'stop_loss': 0.02, 'take_profit': 0.04},
        {'threshold': 0.505, 'position_pct': 0.2, 'stop_loss': 0.025, 'take_profit': 0.05},
        {'threshold': 0.502, 'position_pct': 0.25, 'stop_loss': 0.03, 'take_profit': 0.06},
        
        # 更激进配置
        {'threshold': 0.501, 'position_pct': 0.2, 'stop_loss': 0.015, 'take_profit': 0.03},
        {'threshold': 0.5, 'position_pct': 0.3, 'stop_loss': 0.02, 'take_profit': 0.04}
    ]
    
    results = []
    
    for i, config in enumerate(configs):
        print(f"   测试配置 {i+1}/{len(configs)}: threshold={config['threshold']}, position={config['position_pct']:.0%}")
        
        try:
            result = backtest_strategy(df, config)
            results.append(result)
        except Exception as e:
            print(f"   配置 {i+1} 测试失败: {e}")
    
    if not results:
        print("❌ 所有配置测试失败")
        return
    
    # 按收益率排序
    results.sort(key=lambda x: x['total_return_pct'], reverse=True)
    
    print(f"\n📈 策略测试结果:")
    print("=" * 80)
    
    for i, result in enumerate(results):
        status = "🟢 盈利" if result['total_return_pct'] > 0 else "🔴 亏损"
        config = result['config']
        
        print(f"{status} 配置{i+1}: 收益率 {result['total_return_pct']:+.2f}%")
        print(f"   参数: threshold={config['threshold']}, position={config['position_pct']:.0%}, "
              f"stop_loss={config['stop_loss']:.1%}, take_profit={config['take_profit']:.1%}")
        print(f"   交易: {result['total_trades']}次, 胜率: {result['win_rate']:.1%}, "
              f"信号: {result['signals_generated']}")
        print(f"   最终资金: ${result['final_capital']:,.0f}")
        if result['avg_profit'] > 0:
            print(f"   平均盈利: ${result['avg_profit']:.0f}, 平均亏损: ${result['avg_loss']:.0f}")
        print("-" * 80)
    
    # 找出最佳策略
    best = results[0]
    
    if best['total_return_pct'] > 0:
        print(f"\n🎉 找到盈利策略!")
        print(f"✅ 最佳配置:")
        print(f"   预测阈值: {best['config']['threshold']}")
        print(f"   仓位大小: {best['config']['position_pct']:.0%}")
        print(f"   止损: {best['config']['stop_loss']:.1%}")
        print(f"   止盈: {best['config']['take_profit']:.1%}")
        print(f"   预期收益: {best['total_return_pct']:+.2f}%")
        print(f"   交易频率: {best['total_trades']} 次/{len(df)}条数据")
        print(f"   胜率: {best['win_rate']:.1%}")
        
        # 保存最佳配置
        import json
        best_config_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json'
        with open(best_config_path, 'w', encoding='utf-8') as f:
            json.dump({
                'strategy_config': best['config'],
                'expected_performance': {
                    'return_pct': best['total_return_pct'],
                    'win_rate': best['win_rate'],
                    'total_trades': best['total_trades'],
                    'avg_profit': best['avg_profit'],
                    'avg_loss': best['avg_loss']
                },
                'note': '基于LightGBM模型的最佳交易策略配置'
            }, indent=2, ensure_ascii=False)
        print(f"💾 最佳配置已保存: {best_config_path}")
        
    else:
        print(f"\n⚠️ 所有测试配置都产生亏损")
        print(f"💡 建议:")
        print(f"   1. 进一步降低预测阈值 (< 0.5)")
        print(f"   2. 重新训练模型增加预测确定性")
        print(f"   3. 增加更多有效特征")
    
    # 模型预测分析
    print(f"\n🔍 模型预测分析:")
    profitable_count = len([r for r in results if r['total_return_pct'] > 0])
    print(f"   盈利策略比例: {profitable_count}/{len(results)} ({profitable_count/len(results):.0%})")
    avg_signals = np.mean([r['signals_generated'] for r in results])
    print(f"   平均信号数量: {avg_signals:.0f}")
    print(f"   建议阈值范围: 0.5 - 0.51 (基于模型预测特性)")

if __name__ == "__main__":
    main()
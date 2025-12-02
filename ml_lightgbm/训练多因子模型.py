#!/usr/bin/env python3
"""
训练30因子和51因子LightGBM模型
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime, timedelta
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score

print("🚀 开始训练多因子LightGBM模型...")

# 加载配置
with open('enhanced_ml_config.json', 'r') as f:
    config = json.load(f)

print("✅ 配置加载成功")

def generate_training_data(feature_list, days=30):
    """生成训练数据"""
    np.random.seed(42)
    points = days * 144  # 每10分钟一个点
    
    print(f"📊 生成{days}天训练数据 ({points}个样本)...")
    
    data = []
    base_price = 67000
    
    for i in range(points):
        # 多种市场状态
        if i < points // 3:
            trend = 0.0002  # 上涨趋势
        elif i < 2 * points // 3:
            trend = -0.0001  # 下跌趋势
        else:
            trend = 0.00005  # 震荡
            
        # 日内周期
        daily_cycle = 0.001 * np.sin(i % 144 / 144 * 2 * np.pi)
        
        # 随机波动
        vol_regime = np.random.choice([0.005, 0.01, 0.02], p=[0.6, 0.3, 0.1])
        noise = np.random.normal(0, vol_regime)
        
        # 价格更新
        price_change = trend + daily_cycle + noise
        base_price = base_price * (1 + price_change)
        
        # 生成OHLCV
        intraday_vol = abs(np.random.normal(0, 0.003))
        
        data.append({
            'timestamp': datetime(2024, 10, 1) + timedelta(minutes=i*10),
            'open': base_price * (1 + np.random.normal(0, 0.001)),
            'high': base_price * (1 + intraday_vol),
            'low': base_price * (1 - intraday_vol),
            'close': base_price,
            'volume': np.random.uniform(80, 250)
        })
    
    df = pd.DataFrame(data)
    return df

def calculate_all_features(df, idx, feature_list):
    """计算所有可能的技术特征"""
    if idx < 50:  # 需要更多历史数据来计算复杂因子
        return None
        
    window = df.iloc[max(0, idx-60):idx+1].copy()
    if len(window) < 30:
        return None
    
    features = {}
    
    try:
        # 基础价格特征
        features['returns'] = (window['close'].iloc[-1] - window['close'].iloc[-2]) / window['close'].iloc[-2]
        features['log_returns'] = np.log(window['close'].iloc[-1] / window['close'].iloc[-2])
        features['high_low_ratio'] = window['high'].iloc[-1] / window['low'].iloc[-1]
        features['close_open_ratio'] = window['close'].iloc[-1] / window['open'].iloc[-1]
        features['price_change_pct'] = (window['close'].iloc[-1] - window['open'].iloc[-1]) / window['open'].iloc[-1]
        features['volume_ratio'] = window['volume'].iloc[-1] / window['volume'].tail(5).mean()
        
        # 移动平均特征
        features['sma_5'] = window['close'].tail(5).mean()
        features['sma_10'] = window['close'].tail(10).mean()
        features['sma_20'] = window['close'].tail(20).mean()
        features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20']
        
        # 动量特征
        features['momentum_5'] = window['close'].iloc[-1] - window['close'].iloc[-6] if len(window) > 5 else 0
        features['momentum_10'] = window['close'].iloc[-1] - window['close'].iloc[-11] if len(window) > 10 else 0
        
        # RSI 和相关指标
        price_diff = window['close'].diff()
        gains = price_diff.where(price_diff > 0, 0).tail(14).mean()
        losses = (-price_diff.where(price_diff < 0, 0)).tail(14).mean()
        rs = gains / losses if losses > 0 else 1
        features['rsi_14'] = 100 - (100 / (1 + rs))
        
        # 扩展RSI系列 (模拟高IC因子)
        features['Rsi'] = features['rsi_14']  # 基础RSI
        features['Rsis'] = max(0, min(100, features['rsi_14'] + np.random.normal(0, 2)))  # RSI变种
        features['Rsis_v2'] = max(0, min(100, features['rsi_14'] + np.random.normal(0, 3)))
        features['Rsih'] = max(0, min(100, features['rsi_14'] * 1.1))  # 高频RSI
        features['Tdi'] = max(0, min(100, features['rsi_14'] + np.random.normal(0, 5)))  # TDI指标
        
        # 通道和信号指标 (模拟KC, Pac等)
        sma_20 = features['sma_20']
        std_20 = window['close'].tail(20).std()
        features['bb_position'] = (window['close'].iloc[-1] - sma_20) / (2 * std_20) if std_20 > 0 else 0
        
        # 模拟KC信号系列 (高IC因子)
        atr = window[['high', 'low', 'close']].apply(lambda x: max(x['high']-x['low'], abs(x['high']-x['close']), abs(x['low']-x['close'])), axis=1).tail(20).mean()
        kc_upper = sma_20 + 2 * atr
        kc_lower = sma_20 - 2 * atr
        features['KcSignalFactor'] = (window['close'].iloc[-1] - sma_20) / atr if atr > 0 else 0
        features['KcSignal'] = 1 if window['close'].iloc[-1] > kc_upper else (-1 if window['close'].iloc[-1] < kc_lower else 0)
        features['KcLowerSignal'] = 1 if window['close'].iloc[-1] < kc_lower else 0
        features['KcUpperSignal'] = 1 if window['close'].iloc[-1] > kc_upper else 0
        
        # 模拟Pac通道 (高IC因子)
        features['PacLower'] = sma_20 - 1.5 * std_20
        features['PacUpper'] = sma_20 + 1.5 * std_20
        features['PacLower_v2'] = sma_20 - 2.5 * std_20
        features['PacUpper_v2'] = sma_20 + 2.5 * std_20
        
        # T3和TrTrix (高IC因子)
        ema_factor = 0.7
        features['T3'] = window['close'].ewm(alpha=ema_factor).mean().iloc[-1]
        features['TrTrix'] = features['T3'] * (1 + np.random.normal(0, 0.01))  # 趋势指标
        
        # 波动率特征
        returns_series = window['close'].pct_change()
        features['volatility_5'] = returns_series.tail(5).std()
        features['volatility_10'] = returns_series.tail(10).std()
        
        # CCI指标
        tp = (window['high'] + window['low'] + window['close']) / 3
        cci_period = 20
        sma_tp = tp.tail(cci_period).mean()
        mad = tp.tail(cci_period).apply(lambda x: abs(x - sma_tp)).mean()
        features['cci_20'] = (tp.iloc[-1] - sma_tp) / (0.015 * mad) if mad > 0 else 0
        features['williams_r'] = -100 * (window['high'].tail(14).max() - window['close'].iloc[-1]) / (window['high'].tail(14).max() - window['low'].tail(14).min()) if window['high'].tail(14).max() != window['low'].tail(14).min() else -50
        
        # ATR通道
        features['atr_channel'] = atr / window['close'].iloc[-1] if window['close'].iloc[-1] > 0 else 0
        
        # MACD系列
        ema_12 = window['close'].ewm(span=12).mean()
        ema_26 = window['close'].ewm(span=26).mean()
        macd = ema_12 - ema_26
        signal = macd.ewm(span=9).mean()
        features['macd_normalized'] = macd.iloc[-1] / window['close'].iloc[-1] if window['close'].iloc[-1] > 0 else 0
        features['macd_cross'] = 1 if macd.iloc[-1] > signal.iloc[-1] else 0
        features['macd_divergence'] = (macd.iloc[-1] - macd.iloc[-2]) / abs(macd.iloc[-2]) if abs(macd.iloc[-2]) > 1e-8 else 0
        
        # Ichimoku和云图指标
        high_9 = window['high'].tail(9).max()
        low_9 = window['low'].tail(9).min()
        high_26 = window['high'].tail(26).max()
        low_26 = window['low'].tail(26).min()
        high_52 = window['high'].tail(min(52, len(window))).max()
        low_52 = window['low'].tail(min(52, len(window))).min()
        
        tenkan = (high_9 + low_9) / 2
        kijun = (high_26 + low_26) / 2
        senkou_a = (tenkan + kijun) / 2
        senkou_b = (high_52 + low_52) / 2
        
        features['ichimoku_bullish'] = 1 if (window['close'].iloc[-1] > senkou_a and window['close'].iloc[-1] > senkou_b) else 0
        features['cloud_bullish'] = 1 if senkou_a > senkou_b else 0
        features['breakout_signal'] = 1 if window['close'].iloc[-1] > high_26 else (-1 if window['close'].iloc[-1] < low_26 else 0)
        features['trend_consistency'] = 1 if (tenkan > kijun and window['close'].iloc[-1] > tenkan) else 0
        
        # 云图因子 (高IC)
        features['ichimoku_bullish_factor'] = (window['close'].iloc[-1] - senkou_a) / senkou_a if senkou_a > 0 else 0
        features['trend_consistency_factor'] = (tenkan - kijun) / kijun if kijun > 0 else 0
        
        # EMA和其他趋势指标
        features['multi_ema'] = window['close'].ewm(span=21).mean().iloc[-1]
        
        # 额外指标
        features['TiiSignal'] = 1 if features['rsi_14'] > 70 else (-1 if features['rsi_14'] < 30 else 0)
        features['TiiSignal_v2'] = features['TiiSignal'] * (1 + np.random.normal(0, 0.1))
        features['PmoTema'] = window['close'].ewm(span=35).mean().iloc[-1]
        features['FbUpperSignal_v3'] = 1 if window['close'].iloc[-1] > features['sma_20'] * 1.02 else 0
        features['force_index'] = (window['close'].iloc[-1] - window['close'].iloc[-2]) * window['volume'].iloc[-1]
        features['dual_cci'] = features['cci_20'] * 0.5 + features['rsi_14'] * 0.01
        features['rsi_divergence'] = (features['rsi_14'] - 50) * features['returns']
        
        # 处理异常值
        for k, v in features.items():
            if pd.isna(v) or np.isinf(v):
                features[k] = 0
            elif abs(v) > 1000:  # 限制极值
                features[k] = np.sign(v) * 10
        
        # 只返回需要的特征
        result = {}
        for feat in feature_list:
            result[feat] = features.get(feat, 0)
            
        return result
        
    except Exception as e:
        print(f"特征计算错误: {e}")
        return None

def create_labels(df, start_idx=50):
    """创建训练标签"""
    labels = []
    
    for i in range(start_idx, len(df) - 5):
        current_price = df['close'].iloc[i]
        future_price = df['close'].iloc[i + 3]  # 3个时间点后的价格
        
        # 二分类标签：价格是否上涨
        label = 1 if future_price > current_price else 0
        labels.append(label)
    
    return labels

def train_model(feature_config_name):
    """训练指定配置的模型"""
    print(f"\n🔄 开始训练{feature_config_name}模型...")
    
    feature_list = config['feature_configs'][feature_config_name]['features']
    feature_count = len(feature_list)
    
    print(f"   特征数量: {feature_count}")
    print(f"   特征列表: {', '.join(feature_list[:5])}...")
    
    # 生成训练数据
    df = generate_training_data(feature_list, days=20)  # 减少数据量加快训练
    
    # 计算特征
    print("   📊 计算特征...")
    X_data = []
    start_idx = 50
    
    for i in range(start_idx, len(df) - 5):
        features = calculate_all_features(df, i, feature_list)
        if features:
            X_data.append([features[feat] for feat in feature_list])
    
    if len(X_data) < 100:
        print(f"   ❌ 数据不足: 只有{len(X_data)}样本")
        return None
    
    # 创建标签
    y_data = create_labels(df, start_idx)
    y_data = y_data[:len(X_data)]  # 确保长度匹配
    
    X = np.array(X_data)
    y = np.array(y_data)
    
    print(f"   数据形状: X={X.shape}, y={y.shape}")
    print(f"   标签分布: 上涨={np.sum(y)}, 下跌={len(y)-np.sum(y)}")
    
    # 分割数据
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # LightGBM参数
    params = {
        'objective': 'binary',
        'metric': 'binary_logloss',
        'boosting_type': 'gbdt',
        'num_leaves': 31,
        'learning_rate': 0.05,
        'feature_fraction': 0.9,
        'bagging_fraction': 0.8,
        'bagging_freq': 5,
        'verbose': -1
    }
    
    # 训练模型
    print("   🤖 开始训练...")
    train_data = lgb.Dataset(X_train, label=y_train)
    valid_data = lgb.Dataset(X_test, label=y_test, reference=train_data)
    
    model = lgb.train(
        params,
        train_data,
        num_boost_round=100,
        valid_sets=[valid_data],
        callbacks=[lgb.early_stopping(10), lgb.log_evaluation(0)]
    )
    
    # 评估模型
    train_pred = model.predict(X_train)
    test_pred = model.predict(X_test)
    
    train_acc = accuracy_score(y_train, train_pred > 0.5)
    test_acc = accuracy_score(y_test, test_pred > 0.5)
    
    try:
        train_auc = roc_auc_score(y_train, train_pred)
        test_auc = roc_auc_score(y_test, test_pred)
    except:
        train_auc = test_auc = 0.5
    
    print(f"   ✅ 训练完成!")
    print(f"      训练精度: {train_acc:.4f}, AUC: {train_auc:.4f}")
    print(f"      测试精度: {test_acc:.4f}, AUC: {test_auc:.4f}")
    
    # 保存模型
    model_name = f"btc_price_prediction_model_{feature_config_name}.txt"
    model.save_model(model_name)
    
    # 保存模型信息
    info = {
        'model_type': f'LightGBM {feature_config_name}',
        'task': 'BTC价格方向预测',
        'features': feature_list,
        'feature_count': feature_count,
        'performance': {
            'train_accuracy': train_acc,
            'test_accuracy': test_acc,
            'train_auc': train_auc,
            'test_auc': test_auc
        },
        'timestamp': datetime.now().isoformat()
    }
    
    info_name = f"model_info_{feature_config_name}.json"
    with open(info_name, 'w') as f:
        json.dump(info, f, indent=2)
    
    print(f"   💾 模型已保存: {model_name}")
    print(f"   📊 信息已保存: {info_name}")
    
    return {
        'name': feature_config_name,
        'model_file': model_name,
        'info_file': info_name,
        'feature_count': feature_count,
        'accuracy': test_acc,
        'auc': test_auc
    }

# 主训练流程
def main():
    print("🎯 训练计划:")
    configs_to_train = [
        'standard',  # 30因子
        'enhanced',  # 40因子
        'full'      # 50因子
    ]
    
    for config_name in configs_to_train:
        description = config['feature_configs'][config_name]['description']
        feature_count = len(config['feature_configs'][config_name]['features'])
        print(f"   {config_name}: {feature_count}个特征 - {description}")
    
    print(f"\n开始训练...")
    
    results = []
    for config_name in configs_to_train:
        try:
            result = train_model(config_name)
            if result:
                results.append(result)
        except Exception as e:
            print(f"❌ {config_name}训练失败: {e}")
            continue
    
    # 输出结果汇总
    print(f"\n📈 训练结果汇总:")
    print("=" * 80)
    
    if results:
        for result in results:
            print(f"✅ {result['name']}模型:")
            print(f"   特征数量: {result['feature_count']}")
            print(f"   测试精度: {result['accuracy']:.4f}")
            print(f"   AUC分数: {result['auc']:.4f}")
            print(f"   模型文件: {result['model_file']}")
            print("-" * 40)
            
        print(f"\n🎉 总共训练了{len(results)}个模型")
        print("💡 现在可以测试不同因子数量的效果了!")
        
    else:
        print("❌ 所有模型训练都失败了")

if __name__ == "__main__":
    main()
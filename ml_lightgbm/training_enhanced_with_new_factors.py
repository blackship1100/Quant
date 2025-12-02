#!/usr/bin/env python3
"""
使用真实ClickHouse数据训练LightGBM模型 - 增强版
新增因子：MACD, CCI, Ichimoku, Cloud, Breakout, Trend
总特征数：16 (原有) + 6 (新增) = 22个特征
"""

import sys
import os
import warnings
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

warnings.filterwarnings('ignore')

# 添加路径
sys.path.append('/home/jovyan/work/lxk/quant')
sys.path.append('/home/jovyan/work')

print("🚀 开始使用真实数据训练增强版LightGBM模型...")
print("   新增因子: MACD, CCI, Ichimoku, Cloud, Breakout, Trend")

# 检查必要的库
try:
    import lightgbm as lgb
    from sklearn.metrics import accuracy_score, roc_auc_score, classification_report
    import polars as pl
    print("✅ 所有必要库已导入")
except ImportError as e:
    print(f"❌ 缺少必要库: {e}")
    sys.exit(1)


def get_real_trading_data():
    """获取真实的交易数据"""
    print("\n📊 连接ClickHouse获取真实交易数据...")

    try:
        # 直接使用ClickHouseProvider
        from data.providers.clickhouse_provider import ClickHouseProvider

        provider = ClickHouseProvider()
        if not provider.connect():
            print("❌ ClickHouse连接失败")
            return None

        print("✅ ClickHouse连接成功")

        # 获取BTCUSDT近期更多数据（用于计算云图需要更长周期）
        end_time = datetime.now()
        start_time = end_time - timedelta(days=10)  # 获取10天数据（足够计算211周期的因子）

        print(f"🔍 获取时间范围: {start_time} 到 {end_time}")

        # 查询数据
        query = f"""
        SELECT
            timestamp,
            open,
            high,
            low,
            close,
            volume
        FROM klines_1m
        WHERE symbol = 'BTCUSDT'
          AND timestamp >= {int(start_time.timestamp() * 1000)}
          AND timestamp <= {int(end_time.timestamp() * 1000)}
        ORDER BY timestamp
        """

        result = provider.client.query(query)

        if not result.result_rows:
            print("❌ 没有获取到数据")
            return None

        # 转换为DataFrame
        data = []
        for row in result.result_rows:
            timestamp_ms = int(row[0])
            dt = datetime.fromtimestamp(timestamp_ms / 1000)

            data.append({
                'timestamp': dt,
                'open': float(row[1]),
                'high': float(row[2]),
                'low': float(row[3]),
                'close': float(row[4]),
                'volume': float(row[5])
            })

        df = pd.DataFrame(data)
        df = df.sort_values('timestamp').reset_index(drop=True)

        provider.disconnect()
        print(f"✅ 成功获取 {len(df)} 条真实交易数据")
        return df

    except Exception as e:
        print(f"❌ 获取真实数据失败: {e}")
        print(f"   错误详情: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        print("\n🔄 使用模拟数据代替...")
        return generate_realistic_data()


def generate_realistic_data():
    """生成逼真的交易数据（用于测试）"""
    print("📊 生成逼真的BTCUSDT数据...")

    np.random.seed(42)
    n_samples = 15000  # 生成更多样本以支持长周期指标

    # 基于真实BTC价格模式生成数据
    base_price = 67000
    prices = [base_price]

    for i in range(1, n_samples):
        prev_price = prices[-1]
        trend = 0.0001 * np.random.choice([-1, 1], p=[0.4, 0.6])
        volatility = np.random.normal(0, 0.012)
        price_change = prev_price * (trend + volatility)
        new_price = prev_price + price_change
        new_price = max(new_price, base_price * 0.7)
        new_price = min(new_price, base_price * 1.4)
        prices.append(new_price)

    # 创建OHLCV数据
    data = []
    for i, price in enumerate(prices):
        daily_vol = abs(np.random.normal(0, 0.008))
        high = price * (1 + daily_vol)
        low = price * (1 - daily_vol)
        open_price = price + np.random.normal(0, price * 0.003)
        close_price = price
        volume = np.random.uniform(50, 200)

        data.append({
            'timestamp': datetime(2024, 10, 1) + timedelta(minutes=i),
            'open': open_price,
            'high': high,
            'low': low,
            'close': close_price,
            'volume': volume
        })

    df = pd.DataFrame(data)
    print(f"✅ 模拟数据生成完成: {len(df)} 个数据点")
    return df


def calculate_technical_indicators_enhanced(df):
    """
    计算增强版技术指标（22个特征）
    包括：原有16个 + 新增6个 (MACD, CCI, Ichimoku, Cloud, Breakout, Trend)
    """
    print("🔧 计算增强版技术指标因子（22个特征）...")

    # ========== 原有16个特征 ==========

    # 基础价格特征
    df['returns'] = df['close'].pct_change()
    df['log_returns'] = np.log(df['close'] / df['close'].shift(1))
    df['high_low_ratio'] = df['high'] / df['low']
    df['close_open_ratio'] = df['close'] / df['open']
    df['price_change_pct'] = (df['close'] - df['open']) / df['open']

    # 移动平均线
    df['sma_5'] = df['close'].rolling(5).mean()
    df['sma_10'] = df['close'].rolling(10).mean()
    df['sma_20'] = df['close'].rolling(20).mean()
    df['sma_ratio_5_20'] = df['sma_5'] / df['sma_20']

    # RSI
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    # 布林带位置
    bb_middle = df['close'].rolling(20).mean()
    bb_std = df['close'].rolling(20).std()
    bb_upper = bb_middle + (bb_std * 2)
    bb_lower = bb_middle - (bb_std * 2)
    df['bb_position'] = (df['close'] - bb_lower) / (bb_upper - bb_lower)

    # 成交量比率
    volume_sma_5 = df['volume'].rolling(5).mean()
    df['volume_ratio'] = df['volume'] / volume_sma_5

    # 动量指标
    df['momentum_5'] = df['close'] - df['close'].shift(5)
    df['momentum_10'] = df['close'] - df['close'].shift(10)

    # 波动率
    df['volatility_5'] = df['returns'].rolling(5).std()
    df['volatility_10'] = df['returns'].rolling(10).std()

    print("   ✅ 原有16个特征计算完成")

    # ========== 新增6个因子 ==========

    # 1. MACD因子
    print("   计算MACD因子...")
    ema_12 = df['close'].ewm(span=12, adjust=False).mean()
    ema_26 = df['close'].ewm(span=26, adjust=False).mean()
    dif = ema_12 - ema_26
    dea = dif.ewm(span=9, adjust=False).mean()
    macd = 2 * (dif - dea)
    macd_ma = macd.rolling(9).mean()
    df['macd_normalized'] = (macd / macd_ma) - 1
    df['macd_normalized'] = df['macd_normalized'].replace([np.inf, -np.inf], 0)

    # 2. CCI因子
    print("   计算CCI因子...")
    tp = (df['high'] + df['low'] + df['close']) / 3
    tp_ma = tp.rolling(20).mean()
    mad = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    df['cci_20'] = (tp - tp_ma) / (0.015 * mad)
    df['cci_20'] = df['cci_20'].replace([np.inf, -np.inf], 0)

    # 3. Ichimoku Bullish因子（转换线 > 基准线）
    print("   计算Ichimoku看涨因子...")
    tenkan_period = 7
    kijun_period = 211

    tenkan_high = df['high'].rolling(tenkan_period).max()
    tenkan_low = df['low'].rolling(tenkan_period).min()
    tenkan_sen = (tenkan_high + tenkan_low) / 2

    kijun_high = df['high'].rolling(kijun_period).max()
    kijun_low = df['low'].rolling(kijun_period).min()
    kijun_sen = (kijun_high + kijun_low) / 2

    df['ichimoku_bullish'] = (tenkan_sen > kijun_sen).astype(float)

    # 4. Cloud Bullish因子（先行带A > 先行带B）
    print("   计算云图看涨因子...")
    senkou_span_b_period = 120

    senkou_span_a = (tenkan_sen + kijun_sen) / 2

    senkou_b_high = df['high'].rolling(senkou_span_b_period).max()
    senkou_b_low = df['low'].rolling(senkou_span_b_period).min()
    senkou_span_b = (senkou_b_high + senkou_b_low) / 2

    df['cloud_bullish'] = (senkou_span_a > senkou_span_b).astype(float)

    # 5. Breakout Signal因子（突破25周期高点）
    print("   计算突破信号因子...")
    breakout_period = 25
    breakout_high = df['high'].rolling(breakout_period).max()
    df['breakout_signal'] = (df['close'] >= breakout_high).astype(float)

    # 6. Trend Consistency因子（价格 > 171周期EMA）
    print("   计算趋势一致性因子...")
    ema_171 = df['close'].ewm(span=171, adjust=False).mean()
    df['trend_consistency'] = (df['close'] > ema_171).astype(float)

    # 填充NaN
    df = df.fillna(0)

    print(f"✅ 增强版特征计算完成")
    print(f"   原有特征: 16个")
    print(f"   新增特征: 6个 (MACD, CCI, Ichimoku, Cloud, Breakout, Trend)")
    print(f"   总特征数: 22个")

    return df


def create_trading_labels(df):
    """创建交易标签"""
    print("🎯 创建交易预测标签...")

    # 预测未来5分钟的价格方向
    future_periods = 5
    df['future_price'] = df['close'].shift(-future_periods)
    df['future_return'] = (df['future_price'] - df['close']) / df['close']

    # 创建分类标签：1=上涨超过0.1%, 0=其他
    threshold = 0.001  # 0.1%
    df['target'] = (df['future_return'] > threshold).astype(int)

    # 创建回归标签
    df['target_regression'] = df['future_return']

    print(f"✅ 标签创建完成")
    print(f"   分类标签分布: 上涨={df['target'].sum()}, 其他={(~df['target'].astype(bool)).sum()}")
    print(f"   上涨比例: {df['target'].mean():.3f}")

    return df


def train_lightgbm_model_enhanced(df):
    """训练增强版LightGBM模型（22个特征）"""
    print("\n🤖 开始训练增强版LightGBM价格预测模型（22个特征）...")

    # 特征选择（22个特征）
    feature_columns = [
        # 原有16个
        'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
        'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
        'rsi_14', 'bb_position', 'volume_ratio',
        'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
        'price_change_pct',
        # 新增6个
        'macd_normalized', 'cci_20', 'ichimoku_bullish', 'cloud_bullish',
        'breakout_signal', 'trend_consistency'
    ]

    # 清理数据
    df_clean = df.dropna()
    if len(df_clean) < 500:
        print(f"❌ 清理后数据不足: {len(df_clean)} < 500")
        return None

    print(f"📊 清理后数据: {len(df_clean)} 样本")

    # 准备训练数据
    X = df_clean[feature_columns]
    y = df_clean['target']

    # 时间序列分割（80/20）
    split_idx = int(0.8 * len(df_clean))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    print(f"📊 训练集: {len(X_train)} 样本 (上涨比例: {y_train.mean():.3f})")
    print(f"📊 测试集: {len(X_test)} 样本 (上涨比例: {y_test.mean():.3f})")

    # LightGBM数据集
    train_data = lgb.Dataset(X_train, label=y_train)
    valid_data = lgb.Dataset(X_test, label=y_test, reference=train_data)

    # 模型参数
    params = {
        'objective': 'binary',
        'metric': 'binary_logloss',
        'boosting_type': 'gbdt',
        'num_leaves': 31,
        'learning_rate': 0.05,
        'feature_fraction': 0.9,
        'bagging_fraction': 0.8,
        'bagging_freq': 5,
        'verbose': -1,
        'random_state': 42,
        'min_data_in_leaf': 20
    }

    print("🚀 开始模型训练...")

    # 训练模型
    model = lgb.train(
        params,
        train_data,
        valid_sets=[train_data, valid_data],
        valid_names=['train', 'eval'],
        num_boost_round=200,
        callbacks=[
            lgb.early_stopping(stopping_rounds=20),
            lgb.log_evaluation(period=50)
        ]
    )

    print("✅ 模型训练完成!")

    return model, X_test, y_test, feature_columns


def evaluate_model(model, X_test, y_test, feature_columns):
    """评估模型性能"""
    print("\n📈 模型性能评估...")

    # 预测
    y_pred_proba = model.predict(X_test, num_iteration=model.best_iteration)
    y_pred = (y_pred_proba > 0.5).astype(int)

    # 基础指标
    accuracy = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_pred_proba)

    print(f"🎯 准确率 (Accuracy): {accuracy:.4f}")
    print(f"🎯 AUC: {auc:.4f}")

    # 分类报告
    print(f"\n📊 详细分类报告:")
    print(classification_report(y_test, y_pred, target_names=['不涨', '上涨']))

    # 特征重要性
    importance = model.feature_importance(importance_type='gain')
    feature_importance = list(zip(feature_columns, importance))
    feature_importance.sort(key=lambda x: x[1], reverse=True)

    print(f"\n📊 特征重要性 (Top 10):")
    for i, (feature, imp) in enumerate(feature_importance[:10]):
        print(f"   {i+1}. {feature}: {imp:.0f}")

    # 新增特征的重要性
    new_features = ['macd_normalized', 'cci_20', 'ichimoku_bullish', 'cloud_bullish', 'breakout_signal', 'trend_consistency']
    print(f"\n📊 新增特征重要性:")
    for feature, imp in feature_importance:
        if feature in new_features:
            print(f"   {feature}: {imp:.0f}")

    # 不同置信度下的表现
    thresholds = [0.6, 0.7, 0.8]
    print(f"\n📊 不同置信度下的交易信号分析:")
    for threshold in thresholds:
        high_conf = y_pred_proba > threshold
        if high_conf.sum() > 0:
            precision = y_test[high_conf].mean()
            signal_count = high_conf.sum()
            print(f"   置信度>{threshold}: {signal_count}个信号, 准确率{precision:.3f}")

    return {
        'accuracy': accuracy,
        'auc': auc,
        'feature_importance': feature_importance,
        'predictions': y_pred_proba
    }


def save_model_and_results(model, results, feature_columns):
    """保存模型和结果"""
    print("\n💾 保存增强版模型和结果...")

    # 保存模型
    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model_enhanced.txt'
    model.save_model(model_path)
    print(f"✅ 增强版LightGBM模型已保存: {model_path}")

    # 保存特征重要性
    importance_df = pd.DataFrame(results['feature_importance'], columns=['feature', 'importance'])
    importance_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/feature_importance_enhanced.csv'
    importance_df.to_csv(importance_path, index=False)
    print(f"✅ 特征重要性已保存: {importance_path}")

    # 保存模型信息
    model_info = {
        'model_type': 'LightGBM Enhanced',
        'task': 'BTC价格方向预测',
        'features': feature_columns,
        'feature_count': len(feature_columns),
        'new_features': ['macd_normalized', 'cci_20', 'ichimoku_bullish', 'cloud_bullish', 'breakout_signal', 'trend_consistency'],
        'performance': {
            'accuracy': results['accuracy'],
            'auc': results['auc']
        },
        'timestamp': datetime.now().isoformat()
    }

    import json
    info_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/model_info_enhanced.json'
    with open(info_path, 'w', encoding='utf-8') as f:
        json.dump(model_info, f, indent=2, ensure_ascii=False)
    print(f"✅ 模型信息已保存: {info_path}")


def main():
    """主训练流程"""
    try:
        print("\n" + "=" * 80)
        print("🚀 增强版LightGBM模型训练流程")
        print("=" * 80)

        # 1. 获取数据
        df = get_real_trading_data()
        if df is None:
            print("❌ 数据获取失败")
            return

        # 2. 计算技术指标（增强版）
        df = calculate_technical_indicators_enhanced(df)

        # 3. 创建标签
        df = create_trading_labels(df)

        # 4. 训练模型
        result = train_lightgbm_model_enhanced(df)
        if result is None:
            print("❌ 模型训练失败")
            return

        model, X_test, y_test, feature_columns = result

        # 5. 评估模型
        evaluation_results = evaluate_model(model, X_test, y_test, feature_columns)

        # 6. 保存结果
        save_model_and_results(model, evaluation_results, feature_columns)

        print(f"\n" + "=" * 80)
        print("🎉 增强版模型训练完成!")
        print("=" * 80)
        print(f"📊 模型性能: 准确率 {evaluation_results['accuracy']:.3f}, AUC {evaluation_results['auc']:.3f}")
        print(f"✨ 新增因子: MACD, CCI, Ichimoku, Cloud, Breakout, Trend")
        print(f"📁 模型文件: btc_price_prediction_model_enhanced.txt")
        print(f"🚀 可以使用增强版模型进行参数优化了!")
        print("=" * 80)

    except Exception as e:
        print(f"❌ 训练过程出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

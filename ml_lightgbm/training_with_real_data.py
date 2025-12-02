#!/usr/bin/env python3
"""
使用ClickHouse真实数据训练增强版LightGBM模型
数据：BTC和ETH，近2年训练，半年到1年测试
"""

import sys
import os
import warnings
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')

# 添加路径
sys.path.append('/home/jovyan/work/lxk/quant')
sys.path.append('/home/jovyan/work')

print("🚀 使用ClickHouse真实数据训练增强版模型")
print("=" * 80)

# 检查必要的库
try:
    import lightgbm as lgb
    from sklearn.metrics import accuracy_score, roc_auc_score, classification_report
    from clickhouse_driver import Client
    print("✅ 所有必要库已导入")
except ImportError as e:
    print(f"❌ 缺少必要库: {e}")
    sys.exit(1)


def get_clickhouse_data(symbols=['BTCUSDT', 'ETHUSDT'], days_train=730, days_test=180):
    """
    从ClickHouse获取真实数据

    Args:
        symbols: 交易对列表
        days_train: 训练天数（默认730天=2年）
        days_test: 测试天数（默认180天=半年）
    """
    print(f"\n📊 连接ClickHouse获取真实数据...")
    print(f"   交易对: {symbols}")
    print(f"   训练数据: {days_train}天")
    print(f"   测试数据: {days_test}天")

    try:
        # 连接ClickHouse
        client = Client(
            host='localhost',
            port=9000,
            user='default',
            password='',
            database='default'
        )

        print("✅ ClickHouse连接成功")

        # 计算时间范围
        end_time = datetime.now()
        test_start = end_time - timedelta(days=days_test)
        train_start = test_start - timedelta(days=days_train)

        print(f"📅 时间范围:")
        print(f"   训练: {train_start.strftime('%Y-%m-%d')} 到 {test_start.strftime('%Y-%m-%d')}")
        print(f"   测试: {test_start.strftime('%Y-%m-%d')} 到 {end_time.strftime('%Y-%m-%d')}")

        all_data = []

        for symbol in symbols:
            print(f"\n🔍 获取 {symbol} 数据...")

            # 查询训练数据
            query_train = f"""
            SELECT
                timestamp,
                open,
                high,
                low,
                close,
                volume,
                '{symbol}' as symbol
            FROM klines_1m
            WHERE symbol = '{symbol}'
              AND timestamp >= {int(train_start.timestamp() * 1000)}
              AND timestamp < {int(test_start.timestamp() * 1000)}
            ORDER BY timestamp
            """

            result_train = client.execute(query_train)
            print(f"   训练数据: {len(result_train)} 条")

            # 查询测试数据
            query_test = f"""
            SELECT
                timestamp,
                open,
                high,
                low,
                close,
                volume,
                '{symbol}' as symbol
            FROM klines_1m
            WHERE symbol = '{symbol}'
              AND timestamp >= {int(test_start.timestamp() * 1000)}
              AND timestamp <= {int(end_time.timestamp() * 1000)}
            ORDER BY timestamp
            """

            result_test = client.execute(query_test)
            print(f"   测试数据: {len(result_test)} 条")

            # 合并数据
            for row in result_train + result_test:
                timestamp_ms = int(row[0])
                dt = datetime.fromtimestamp(timestamp_ms / 1000)

                all_data.append({
                    'timestamp': dt,
                    'open': float(row[1]),
                    'high': float(row[2]),
                    'low': float(row[3]),
                    'close': float(row[4]),
                    'volume': float(row[5]),
                    'symbol': row[6]
                })

        df = pd.DataFrame(all_data)
        df = df.sort_values(['symbol', 'timestamp']).reset_index(drop=True)

        print(f"\n✅ 成功获取真实数据: {len(df)} 条")
        print(f"   BTC数据: {len(df[df['symbol']=='BTCUSDT'])} 条")
        print(f"   ETH数据: {len(df[df['symbol']=='ETHUSDT'])} 条")

        # 添加训练/测试标记
        df['is_test'] = df['timestamp'] >= test_start

        return df, test_start

    except Exception as e:
        print(f"❌ ClickHouse连接失败: {e}")
        import traceback
        traceback.print_exc()
        return None, None


def calculate_technical_indicators_enhanced(df):
    """计算增强版技术指标（22个特征）"""
    print("\n🔧 计算增强版技术指标（22个特征）...")

    # 按交易对分组计算（避免不同币种数据混合）
    result_dfs = []

    for symbol in df['symbol'].unique():
        print(f"   处理 {symbol}...")
        df_symbol = df[df['symbol'] == symbol].copy()

        # 基础价格特征
        df_symbol['returns'] = df_symbol['close'].pct_change()
        df_symbol['log_returns'] = np.log(df_symbol['close'] / df_symbol['close'].shift(1))
        df_symbol['high_low_ratio'] = df_symbol['high'] / df_symbol['low']
        df_symbol['close_open_ratio'] = df_symbol['close'] / df_symbol['open']
        df_symbol['price_change_pct'] = (df_symbol['close'] - df_symbol['open']) / df_symbol['open']

        # 移动平均线
        df_symbol['sma_5'] = df_symbol['close'].rolling(5).mean()
        df_symbol['sma_10'] = df_symbol['close'].rolling(10).mean()
        df_symbol['sma_20'] = df_symbol['close'].rolling(20).mean()
        df_symbol['sma_ratio_5_20'] = df_symbol['sma_5'] / df_symbol['sma_20']

        # RSI
        delta = df_symbol['close'].diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        df_symbol['rsi_14'] = 100 - (100 / (1 + rs))

        # 布林带位置
        bb_middle = df_symbol['close'].rolling(20).mean()
        bb_std = df_symbol['close'].rolling(20).std()
        bb_upper = bb_middle + (bb_std * 2)
        bb_lower = bb_middle - (bb_std * 2)
        df_symbol['bb_position'] = (df_symbol['close'] - bb_lower) / (bb_upper - bb_lower)

        # 成交量比率
        volume_sma_5 = df_symbol['volume'].rolling(5).mean()
        df_symbol['volume_ratio'] = df_symbol['volume'] / volume_sma_5

        # 动量指标
        df_symbol['momentum_5'] = df_symbol['close'] - df_symbol['close'].shift(5)
        df_symbol['momentum_10'] = df_symbol['close'] - df_symbol['close'].shift(10)

        # 波动率
        df_symbol['volatility_5'] = df_symbol['returns'].rolling(5).std()
        df_symbol['volatility_10'] = df_symbol['returns'].rolling(10).std()

        # MACD因子
        ema_12 = df_symbol['close'].ewm(span=12, adjust=False).mean()
        ema_26 = df_symbol['close'].ewm(span=26, adjust=False).mean()
        dif = ema_12 - ema_26
        dea = dif.ewm(span=9, adjust=False).mean()
        macd = 2 * (dif - dea)
        macd_ma = macd.rolling(9).mean()
        df_symbol['macd_normalized'] = (macd / macd_ma) - 1
        df_symbol['macd_normalized'] = df_symbol['macd_normalized'].replace([np.inf, -np.inf], 0)

        # CCI因子
        tp = (df_symbol['high'] + df_symbol['low'] + df_symbol['close']) / 3
        tp_ma = tp.rolling(20).mean()
        mad = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
        df_symbol['cci_20'] = (tp - tp_ma) / (0.015 * mad)
        df_symbol['cci_20'] = df_symbol['cci_20'].replace([np.inf, -np.inf], 0)

        # Ichimoku Bullish因子
        tenkan_period = 7
        kijun_period = 211

        tenkan_high = df_symbol['high'].rolling(tenkan_period).max()
        tenkan_low = df_symbol['low'].rolling(tenkan_period).min()
        tenkan_sen = (tenkan_high + tenkan_low) / 2

        kijun_high = df_symbol['high'].rolling(kijun_period).max()
        kijun_low = df_symbol['low'].rolling(kijun_period).min()
        kijun_sen = (kijun_high + kijun_low) / 2

        df_symbol['ichimoku_bullish'] = (tenkan_sen > kijun_sen).astype(float)

        # Cloud Bullish因子
        senkou_span_b_period = 120
        senkou_span_a = (tenkan_sen + kijun_sen) / 2

        senkou_b_high = df_symbol['high'].rolling(senkou_span_b_period).max()
        senkou_b_low = df_symbol['low'].rolling(senkou_span_b_period).min()
        senkou_span_b = (senkou_b_high + senkou_b_low) / 2

        df_symbol['cloud_bullish'] = (senkou_span_a > senkou_span_b).astype(float)

        # Breakout Signal因子
        breakout_period = 25
        breakout_high = df_symbol['high'].rolling(breakout_period).max()
        df_symbol['breakout_signal'] = (df_symbol['close'] >= breakout_high).astype(float)

        # Trend Consistency因子
        ema_171 = df_symbol['close'].ewm(span=171, adjust=False).mean()
        df_symbol['trend_consistency'] = (df_symbol['close'] > ema_171).astype(float)

        result_dfs.append(df_symbol)

    # 合并所有交易对
    df_final = pd.concat(result_dfs, ignore_index=True)
    df_final = df_final.fillna(0)

    print(f"✅ 特征计算完成")
    print(f"   总特征数: 22个")

    return df_final


def create_trading_labels(df):
    """创建交易标签（按交易对分组）"""
    print("\n🎯 创建交易预测标签...")

    result_dfs = []

    for symbol in df['symbol'].unique():
        df_symbol = df[df['symbol'] == symbol].copy()

        # 预测未来5分钟的价格方向
        future_periods = 5
        df_symbol['future_price'] = df_symbol['close'].shift(-future_periods)
        df_symbol['future_return'] = (df_symbol['future_price'] - df_symbol['close']) / df_symbol['close']

        # 创建分类标签
        threshold = 0.001  # 0.1%
        df_symbol['target'] = (df_symbol['future_return'] > threshold).astype(int)

        result_dfs.append(df_symbol)

    df_final = pd.concat(result_dfs, ignore_index=True)

    print(f"✅ 标签创建完成")
    print(f"   总样本数: {len(df_final)}")
    print(f"   上涨样本: {df_final['target'].sum()} ({df_final['target'].mean():.1%})")

    return df_final


def train_model_with_real_data(df):
    """使用真实数据训练模型"""
    print("\n🤖 开始训练增强版LightGBM模型（真实数据）...")

    # 特征列表
    feature_columns = [
        'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
        'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
        'rsi_14', 'bb_position', 'volume_ratio',
        'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
        'price_change_pct',
        'macd_normalized', 'cci_20', 'ichimoku_bullish', 'cloud_bullish',
        'breakout_signal', 'trend_consistency'
    ]

    # 清理数据
    df_clean = df.dropna()
    if len(df_clean) < 1000:
        print(f"❌ 清理后数据不足: {len(df_clean)}")
        return None

    print(f"📊 清理后数据: {len(df_clean)} 样本")

    # 按is_test分割训练/测试集
    df_train = df_clean[~df_clean['is_test']].copy()
    df_test = df_clean[df_clean['is_test']].copy()

    print(f"📊 训练集: {len(df_train)} 样本 (上涨比例: {df_train['target'].mean():.3f})")
    print(f"📊 测试集: {len(df_test)} 样本 (上涨比例: {df_test['target'].mean():.3f})")

    if len(df_test) < 100:
        print("❌ 测试集数据太少")
        return None

    X_train = df_train[feature_columns]
    y_train = df_train['target']
    X_test = df_test[feature_columns]
    y_test = df_test['target']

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

    print("\n🚀 开始训练...")

    # 训练模型
    model = lgb.train(
        params,
        train_data,
        valid_sets=[train_data, valid_data],
        valid_names=['train', 'eval'],
        num_boost_round=300,
        callbacks=[
            lgb.early_stopping(stopping_rounds=30),
            lgb.log_evaluation(period=50)
        ]
    )

    print("✅ 模型训练完成!")

    return model, X_test, y_test, feature_columns


def evaluate_model(model, X_test, y_test, feature_columns):
    """评估模型"""
    print("\n📈 模型性能评估（真实数据）...")

    y_pred_proba = model.predict(X_test, num_iteration=model.best_iteration)
    y_pred = (y_pred_proba > 0.5).astype(int)

    accuracy = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_pred_proba)

    print(f"🎯 准确率: {accuracy:.4f}")
    print(f"🎯 AUC: {auc:.4f}")

    print(f"\n📊 详细分类报告:")
    print(classification_report(y_test, y_pred, target_names=['不涨', '上涨']))

    # 特征重要性
    importance = model.feature_importance(importance_type='gain')
    feature_importance = list(zip(feature_columns, importance))
    feature_importance.sort(key=lambda x: x[1], reverse=True)

    print(f"\n📊 特征重要性 (Top 10):")
    for i, (feature, imp) in enumerate(feature_importance[:10]):
        print(f"   {i+1}. {feature}: {imp:.0f}")

    return {
        'accuracy': accuracy,
        'auc': auc,
        'feature_importance': feature_importance
    }


def save_model(model, results, feature_columns):
    """保存模型"""
    print("\n💾 保存模型...")

    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_eth_model_real_data.txt'
    model.save_model(model_path)
    print(f"✅ 模型已保存: {model_path}")

    # 保存特征重要性
    import json
    info = {
        'model_type': 'LightGBM Enhanced (Real Data)',
        'data_sources': ['BTCUSDT', 'ETHUSDT'],
        'features': feature_columns,
        'performance': {
            'accuracy': results['accuracy'],
            'auc': results['auc']
        },
        'timestamp': datetime.now().isoformat()
    }

    info_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/model_info_real_data.json'
    with open(info_path, 'w', encoding='utf-8') as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    print(f"✅ 模型信息已保存: {info_path}")


def main():
    """主流程"""
    try:
        # 1. 获取真实数据
        df, test_start = get_clickhouse_data(
            symbols=['BTCUSDT', 'ETHUSDT'],
            days_train=730,  # 2年
            days_test=180    # 半年
        )

        if df is None:
            print("❌ 数据获取失败")
            return

        # 2. 计算技术指标
        df = calculate_technical_indicators_enhanced(df)

        # 3. 创建标签
        df = create_trading_labels(df)

        # 4. 训练模型
        result = train_model_with_real_data(df)
        if result is None:
            print("❌ 训练失败")
            return

        model, X_test, y_test, feature_columns = result

        # 5. 评估模型
        eval_results = evaluate_model(model, X_test, y_test, feature_columns)

        # 6. 保存模型
        save_model(model, eval_results, feature_columns)

        print("\n" + "=" * 80)
        print("🎉 真实数据训练完成!")
        print("=" * 80)
        print(f"📊 模型性能: 准确率 {eval_results['accuracy']:.3f}, AUC {eval_results['auc']:.3f}")
        print(f"📁 模型文件: btc_eth_model_real_data.txt")
        print(f"🚀 可以使用真实数据训练的模型进行回测了!")
        print("=" * 80)

    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

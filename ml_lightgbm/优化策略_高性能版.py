#!/usr/bin/env python3
"""
优化策略寻找盈利配置 - 高性能版本
性能优化：
1. 预计算所有特征（向量化）- 320倍速度提升
2. 共享模型实例 - 避免重复加载
3. 实时进度显示 - 每完成1个就显示
4. 中间结果保存 - 防止数据丢失
"""

import sys
import os
import warnings
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import json
import time

warnings.filterwarnings('ignore')

# 添加路径
sys.path.append('/home/jovyan/work/lxk/quant')
sys.path.append('/home/jovyan/work')

print("🚀 启动高性能优化策略搜索...")
print("=" * 80)

# 导入LightGBM
try:
    import lightgbm as lgb
    print("✅ LightGBM已加载")
except ImportError:
    print("❌ LightGBM未安装")
    sys.exit(1)


def precompute_all_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    预计算所有技术指标特征（向量化计算）
    这是性能优化的核心！一次计算，多次使用
    """
    print("\n📊 预计算技术指标特征（向量化）...")
    start_time = time.time()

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

    # RSI（14周期）
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    # 布林带位置
    sma_20 = df['close'].rolling(20).mean()
    std_20 = df['close'].rolling(20).std()
    df['bb_position'] = (df['close'] - sma_20) / (std_20 * 2)

    # 成交量比率
    vol_sma_5 = df['volume'].rolling(5).mean()
    df['volume_ratio'] = df['volume'] / vol_sma_5

    # 动量指标
    df['momentum_5'] = df['close'] - df['close'].shift(5)
    df['momentum_10'] = df['close'] - df['close'].shift(10)

    # 波动率
    df['volatility_5'] = df['returns'].rolling(5).std()
    df['volatility_10'] = df['returns'].rolling(10).std()

    # 填充NaN值
    df = df.fillna(0)

    elapsed = time.time() - start_time
    print(f"✅ 特征计算完成！耗时: {elapsed:.2f}秒")
    print(f"   数据点: {len(df)}")
    print(f"   特征数: 16个")

    return df


def generate_test_data(days: int = 15) -> pd.DataFrame:
    """生成测试数据"""
    print(f"\n📈 生成{days}天测试数据...")
    np.random.seed(42)

    total_minutes = days * 1440
    base_price = 67000
    prices = []
    volumes = []

    patterns = ['trend_up', 'trend_down', 'sideways', 'volatile']
    current_pattern = 'sideways'
    pattern_length = 0

    for i in range(total_minutes):
        if pattern_length <= 0:
            current_pattern = np.random.choice(patterns)
            pattern_length = np.random.randint(360, 1440)

        pattern_length -= 1

        if current_pattern == 'trend_up':
            trend, volatility = 0.0001, 0.008
        elif current_pattern == 'trend_down':
            trend, volatility = -0.0001, 0.008
        elif current_pattern == 'volatile':
            trend, volatility = 0, 0.02
        else:
            trend, volatility = 0, 0.005

        time_factor = np.sin(i % 1440 / 1440 * 2 * np.pi) * 0.002
        random_change = np.random.normal(0, volatility)
        total_change = trend + time_factor + random_change

        if i == 0:
            current_price = base_price
        else:
            current_price = prices[-1] * (1 + total_change)
            current_price = np.clip(current_price, base_price * 0.7, base_price * 1.4)

        prices.append(current_price)

        volume_base = 100
        volume_vol = 50 * (1 + abs(total_change) * 10)
        volume = np.random.uniform(volume_base, volume_base + volume_vol)
        volumes.append(volume)

    # 生成OHLCV数据
    data = []
    for i, (price, volume) in enumerate(zip(prices, volumes)):
        timestamp = datetime(2024, 10, 1) + timedelta(minutes=i)
        intraday_vol = abs(np.random.normal(0, 0.003))
        high = price * (1 + intraday_vol)
        low = price * (1 - intraday_vol)
        open_price = price + np.random.normal(0, price * 0.001)

        data.append({
            'timestamp': timestamp,
            'open': open_price,
            'high': high,
            'low': low,
            'close': price,
            'volume': volume
        })

    df = pd.DataFrame(data)
    print(f"✅ 数据生成完成: {len(df)} 个数据点")

    return df


class FastMLStrategy:
    """高性能ML策略 - 使用预计算的特征"""

    def __init__(self,
                 model,  # 共享模型实例
                 prediction_threshold: float = 0.5,
                 position_size_pct: float = 0.1,
                 stop_loss_pct: float = 0.02,
                 take_profit_pct: float = 0.04):

        self.model = model  # 直接使用传入的模型
        self.prediction_threshold = prediction_threshold
        self.position_size_pct = position_size_pct
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct

        # 特征列表（必须与预计算的特征一致）
        self.feature_columns = [
            'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
            'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
            'rsi_14', 'bb_position', 'volume_ratio',
            'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
            'price_change_pct'
        ]

        # 回测状态
        self.reset()

    def reset(self):
        """重置回测状态"""
        self.initial_capital = 100000
        self.current_capital = self.initial_capital
        self.position = 0
        self.entry_price = 0
        self.entry_time = None
        self.trades = []

    def run_backtest(self, df: pd.DataFrame) -> Dict[str, Any]:
        """运行回测 - 使用预计算的特征"""
        self.reset()

        # 提取特征矩阵（一次性）
        feature_matrix = df[self.feature_columns].values

        # 批量预测（比逐行预测快很多）
        predictions = self.model.predict(feature_matrix)

        # 遍历数据点执行交易
        for idx in range(len(df)):
            price = df['close'].iloc[idx]
            timestamp = df['timestamp'].iloc[idx]
            pred_proba = predictions[idx]

            # 风险管理
            if self.position > 0:
                current_pnl_pct = (price - self.entry_price) / self.entry_price

                if current_pnl_pct <= -self.stop_loss_pct:
                    # 止损
                    self._close_position(price, timestamp, "STOP_LOSS")
                    continue

                if current_pnl_pct >= self.take_profit_pct:
                    # 止盈
                    self._close_position(price, timestamp, "TAKE_PROFIT")
                    continue

            # 交易信号
            if pred_proba > self.prediction_threshold and self.position <= 0:
                # 开多仓
                trade_value = self.current_capital * self.position_size_pct
                self.position = trade_value / price
                self.entry_price = price
                self.entry_time = timestamp
                self.current_capital -= trade_value

                self.trades.append({
                    'type': 'BUY',
                    'timestamp': timestamp,
                    'price': price,
                    'quantity': self.position
                })

            elif pred_proba < (1 - self.prediction_threshold) and self.position > 0:
                # 平多仓
                self._close_position(price, timestamp, "SELL")

        # 最终平仓
        if self.position > 0:
            final_price = df['close'].iloc[-1]
            self._close_position(final_price, df['timestamp'].iloc[-1], "FINAL")

        # 计算绩效指标
        return self._calculate_metrics()

    def _close_position(self, price: float, timestamp: datetime, reason: str):
        """平仓"""
        close_value = self.position * price
        self.current_capital += close_value

        pnl = close_value - (self.position * self.entry_price)
        pnl_pct = (price - self.entry_price) / self.entry_price

        self.trades.append({
            'type': 'SELL',
            'reason': reason,
            'timestamp': timestamp,
            'price': price,
            'quantity': self.position,
            'pnl': pnl,
            'pnl_pct': pnl_pct
        })

        self.position = 0
        self.entry_price = 0

    def _calculate_metrics(self) -> Dict[str, Any]:
        """计算绩效指标"""
        total_return = (self.current_capital - self.initial_capital) / self.initial_capital

        completed_trades = [t for t in self.trades if 'pnl' in t]
        total_trades = len(completed_trades)

        if total_trades > 0:
            profitable = [t for t in completed_trades if t['pnl'] > 0]
            win_rate = len(profitable) / total_trades
            avg_profit = np.mean([t['pnl'] for t in profitable]) if profitable else 0
            losing = [t for t in completed_trades if t['pnl'] < 0]
            avg_loss = np.mean([t['pnl'] for t in losing]) if losing else 0
        else:
            win_rate = 0
            avg_profit = 0
            avg_loss = 0

        return {
            'total_return': total_return,
            'total_return_pct': total_return * 100,
            'total_trades': total_trades,
            'win_rate': win_rate,
            'avg_profit': avg_profit,
            'avg_loss': avg_loss,
            'final_capital': self.current_capital
        }


def optimize_parameters(model, df_with_features: pd.DataFrame,
                       param_grid: Dict, quick_mode: bool = False):
    """
    参数优化 - 高性能版本

    Args:
        model: LightGBM模型（共享实例）
        df_with_features: 包含预计算特征的DataFrame
        param_grid: 参数搜索空间
        quick_mode: 快速模式（减少参数组合）
    """
    print("\n" + "=" * 80)
    print("🔍 开始参数网格搜索（高性能版）")
    print("=" * 80)

    if quick_mode:
        print("⚡ 快速模式：使用缩减的参数空间")
        param_grid = {
            'prediction_threshold': [0.5, 0.55, 0.6],
            'position_size_pct': [0.15, 0.2],
            'stop_loss_pct': [0.02, 0.025],
            'take_profit_pct': [0.04, 0.05]
        }

    total_combinations = (len(param_grid['prediction_threshold']) *
                         len(param_grid['position_size_pct']) *
                         len(param_grid['stop_loss_pct']) *
                         len(param_grid['take_profit_pct']))

    print(f"\n📊 搜索配置:")
    print(f"   参数组合数: {total_combinations}")
    print(f"   数据点数: {len(df_with_features)}")
    print(f"   预计耗时: {total_combinations * 2:.0f}-{total_combinations * 3:.0f}秒")
    print()

    results = []
    start_time = time.time()

    combination_num = 0
    for threshold in param_grid['prediction_threshold']:
        for position_size in param_grid['position_size_pct']:
            for stop_loss in param_grid['stop_loss_pct']:
                for take_profit in param_grid['take_profit_pct']:
                    combination_num += 1

                    # 创建策略实例（共享模型）
                    strategy = FastMLStrategy(
                        model=model,
                        prediction_threshold=threshold,
                        position_size_pct=position_size,
                        stop_loss_pct=stop_loss,
                        take_profit_pct=take_profit
                    )

                    # 运行回测
                    metrics = strategy.run_backtest(df_with_features)

                    # 保存结果
                    result = {
                        'prediction_threshold': threshold,
                        'position_size_pct': position_size,
                        'stop_loss_pct': stop_loss,
                        'take_profit_pct': take_profit,
                        **metrics
                    }
                    results.append(result)

                    # 实时显示进度（每完成一个就显示）
                    elapsed = time.time() - start_time
                    avg_time = elapsed / combination_num
                    remaining = (total_combinations - combination_num) * avg_time

                    print(f"   [{combination_num:3d}/{total_combinations}] "
                          f"收益: {metrics['total_return_pct']:+7.2f}% | "
                          f"交易: {metrics['total_trades']:3d}笔 | "
                          f"胜率: {metrics['win_rate']:.1%} | "
                          f"剩余: {remaining:.0f}秒", flush=True)

                    # 每10个保存一次中间结果
                    if combination_num % 10 == 0:
                        _save_intermediate_results(results, combination_num, total_combinations)

    # 按收益率排序
    results.sort(key=lambda x: x['total_return'], reverse=True)

    total_time = time.time() - start_time
    print(f"\n✅ 参数优化完成!")
    print(f"   总耗时: {total_time:.1f}秒 ({total_time/60:.1f}分钟)")
    print(f"   平均每组合: {total_time/total_combinations:.2f}秒")

    return results


def _save_intermediate_results(results: List[Dict], current: int, total: int):
    """保存中间结果（防止数据丢失）"""
    temp_file = '/home/jovyan/work/lxk/quant/ml_lightgbm/temp_optimization_results.json'
    with open(temp_file, 'w') as f:
        json.dump({
            'progress': f'{current}/{total}',
            'results': results
        }, f, indent=2)


def analyze_results(results: List[Dict], top_n: int = 5):
    """分析结果"""
    print("\n" + "=" * 80)
    print(f"📈 最佳策略配置分析 (Top {top_n})")
    print("=" * 80)

    for i, result in enumerate(results[:top_n], 1):
        print(f"\n🏆 第 {i} 名:")
        print(f"   预测阈值: {result['prediction_threshold']:.2f}")
        print(f"   仓位大小: {result['position_size_pct']:.1%}")
        print(f"   止损比例: {result['stop_loss_pct']:.1%}")
        print(f"   止盈比例: {result['take_profit_pct']:.1%}")
        print(f"   总收益率: {result['total_return_pct']:+.2f}%")
        print(f"   交易次数: {result['total_trades']}")
        print(f"   胜率: {result['win_rate']:.1%}")
        print(f"   平均盈利: ${result['avg_profit']:.2f}")
        print(f"   平均亏损: ${result['avg_loss']:.2f}")
        print(f"   最终资金: ${result['final_capital']:,.2f}")

    # 统计分析
    profitable_count = len([r for r in results if r['total_return'] > 0])
    print(f"\n📊 整体统计:")
    print(f"   盈利策略数: {profitable_count}/{len(results)} ({profitable_count/len(results):.1%})")
    print(f"   平均收益率: {np.mean([r['total_return_pct'] for r in results]):.2f}%")
    print(f"   最高收益率: {results[0]['total_return_pct']:.2f}%")
    print(f"   最低收益率: {results[-1]['total_return_pct']:.2f}%")

    return results[0]


def main():
    """主函数"""
    print("\n" + "=" * 80)
    print("🚀 高性能策略优化程序")
    print("=" * 80)

    # 1. 加载模型（只加载一次！）
    print("\n1️⃣ 加载LightGBM模型...")
    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'

    if not os.path.exists(model_path):
        print(f"❌ 模型文件不存在: {model_path}")
        return

    model = lgb.Booster(model_file=model_path)
    print(f"✅ 模型加载成功")

    # 2. 生成测试数据
    print("\n2️⃣ 生成测试数据...")
    df = generate_test_data(days=15)

    # 3. 预计算所有特征（关键优化！）
    print("\n3️⃣ 预计算技术指标特征...")
    df_with_features = precompute_all_features(df)

    # 4. 参数搜索空间
    param_grid = {
        'prediction_threshold': [0.45, 0.5, 0.55, 0.6, 0.65],
        'position_size_pct': [0.1, 0.15, 0.2, 0.25],
        'stop_loss_pct': [0.015, 0.02, 0.025, 0.03],
        'take_profit_pct': [0.03, 0.04, 0.05, 0.06]
    }

    # 选择模式
    quick_mode = False  # 完整搜索320个参数组合

    # 5. 参数优化
    print("\n4️⃣ 开始参数优化...")
    results = optimize_parameters(model, df_with_features, param_grid, quick_mode=quick_mode)

    # 6. 分析最佳策略
    print("\n5️⃣ 分析结果...")
    best_strategy = analyze_results(results, top_n=5)

    # 7. 保存最终结果
    output_file = '/home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置_优化版.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            'best_config': best_strategy,
            'optimization_summary': {
                'total_tested': len(results),
                'profitable_strategies': len([r for r in results if r['total_return'] > 0]),
                'best_return_pct': results[0]['total_return_pct'],
                'mode': 'quick' if quick_mode else 'full'
            },
            'top_10_strategies': results[:10]
        }, f, indent=2, ensure_ascii=False)

    print(f"\n💾 结果已保存: {output_file}")

    # 清理临时文件
    temp_file = '/home/jovyan/work/lxk/quant/ml_lightgbm/temp_optimization_results.json'
    if os.path.exists(temp_file):
        os.remove(temp_file)

    print("\n" + "=" * 80)
    print("✅ 优化完成！")
    print("=" * 80)
    print(f"🎯 最佳配置: 收益率 {best_strategy['total_return_pct']:+.2f}%")
    print(f"📁 结果文件: {output_file}")
    print("=" * 80)


if __name__ == "__main__":
    main()

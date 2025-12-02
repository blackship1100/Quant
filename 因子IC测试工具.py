#!/usr/bin/env python3
"""
因子IC值测试工具

功能：
1. 从ClickHouse数据库加载历史K线数据
2. 测试不同因子在不同标的上的IC表现
3. 生成详细的IC分析报告（均值、标准差、IR、胜率等）
4. 支持自由配置测试因子列表
5. 支持测试自定义因子（通过Python文件导入）
6. 生成HTML可视化报告

使用示例：
    # 测试内置因子
    python 因子IC测试工具.py --symbols BTC --factors tenkan kijun --days 365

    # 测试自定义因子
    python 因子IC测试工具.py --symbols BTC --custom-factor my_factor.py --days 365

    # 生成HTML报告
    python 因子IC测试工具.py --symbols BTC ETH --factors tenkan --report report.html
"""

import asyncio
import clickhouse_connect
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import argparse
import math
from collections import deque
import importlib.util
import sys
import os

# 导入事件系统
from events import KlineEvent

# 导入因子基础类
from market.factors.base import BaseFactor


class ClickHouseDataLoader:
    """ClickHouse数据加载器"""

    def __init__(self, host: str = '192.168.2.20', port: int = 8123,
                 username: str = 'default', password: str = 'qIU197346852',
                 database: str = 'test'):
        """
        初始化ClickHouse连接

        Args:
            host: ClickHouse服务器地址
            port: 端口号
            username: 用户名
            password: 密码
            database: 数据库名
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self.client = None

    def connect(self):
        """建立连接"""
        try:
            self.client = clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                database=self.database
            )
            print(f"✅ 已连接到ClickHouse: {self.host}:{self.port}/{self.database}")
            return True
        except Exception as e:
            print(f"❌ 连接ClickHouse失败: {e}")
            return False

    def load_kline_data(self, symbol: str, days: int = 365) -> pd.DataFrame:
        """
        加载K线数据

        Args:
            symbol: 交易对，如 'BTC' (会自动转换为 'BTCUSDT')
            days: 回溯天数

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        if not self.client:
            raise Exception("未连接到ClickHouse，请先调用connect()")

        # 转换symbol格式
        if not symbol.endswith('USDT'):
            symbol_query = f"{symbol}USDT"
        else:
            symbol_query = symbol

        # 首先获取该币种的最新时间戳
        max_ts_query = f"""
        SELECT MAX(timestamp) as max_ts
        FROM crypto_spot_history_data_1min
        WHERE symbol = '{symbol_query}'
        """
        max_ts_result = self.client.query(max_ts_query)
        if not max_ts_result.result_rows or max_ts_result.result_rows[0][0] is None:
            raise Exception(f"未找到 {symbol_query} 的数据")

        end_time_ms = max_ts_result.result_rows[0][0]
        start_time_ms = end_time_ms - (days * 24 * 60 * 60 * 1000)

        # 构建查询（使用crypto_spot_history_data_1min表）
        # 先查询数据，然后在Python中去重
        query = f"""
        SELECT
            timestamp,
            toFloat64(open) as open,
            toFloat64(high) as high,
            toFloat64(low) as low,
            toFloat64(close) as close,
            toFloat64(volume) as volume
        FROM crypto_spot_history_data_1min
        WHERE symbol = '{symbol_query}'
        AND timestamp >= {start_time_ms}
        AND timestamp <= {end_time_ms}
        ORDER BY timestamp ASC
        """

        try:
            print(f"📊 正在加载 {symbol_query} 的K线数据 (最近{days}天)...")
            result = self.client.query(query)

            print(f"   查询返回: {len(result.result_rows)} 行")

            # 转换为DataFrame
            df = pd.DataFrame(
                result.result_rows,
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )

            if len(df) == 0:
                raise Exception(f"未找到 {symbol_query} 的数据")

            # 转换时间戳为秒
            df['timestamp'] = df['timestamp'] / 1000

            # 去重（保留每个时间戳的第一条数据）
            df = df.drop_duplicates(subset=['timestamp'], keep='first')

            print(f"✅ 成功加载 {len(df)} 条K线数据（去重后）")
            print(f"   时间范围: {datetime.fromtimestamp(df['timestamp'].iloc[0])} ~ {datetime.fromtimestamp(df['timestamp'].iloc[-1])}")

            return df

        except Exception as e:
            print(f"❌ 加载数据失败: {e}")
            print(f"   查询: {query}")
            raise

    def close(self):
        """关闭连接"""
        if self.client:
            self.client.close()
            print("🔌 已断开ClickHouse连接")


class ICCalculator:
    """IC值计算器"""

    def __init__(self, forward_periods: int = 1, min_samples: int = 3):
        """
        Args:
            forward_periods: 前瞻期数（计算未来多少期的收益）
            min_samples: 最小样本数（横截面至少需要的数据点数）
        """
        self.forward_periods = forward_periods
        self.min_samples = min_samples

        # IC时间序列（带时间戳）
        self.ic_series = []  # [(timestamp, ic_value), ...]
        self.rank_ic_series = []  # [(timestamp, rank_ic_value), ...]

    def calculate_correlation(self, x: List[float], y: List[float]) -> Optional[float]:
        """计算皮尔逊相关系数"""
        if len(x) != len(y) or len(x) < 2:
            return None

        n = len(x)
        mean_x = sum(x) / n
        mean_y = sum(y) / n

        cov_xy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
        var_x = sum((xi - mean_x) ** 2 for xi in x)
        var_y = sum((yi - mean_y) ** 2 for yi in y)

        if var_x <= 1e-15 or var_y <= 1e-15:
            return 0.0

        correlation = cov_xy / math.sqrt(var_x * var_y)
        return max(-1.0, min(1.0, correlation))

    def calculate_rank_correlation(self, x: List[float], y: List[float]) -> Optional[float]:
        """计算斯皮尔曼等级相关系数"""
        if len(x) != len(y) or len(x) < 2:
            return None

        rank_x = self._rank(x)
        rank_y = self._rank(y)

        return self.calculate_correlation(rank_x, rank_y)

    def _rank(self, values: List[float]) -> List[float]:
        """计算排名（平均排名法处理并列）"""
        n = len(values)
        indexed_values = [(v, i) for i, v in enumerate(values)]
        indexed_values.sort(key=lambda x: x[0])

        ranks = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j < n and indexed_values[j][0] == indexed_values[i][0]:
                j += 1
            avg_rank = (i + j + 1) / 2.0
            for k in range(i, j):
                ranks[indexed_values[k][1]] = avg_rank
            i = j

        return ranks

    def calculate_ic_timeseries(self, factor_values: List[float],
                                forward_returns: List[float],
                                timestamp: Optional[int] = None) -> Tuple[Optional[float], Optional[float]]:
        """
        计算单个时间点的IC值

        Args:
            factor_values: 因子值列表（横截面）
            forward_returns: 未来收益率列表（横截面）
            timestamp: 时间戳（可选，用于时间序列记录）

        Returns:
            (IC, RankIC)
        """
        if len(factor_values) < self.min_samples:
            return None, None

        ic = self.calculate_correlation(factor_values, forward_returns)
        rank_ic = self.calculate_rank_correlation(factor_values, forward_returns)

        if ic is not None:
            if timestamp is not None:
                self.ic_series.append((timestamp, ic))
            else:
                self.ic_series.append(ic)
        if rank_ic is not None:
            if timestamp is not None:
                self.rank_ic_series.append((timestamp, rank_ic))
            else:
                self.rank_ic_series.append(rank_ic)

        return ic, rank_ic

    def get_statistics(self) -> Dict:
        """获取IC统计指标"""
        if len(self.ic_series) == 0:
            return {
                'mean_ic': 0.0,
                'std_ic': 0.0,
                'mean_rank_ic': 0.0,
                'ir': 0.0,
                'positive_rate': 0.0,
                'sample_count': 0,
                'max_ic': 0.0,
                'min_ic': 0.0
            }

        # 提取IC值（处理可能的(timestamp, ic)元组格式）
        if isinstance(self.ic_series[0], tuple):
            ic_values = [ic for _, ic in self.ic_series]
            rank_ic_values = [ic for _, ic in self.rank_ic_series] if self.rank_ic_series else ic_values
        else:
            ic_values = self.ic_series
            rank_ic_values = self.rank_ic_series if self.rank_ic_series else ic_values

        ic_array = np.array(ic_values)
        rank_ic_array = np.array(rank_ic_values)

        mean_ic = np.mean(ic_array)
        std_ic = np.std(ic_array)
        ir = mean_ic / std_ic if std_ic > 0 else 0.0

        return {
            'mean_ic': mean_ic,
            'std_ic': std_ic,
            'mean_rank_ic': np.mean(rank_ic_array),
            'ir': ir,
            'positive_rate': np.sum(ic_array > 0) / len(ic_array),
            'sample_count': len(ic_array),
            'max_ic': np.max(ic_array),
            'min_ic': np.min(ic_array)
        }

    def reset(self):
        """重置计算器"""
        self.ic_series.clear()
        self.rank_ic_series.clear()


class FactorICTester:
    """因子IC测试器"""

    def __init__(self, db_loader: ClickHouseDataLoader):
        self.db_loader = db_loader

    def test_factor_ic(self, factor: BaseFactor, symbol: str,
                       df: pd.DataFrame, forward_periods: int = 1) -> Tuple[Dict, Dict]:
        """
        测试单个因子在单个标的上的IC表现

        Args:
            factor: 因子实例
            symbol: 标的代码
            df: K线数据DataFrame
            forward_periods: 前瞻期数

        Returns:
            (IC统计结果字典, IC时间序列详细数据)
        """
        print(f"\n🔬 测试因子: {factor.name} on {symbol}")

        # 重置因子状态
        factor.reset()

        # 计算因子值
        factor_values = []
        timestamps = []

        for idx, row in df.iterrows():
            # 构造KlineEvent
            kline = KlineEvent(
                symbol=symbol,
                exchange='binance',
                market='spot',
                open=row['open'],
                high=row['high'],
                low=row['low'],
                close=row['close'],
                volume=row['volume'],
                resolution='1m',
                timestamp=int(row['timestamp'])
            )

            # 计算因子值
            value = factor.calculate(symbol, kline)

            if value is not None:
                factor_values.append(value)
                timestamps.append(int(row['timestamp']))

        print(f"   因子计算完成: {len(factor_values)} 个有效值")

        if len(factor_values) < 100:
            print(f"   ⚠️ 警告: 有效因子值太少 ({len(factor_values)}), IC结果可能不可靠")

        # 计算收益率
        df['return'] = df['close'].pct_change(forward_periods).shift(-forward_periods)

        # 对齐因子值和收益率
        aligned_factor_values = []
        aligned_returns = []
        aligned_timestamps = []

        for i, ts in enumerate(timestamps):
            # 找到对应时间戳的收益率
            mask = df['timestamp'] == ts
            if mask.any():
                ret = df.loc[mask, 'return'].values[0]
                if not np.isnan(ret):
                    aligned_factor_values.append(factor_values[i])
                    aligned_returns.append(ret)
                    aligned_timestamps.append(ts)

        print(f"   对齐后的数据点: {len(aligned_factor_values)}")

        # 计算IC
        ic_calculator = ICCalculator(forward_periods=forward_periods)

        # 按时间滚动计算IC（每20个点计算一次）
        if len(aligned_factor_values) >= 20:
            window_size = 20
            for i in range(0, len(aligned_factor_values) - window_size + 1, window_size):
                window_factors = aligned_factor_values[i:i+window_size]
                window_returns = aligned_returns[i:i+window_size]
                window_timestamp = aligned_timestamps[i + window_size // 2]  # 使用窗口中点时间戳
                ic_calculator.calculate_ic_timeseries(window_factors, window_returns, window_timestamp)

        # 获取统计结果
        stats = ic_calculator.get_statistics()
        stats['factor_name'] = factor.name
        stats['symbol'] = symbol
        stats['data_points'] = len(aligned_factor_values)

        # 提取IC时间序列
        ic_details = {
            'timestamps': [],
            'ic_values': []
        }
        if ic_calculator.ic_series and isinstance(ic_calculator.ic_series[0], tuple):
            for ts, ic in ic_calculator.ic_series:
                ic_details['timestamps'].append(ts)
                ic_details['ic_values'].append(ic)

        return stats, ic_details

    def test_multiple_factors(self, factors: List[BaseFactor], symbols: List[str],
                             days: int = 365, forward_periods: int = 1) -> Tuple[pd.DataFrame, Dict]:
        """
        测试多个因子在多个标的上的IC表现

        Args:
            factors: 因子列表
            symbols: 标的列表
            days: 回溯天数
            forward_periods: 前瞻期数

        Returns:
            (IC测试结果DataFrame, IC时间序列详细数据字典)
        """
        results = []
        ic_details = {}  # {factor_name: {symbol: {'timestamps': [], 'ic_values': []}}}

        for symbol in symbols:
            # 加载数据
            try:
                df = self.db_loader.load_kline_data(symbol, days=days)
            except Exception as e:
                print(f"⚠️ 跳过 {symbol}: {e}")
                continue

            for factor in factors:
                try:
                    stats, details = self.test_factor_ic(factor, symbol, df, forward_periods)
                    results.append(stats)

                    # 保存IC时间序列详细数据
                    if factor.name not in ic_details:
                        ic_details[factor.name] = {}
                    ic_details[factor.name][symbol] = details

                except Exception as e:
                    print(f"❌ 测试失败 {factor.name} on {symbol}: {e}")
                    import traceback
                    traceback.print_exc()

        # 转换为DataFrame
        results_df = pd.DataFrame(results)
        return results_df, ic_details


def load_custom_factor_from_file(file_path: str, **params) -> Optional[BaseFactor]:
    """
    从Python文件加载自定义因子

    Args:
        file_path: 因子文件路径（.py文件）
        **params: 因子参数

    Returns:
        因子实例

    文件要求：
        - 必须继承自BaseFactor
        - 必须实现_calculate方法
        - 文件中应该有一个主要的因子类

    示例：
        # my_custom_factor.py
        from market.factors.base import BaseFactor
        from events import KlineEvent

        class MyCustomFactor(BaseFactor):
            def __init__(self, name: str, period: int = 20, **params):
                super().__init__(name, period=period, **params)
                self.period = period

            def _calculate(self, symbol: str, market_data: KlineEvent):
                # 你的计算逻辑
                return some_value
    """
    if not os.path.exists(file_path):
        print(f"❌ 文件不存在: {file_path}")
        return None

    try:
        # 获取当前工作目录
        original_dir = os.getcwd()

        # 动态导入模块
        module_name = os.path.splitext(os.path.basename(file_path))[0]
        abs_path = os.path.abspath(file_path)

        # 添加文件所在目录到sys.path以便相对导入工作
        file_dir = os.path.dirname(abs_path)
        if file_dir not in sys.path:
            sys.path.insert(0, file_dir)

        # 尝试使用标准导入（对于库中的文件）
        # 如果文件在market/factors/library下，直接导入该因子
        if 'market/factors/library' in file_path:
            # 提取因子名称
            factor_name = os.path.splitext(os.path.basename(file_path))[0]
            factor_name = factor_name.replace('_factor', '')  # 移除_factor后缀
            return load_factor_from_library(factor_name, **params)

        # 对于真正的自定义因子文件，使用动态加载
        spec = importlib.util.spec_from_file_location(module_name, abs_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        # 查找继承自BaseFactor的类
        factor_class = None
        for name in dir(module):
            obj = getattr(module, name)
            if isinstance(obj, type) and issubclass(obj, BaseFactor) and obj != BaseFactor:
                factor_class = obj
                break

        if factor_class is None:
            print(f"❌ 未找到继承自BaseFactor的因子类")
            return None

        # 创建实例
        instance_name = f"{module_name}_custom"
        instance = factor_class(name=instance_name, **params)

        print(f"✅ 加载自定义因子: {factor_class.__name__} ({instance_name})")
        return instance

    except Exception as e:
        print(f"❌ 加载自定义因子失败: {file_path}")
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
        return None


def load_factor_from_library(factor_name: str, **params) -> Optional[BaseFactor]:
    """
    从因子库加载因子

    Args:
        factor_name: 因子名称，如 'tenkan', 'kijun', 'ema', 'sma', 'rsi'
        **params: 因子参数

    Returns:
        因子实例
    """
    factor_name_lower = factor_name.lower()

    try:
        # 尝试从不同的因子库加载
        if factor_name_lower in ['tenkan', 'kijun', 'ema', 'ichimoku', 'breakout']:
            # Yun的因子库
            if factor_name_lower == 'tenkan':
                from market.factors.library.yun.tenkan_factor import TenkanFactor
                factor_class = TenkanFactor
            elif factor_name_lower == 'kijun':
                from market.factors.library.yun.kijun_factor import KijunFactor
                factor_class = KijunFactor
            elif factor_name_lower == 'ema':
                from market.factors.library.yun.ema_factor import EMAFactor
                factor_class = EMAFactor
            elif factor_name_lower == 'ichimoku':
                from market.factors.library.yun.ichimoku_combined_signal_factor import IchimokuCombinedSignalFactor
                factor_class = IchimokuCombinedSignalFactor
            elif factor_name_lower == 'breakout':
                from market.factors.library.yun.breakout_confirmation_factor import BreakoutConfirmationFactor
                factor_class = BreakoutConfirmationFactor
            else:
                print(f"❌ 暂不支持的Yun因子: {factor_name}")
                return None

        elif factor_name_lower in ['sma', 'rsi', 'atr', 'avg_volume']:
            # 标准因子库
            if factor_name_lower == 'sma':
                from market.factors.library.sma import SMAFactor
                factor_class = SMAFactor
            elif factor_name_lower == 'rsi':
                from market.factors.library.rsi import RSIFactor
                factor_class = RSIFactor
            elif factor_name_lower == 'atr':
                from market.factors.library.atr import ATRFactor
                factor_class = ATRFactor
            elif factor_name_lower == 'avg_volume':
                from market.factors.library.avg_volume import AvgVolumeFactor
                factor_class = AvgVolumeFactor
            else:
                print(f"❌ 暂不支持的标准因子: {factor_name}")
                return None
        else:
            print(f"❌ 未知因子: {factor_name}")
            print(f"   可用因子: tenkan, kijun, ema, ichimoku, breakout, sma, rsi, atr, avg_volume")
            return None

        # 创建实例
        instance_name = f"{factor_name_lower}_test"
        instance = factor_class(name=instance_name, **params)

        print(f"✅ 加载因子: {factor_class.__name__} ({instance_name})")
        return instance

    except Exception as e:
        print(f"❌ 加载因子失败: {factor_name}")
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
        return None


def generate_html_report(results_df: pd.DataFrame, ic_details: Dict, output_path: str):
    """
    生成HTML可视化报告

    Args:
        results_df: IC测试结果DataFrame
        ic_details: IC时间序列详细数据 {factor_name: {symbol: {'timestamps': [], 'ic_values': []}}}
        output_path: 输出HTML文件路径
    """
    if results_df.empty:
        print("⚠️ 没有数据可以生成报告")
        return

    # 准备数据
    factors = results_df['factor_name'].unique()

    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>因子IC测试报告 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f7fa;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .header h1 {{
            margin: 0 0 10px 0;
            font-size: 2em;
        }}
        .header p {{
            margin: 5px 0;
            opacity: 0.9;
        }}
        .section {{
            background: white;
            border-radius: 10px;
            padding: 25px;
            margin-bottom: 25px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .section-title {{
            font-size: 1.5em;
            font-weight: 600;
            margin-bottom: 20px;
            color: #2c3e50;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #e0e0e0;
        }}
        th {{
            background-color: #f8f9fa;
            font-weight: 600;
            color: #495057;
        }}
        tr:hover {{
            background-color: #f8f9fa;
        }}
        .positive {{
            color: #27ae60;
            font-weight: 600;
        }}
        .negative {{
            color: #e74c3c;
            font-weight: 600;
        }}
        .neutral {{
            color: #95a5a6;
        }}
        .chart-container {{
            height: 400px;
            margin: 20px 0;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea22 0%, #764ba222 100%);
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }}
        .stat-label {{
            font-size: 0.9em;
            color: #666;
            margin-bottom: 5px;
        }}
        .stat-value {{
            font-size: 1.8em;
            font-weight: 700;
            color: #2c3e50;
        }}
        .rating {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.85em;
            font-weight: 600;
        }}
        .rating-excellent {{ background: #27ae60; color: white; }}
        .rating-good {{ background: #f39c12; color: white; }}
        .rating-fair {{ background: #e67e22; color: white; }}
        .rating-poor {{ background: #e74c3c; color: white; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 因子IC测试报告</h1>
        <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p>测试因子数: {len(factors)} | 测试标的数: {len(results_df['symbol'].unique())}</p>
    </div>

    <div class="section">
        <div class="section-title">📈 测试结果汇总</div>
        <table>
            <thead>
                <tr>
                    <th>因子</th>
                    <th>标的</th>
                    <th>Mean IC</th>
                    <th>Std IC</th>
                    <th>IR</th>
                    <th>IC胜率</th>
                    <th>样本数</th>
                    <th>评级</th>
                </tr>
            </thead>
            <tbody>
    """

    # 添加表格行
    for _, row in results_df.iterrows():
        ic_class = 'positive' if row['mean_ic'] > 0 else 'negative'

        # 评级逻辑
        abs_ic = abs(row['mean_ic'])
        if abs_ic > 0.05 and row['positive_rate'] > 0.6:
            rating = '<span class="rating rating-excellent">优秀</span>'
        elif abs_ic > 0.03 and row['positive_rate'] > 0.5:
            rating = '<span class="rating rating-good">良好</span>'
        elif abs_ic > 0.02:
            rating = '<span class="rating rating-fair">一般</span>'
        else:
            rating = '<span class="rating rating-poor">较弱</span>'

        html_content += f"""
                <tr>
                    <td><strong>{row['factor_name']}</strong></td>
                    <td>{row['symbol']}</td>
                    <td class="{ic_class}">{row['mean_ic']:.4f}</td>
                    <td>{row['std_ic']:.4f}</td>
                    <td class="{ic_class}">{row['ir']:.3f}</td>
                    <td>{row['positive_rate']:.1%}</td>
                    <td>{int(row['sample_count'])}</td>
                    <td>{rating}</td>
                </tr>
        """

    html_content += """
            </tbody>
        </table>
    </div>

    <div class="section">
        <div class="section-title">📊 IC时间序列图</div>
    """

    # 为每个因子生成图表
    for factor_name in factors:
        html_content += f"""
        <h3>{factor_name} - IC时间序列</h3>
        <div id="chart_{factor_name}" class="chart-container"></div>
        """

    html_content += """
    </div>

    <div class="section">
        <div class="section-title">📋 评价标准说明</div>
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-label">IC绝对值</div>
                <div class="stat-value" style="font-size: 1.2em;">
                    >0.05 优秀<br>
                    0.03-0.05 良好<br>
                    0.02-0.03 一般<br>
                    <0.02 较弱
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-label">信息比率 (IR)</div>
                <div class="stat-value" style="font-size: 1.2em;">
                    >0.5 非常稳定<br>
                    0.3-0.5 较稳定<br>
                    <0.3 不够稳定
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-label">IC胜率</div>
                <div class="stat-value" style="font-size: 1.2em;">
                    >60% 优秀<br>
                    50%-60% 良好<br>
                    <50% 较弱
                </div>
            </div>
        </div>
    </div>

    <script>
    """

    # 生成图表JavaScript代码
    for factor_name in factors:
        factor_data = results_df[results_df['factor_name'] == factor_name]

        # 准备图表数据
        if factor_name in ic_details:
            for symbol in factor_data['symbol'].unique():
                if symbol in ic_details[factor_name]:
                    detail = ic_details[factor_name][symbol]
                    timestamps = detail['timestamps']
                    ic_values = detail['ic_values']

                    # 转换时间戳为日期字符串
                    dates = [datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M') for ts in timestamps]

                    html_content += f"""
        var chart_{factor_name.replace('-', '_')} = echarts.init(document.getElementById('chart_{factor_name}'));
        var option_{factor_name.replace('-', '_')} = {{
            title: {{ text: '{symbol}' }},
            tooltip: {{
                trigger: 'axis',
                axisPointer: {{ type: 'cross' }}
            }},
            xAxis: {{
                type: 'category',
                data: {dates},
                axisLabel: {{ rotate: 45 }}
            }},
            yAxis: {{
                type: 'value',
                name: 'IC值',
                axisLine: {{ show: true }},
                axisLabel: {{ formatter: '{{value}}' }}
            }},
            series: [{{
                name: 'IC',
                type: 'line',
                data: {ic_values},
                smooth: true,
                lineStyle: {{ width: 2 }},
                itemStyle: {{
                    color: function(params) {{
                        return params.value >= 0 ? '#27ae60' : '#e74c3c';
                    }}
                }}
            }},
            {{
                name: '零线',
                type: 'line',
                data: Array({len(ic_values)}).fill(0),
                lineStyle: {{ color: '#999', type: 'dashed', width: 1 }},
                symbol: 'none'
            }}]
        }};
        chart_{factor_name.replace('-', '_')}.setOption(option_{factor_name.replace('-', '_')});
                    """

    html_content += """
    </script>
</body>
</html>
    """

    # 写入文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"✅ HTML报告已生成: {output_path}")


def print_results_table(results_df: pd.DataFrame):
    """打印结果表格"""
    if results_df.empty:
        print("❌ 没有测试结果")
        return

    print("\n" + "="*100)
    print("📊 因子IC测试结果汇总")
    print("="*100)

    # 按因子分组显示
    for factor_name in results_df['factor_name'].unique():
        factor_results = results_df[results_df['factor_name'] == factor_name]

        print(f"\n🔍 因子: {factor_name}")
        print("-"*100)
        print(f"{'标的':<10} {'Mean IC':<12} {'Std IC':<12} {'IR':<10} {'胜率':<10} {'样本数':<10} {'数据点':<10}")
        print("-"*100)

        for _, row in factor_results.iterrows():
            print(f"{row['symbol']:<10} "
                  f"{row['mean_ic']:>11.4f} "
                  f"{row['std_ic']:>11.4f} "
                  f"{row['ir']:>9.3f} "
                  f"{row['positive_rate']:>9.1%} "
                  f"{row['sample_count']:>9.0f} "
                  f"{row['data_points']:>9.0f}")

        # 显示平均统计
        print("-"*100)
        print(f"{'平均':<10} "
              f"{factor_results['mean_ic'].mean():>11.4f} "
              f"{factor_results['std_ic'].mean():>11.4f} "
              f"{factor_results['ir'].mean():>9.3f} "
              f"{factor_results['positive_rate'].mean():>9.1%} "
              f"{factor_results['sample_count'].mean():>9.0f} "
              f"{factor_results['data_points'].mean():>9.0f}")

    print("\n" + "="*100)
    print("📋 评价标准:")
    print("   IC绝对值: >0.05(优秀) | 0.03-0.05(良好) | 0.02-0.03(一般) | <0.02(较弱)")
    print("   IR: >0.5(非常稳定) | 0.3-0.5(较稳定) | <0.3(不够稳定)")
    print("   胜率: >60%(优秀) | 50%-60%(良好) | <50%(较弱)")
    print("="*100)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='因子IC值测试工具')
    parser.add_argument('--symbols', nargs='+', default=['BTC'],
                       help='测试标的列表，如: BTC ETH SOL')
    parser.add_argument('--factors', nargs='+', default=None,
                       help='测试因子列表，如: tenkan kijun ema')
    parser.add_argument('--custom-factor', type=str, default=None,
                       help='自定义因子文件路径 (.py文件)')
    parser.add_argument('--days', type=int, default=100,
                       help='回溯天数 (默认: 100)')
    parser.add_argument('--forward', type=int, default=1,
                       help='前瞻期数 (默认: 1)')
    parser.add_argument('--output', type=str, default='ic_test_results.csv',
                       help='输出CSV文件路径 (默认: ic_test_results.csv)')
    parser.add_argument('--report', type=str, default=None,
                       help='生成HTML报告文件路径 (可选)')

    # 因子参数
    parser.add_argument('--period', type=int, default=None,
                       help='因子周期参数 (可选)')

    args = parser.parse_args()

    # 验证参数
    if args.factors is None and args.custom_factor is None:
        args.factors = ['tenkan']  # 默认使用tenkan因子

    print("="*100)
    print("🚀 因子IC测试工具")
    print("="*100)
    print(f"📋 测试配置:")
    print(f"   标的: {args.symbols}")
    if args.factors:
        print(f"   因子: {args.factors}")
    if args.custom_factor:
        print(f"   自定义因子: {args.custom_factor}")
    print(f"   回溯天数: {args.days}")
    print(f"   前瞻期数: {args.forward}")
    if args.period:
        print(f"   因子周期: {args.period}")
    print("="*100)

    # 1. 连接数据库
    db_loader = ClickHouseDataLoader()
    if not db_loader.connect():
        return

    try:
        # 2. 加载因子
        factors = []

        # 加载内置因子
        if args.factors:
            for factor_name in args.factors:
                params = {}
                if args.period:
                    params['period'] = args.period

                factor = load_factor_from_library(factor_name, **params)
                if factor:
                    factors.append(factor)

        # 加载自定义因子
        if args.custom_factor:
            params = {}
            if args.period:
                params['period'] = args.period

            custom_factor = load_custom_factor_from_file(args.custom_factor, **params)
            if custom_factor:
                factors.append(custom_factor)

        if not factors:
            print("❌ 没有成功加载任何因子")
            return

        # 3. 创建测试器
        tester = FactorICTester(db_loader)

        # 4. 执行测试
        results_df, ic_details = tester.test_multiple_factors(
            factors=factors,
            symbols=args.symbols,
            days=args.days,
            forward_periods=args.forward
        )

        # 5. 显示结果
        print_results_table(results_df)

        # 6. 保存CSV结果
        if args.output:
            results_df.to_csv(args.output, index=False)
            print(f"\n💾 结果已保存到: {args.output}")

        # 7. 生成HTML报告
        if args.report:
            generate_html_report(results_df, ic_details, args.report)

    finally:
        db_loader.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
因子数据收集器

功能：
1. 从现有因子库收集所有因子数据
2. 整合多个时间序列的因子值
3. 支持多种数据源（CSV、数据库等）
4. 提供统一的因子数据格式
"""

import os
import polars as pl
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from pathlib import Path
import sys

# 添加父目录到路径，以便导入现有模块
sys.path.append(str(Path(__file__).parent.parent.parent))

from market.factors.registry import FactorRegistry
from market.factors.engine import FactorEngine
from events import KlineEvent


class FactorCollector:
    """
    因子数据收集器
    
    集成现有的因子计算框架，收集和整理所有因子数据
    """
    
    def __init__(self, data_path: str = "/home/jovyan/work/lxk/quant/crypto_download"):
        self.data_path = data_path
        self.factor_registry = FactorRegistry()
        self.factor_engine = FactorEngine()
        
        # 注册所有可用因子
        self._register_all_factors()
        
    def _register_all_factors(self):
        """注册所有可用的因子"""
        # 注册基础因子
        try:
            from market.factors.library.rsi import RSI
            from market.factors.library.sma import SMA
            from market.factors.library.macd import MACD
            from market.factors.library.bolling import BollingerBands
            
            self.factor_registry.register('rsi', RSI)
            self.factor_registry.register('sma', SMA)
            self.factor_registry.register('macd', MACD)
            self.factor_registry.register('bollinger', BollingerBands)
            
            print("✅ 已注册基础因子")
        except ImportError as e:
            print(f"⚠️ 导入基础因子失败: {e}")
        
        # 注册转换后的因子
        try:
            converted_factors_path = Path(__file__).parent.parent.parent / "market" / "factors" / "library" / "converted_factors"
            if converted_factors_path.exists():
                sys.path.append(str(converted_factors_path))
                
                # 动态导入一些重要的转换因子
                factor_files = [
                    'Rsi.py', 'Macd.py', 'Cci.py', 'Atr.py', 'Ma.py',
                    'Bias.py', 'Bolling.py', 'Mtm.py', 'Obv.py'
                ]
                
                for factor_file in factor_files:
                    factor_path = converted_factors_path / factor_file
                    if factor_path.exists():
                        try:
                            factor_name = factor_file.replace('.py', '').lower()
                            # 这里可以动态导入因子类
                            print(f"✅ 发现因子文件: {factor_name}")
                        except Exception as e:
                            print(f"⚠️ 导入因子 {factor_file} 失败: {e}")
                            
        except Exception as e:
            print(f"⚠️ 导入转换因子失败: {e}")
    
    def collect_historical_data(self, symbol: str, start_date: str, end_date: str) -> pl.DataFrame:
        """
        收集历史K线数据
        
        Args:
            symbol: 交易对符号
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            
        Returns:
            包含OHLCV数据的DataFrame
        """
        try:
            # 构建数据文件路径
            data_file = os.path.join(self.data_path, f"{symbol}.csv")
            
            if not os.path.exists(data_file):
                raise FileNotFoundError(f"数据文件不存在: {data_file}")
            
            # 读取数据
            df = pl.read_csv(data_file)
            
            # 确保有必要的列
            required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                raise ValueError(f"缺少必要列: {missing_columns}")
            
            # 转换时间戳
            if df['timestamp'].dtype == pl.Utf8:
                df = df.with_columns(
                    pl.col('timestamp').str.strptime(pl.Datetime, "%Y-%m-%d %H:%M:%S").alias('timestamp')
                )
            
            # 过滤时间范围
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            df = df.filter(
                (pl.col('timestamp') >= start_dt) & 
                (pl.col('timestamp') <= end_dt)
            )
            
            print(f"✅ 成功加载 {symbol} 数据: {len(df)} 条记录")
            return df
            
        except Exception as e:
            print(f"❌ 加载 {symbol} 数据失败: {e}")
            return pl.DataFrame()
    
    def calculate_factors(self, kline_data: pl.DataFrame, factor_configs: Dict[str, Dict]) -> pl.DataFrame:
        """
        计算所有配置的因子
        
        Args:
            kline_data: K线数据
            factor_configs: 因子配置 {factor_name: {param1: value1, ...}}
            
        Returns:
            包含所有因子值的DataFrame
        """
        if kline_data.is_empty():
            return pl.DataFrame()
        
        # 初始化因子引擎
        factors_data = []
        
        # 遍历每一行数据，计算因子
        for row in kline_data.iter_rows(named=True):
            # 创建KlineEvent
            kline_event = KlineEvent(
                symbol="BTCUSDT",  # 暂时硬编码
                timestamp=row['timestamp'],
                open=float(row['open']),
                high=float(row['high']),
                low=float(row['low']),
                close=float(row['close']),
                volume=float(row['volume'])
            )
            
            # 计算所有因子
            factor_values = {'timestamp': row['timestamp']}
            
            for factor_name, params in factor_configs.items():
                try:
                    # 获取因子实例
                    factor_class = self.factor_registry.get(factor_name)
                    if factor_class:
                        factor_instance = factor_class(name=factor_name, **params)
                        value = factor_instance.calculate("BTCUSDT", kline_event)
                        
                        if value is not None:
                            factor_values[f"{factor_name}_{params}"] = value
                        else:
                            factor_values[f"{factor_name}_{params}"] = None
                except Exception as e:
                    print(f"⚠️ 计算因子 {factor_name} 失败: {e}")
                    factor_values[f"{factor_name}_{params}"] = None
            
            factors_data.append(factor_values)
        
        # 转换为DataFrame
        if factors_data:
            factors_df = pl.DataFrame(factors_data)
            print(f"✅ 成功计算 {len(factor_configs)} 个因子")
            return factors_df
        else:
            return pl.DataFrame()
    
    def collect_factor_matrix(self, 
                             symbols: List[str], 
                             start_date: str, 
                             end_date: str,
                             factor_configs: Dict[str, Dict]) -> Dict[str, pl.DataFrame]:
        """
        收集多个交易对的因子矩阵
        
        Args:
            symbols: 交易对列表
            start_date: 开始日期
            end_date: 结束日期  
            factor_configs: 因子配置
            
        Returns:
            {symbol: factors_dataframe} 的字典
        """
        factor_matrix = {}
        
        for symbol in symbols:
            print(f"🔄 处理 {symbol}...")
            
            # 收集历史数据
            kline_data = self.collect_historical_data(symbol, start_date, end_date)
            
            if not kline_data.is_empty():
                # 计算因子
                factors_df = self.calculate_factors(kline_data, factor_configs)
                
                if not factors_df.is_empty():
                    # 合并价格数据和因子数据
                    combined_df = kline_data.join(factors_df, on='timestamp', how='inner')
                    factor_matrix[symbol] = combined_df
                    print(f"✅ {symbol} 完成，包含 {len(combined_df)} 条记录")
                else:
                    print(f"⚠️ {symbol} 因子计算失败")
            else:
                print(f"⚠️ {symbol} 数据加载失败")
        
        return factor_matrix
    
    def get_available_symbols(self) -> List[str]:
        """获取可用的交易对列表"""
        symbols = []
        
        try:
            for file in os.listdir(self.data_path):
                if file.endswith('.csv'):
                    symbol = file.replace('.csv', '')
                    symbols.append(symbol)
        except Exception as e:
            print(f"❌ 获取交易对列表失败: {e}")
        
        return sorted(symbols)
    
    def export_factor_data(self, factor_matrix: Dict[str, pl.DataFrame], output_path: str):
        """
        导出因子数据到文件
        
        Args:
            factor_matrix: 因子矩阵数据
            output_path: 输出路径
        """
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # 将所有交易对的数据合并
            all_data = []
            for symbol, df in factor_matrix.items():
                df_with_symbol = df.with_columns(pl.lit(symbol).alias('symbol'))
                all_data.append(df_with_symbol)
            
            if all_data:
                combined_df = pl.concat(all_data)
                combined_df.write_csv(output_path)
                print(f"✅ 因子数据已导出到: {output_path}")
            else:
                print("⚠️ 没有数据可导出")
                
        except Exception as e:
            print(f"❌ 导出数据失败: {e}")


if __name__ == "__main__":
    # 测试代码
    collector = FactorCollector()
    
    # 获取可用交易对
    symbols = collector.get_available_symbols()[:3]  # 取前3个进行测试
    print(f"可用交易对: {symbols}")
    
    # 配置要计算的因子
    factor_configs = {
        'rsi': {'period': 14},
        'sma': {'period': 20},
        'rsi': {'period': 30}  # 不同参数的RSI
    }
    
    # 收集因子数据
    factor_matrix = collector.collect_factor_matrix(
        symbols=symbols,
        start_date="2024-01-01",
        end_date="2024-12-31", 
        factor_configs=factor_configs
    )
    
    # 导出数据
    output_path = "/home/jovyan/work/lxk/quant/ml_lightgbm/results/factor_data.csv"
    collector.export_factor_data(factor_matrix, output_path)
#!/usr/bin/env python3
"""
ClickHouse数据适配器

专门用于从ClickHouse数据库获取历史数据并进行因子计算
"""

import sys
from pathlib import Path
import polars as pl
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import asyncio

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))

from market.data.providers.clickhouse import ClickHouseProvider
from events import KlineEvent
try:
    from .factor_library_adapter import FactorLibraryAdapter
except ImportError:
    from factor_library_adapter import FactorLibraryAdapter


class ClickHouseDataAdapter:
    """
    ClickHouse数据适配器
    
    从ClickHouse获取历史数据并计算因子
    """
    
    def __init__(self, 
                 host: str = '192.168.2.20',
                 port: int = 8123,
                 username: str = 'default', 
                 password: str = 'qIU197346852',
                 database: str = 'test',
                 table: str = 'crypto_spot_history_data_1min'):
        """
        初始化ClickHouse数据适配器
        
        Args:
            host: ClickHouse主机地址
            port: 端口
            username: 用户名
            password: 密码
            database: 数据库名
            table: 数据表名
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self.table = table
        
        # 初始化ClickHouse提供者
        self.provider = ClickHouseProvider(
            table=table,
            resolution='1min',
            host=host,
            port=port,
            username=username,
            password=password,
            database=database
        )
        
        # 初始化因子库适配器
        self.factor_adapter = FactorLibraryAdapter()
        
        # 连接状态
        self.is_connected = False
    
    def connect(self) -> bool:
        """连接到ClickHouse数据库"""
        try:
            self.is_connected = self.provider.connect()
            if self.is_connected:
                print("✅ ClickHouse数据库连接成功")
            else:
                print("❌ ClickHouse数据库连接失败")
            return self.is_connected
        except Exception as e:
            print(f"❌ ClickHouse连接异常: {e}")
            return False
    
    def disconnect(self) -> None:
        """断开数据库连接"""
        if self.provider:
            self.provider.disconnect()
            self.is_connected = False
            print("✅ ClickHouse数据库连接已断开")
    
    def get_available_symbols(self) -> List[str]:
        """获取可用的交易对列表"""
        if not self.is_connected:
            print("❌ 数据库未连接")
            return []
        
        try:
            # 查询所有可用的交易对
            query = f"""
            SELECT DISTINCT symbol 
            FROM {self.table} 
            WHERE symbol LIKE '%USDT'
            ORDER BY symbol
            """
            
            result = self.provider.client.query(query)
            symbols = [row[0] for row in result.result_rows]
            
            print(f"✅ 发现 {len(symbols)} 个交易对")
            return symbols
            
        except Exception as e:
            print(f"❌ 获取交易对失败: {e}")
            return []
    
    def get_data_range(self, symbol: str) -> Optional[Tuple[datetime, datetime]]:
        """获取指定交易对的数据时间范围"""
        if not self.is_connected:
            return None
        
        try:
            query = f"""
            SELECT 
                MIN(timestamp) as start_time,
                MAX(timestamp) as end_time,
                COUNT(*) as record_count
            FROM {self.table} 
            WHERE symbol = '{symbol}'
            """
            
            result = self.provider.client.query(query)
            if result.result_rows:
                row = result.result_rows[0]
                # Handle different timestamp formats
                try:
                    if isinstance(row[0], datetime):
                        start_time = row[0]
                    else:
                        # Try Unix timestamp first (milliseconds)
                        try:
                            start_timestamp = int(row[0])
                            if start_timestamp > 1e12:  # Milliseconds
                                start_time = datetime.fromtimestamp(start_timestamp / 1000)
                            else:  # Seconds
                                start_time = datetime.fromtimestamp(start_timestamp)
                        except (ValueError, TypeError):
                            # Fallback to string parsing
                            start_time_str = str(row[0])
                            if 'T' in start_time_str:
                                start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
                            else:
                                start_time = datetime.strptime(start_time_str, '%Y-%m-%d %H:%M:%S')
                    
                    if isinstance(row[1], datetime):
                        end_time = row[1]
                    else:
                        # Try Unix timestamp first (milliseconds)
                        try:
                            end_timestamp = int(row[1])
                            if end_timestamp > 1e12:  # Milliseconds
                                end_time = datetime.fromtimestamp(end_timestamp / 1000)
                            else:  # Seconds
                                end_time = datetime.fromtimestamp(end_timestamp)
                        except (ValueError, TypeError):
                            # Fallback to string parsing
                            end_time_str = str(row[1])
                            if 'T' in end_time_str:
                                end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
                            else:
                                end_time = datetime.strptime(end_time_str, '%Y-%m-%d %H:%M:%S')
                except Exception as parse_error:
                    print(f"❌ 时间解析失败: {parse_error}, 原始数据: {row[0]}, {row[1]}")
                    return None
                
                record_count = row[2]
                
                print(f"📊 {symbol} 数据范围:")
                print(f"   开始时间: {start_time}")
                print(f"   结束时间: {end_time}")
                print(f"   记录数量: {record_count:,}")
                
                return start_time, end_time
            
        except Exception as e:
            print(f"❌ 获取数据范围失败: {e}")
            
        return None
    
    def fetch_historical_data(self, 
                             symbol: str,
                             start_time: str,
                             end_time: str,
                             limit: Optional[int] = None) -> Optional[pl.DataFrame]:
        """
        获取历史数据
        
        Args:
            symbol: 交易对符号
            start_time: 开始时间 'YYYY-MM-DD HH:MM:SS'
            end_time: 结束时间 'YYYY-MM-DD HH:MM:SS'
            limit: 限制记录数
            
        Returns:
            历史数据DataFrame
        """
        if not self.is_connected:
            print("❌ 数据库未连接")
            return None
        
        try:
            # Convert datetime strings to Unix timestamps (milliseconds)
            from datetime import datetime
            
            if isinstance(start_time, str):
                start_dt = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
                start_timestamp = int(start_dt.timestamp() * 1000)
            else:
                start_timestamp = int(start_time.timestamp() * 1000)
                
            if isinstance(end_time, str):
                end_dt = datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
                end_timestamp = int(end_dt.timestamp() * 1000)
            else:
                end_timestamp = int(end_time.timestamp() * 1000)
            
            # 构建查询
            query = f"""
            SELECT 
                timestamp,
                symbol,
                open,
                high,
                low,
                close,
                volume
            FROM {self.table}
            WHERE symbol = '{symbol}'
              AND timestamp >= {start_timestamp}
              AND timestamp <= {end_timestamp}
            ORDER BY timestamp
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            print(f"🔄 查询 {symbol} 历史数据...")
            print(f"   时间范围: {start_time} ~ {end_time}")
            
            # 执行查询
            result = self.provider.client.query(query)
            
            if not result.result_rows:
                print(f"⚠️ 没有找到 {symbol} 的数据")
                return None
            
            # 转换为DataFrame
            data = []
            for row in result.result_rows:
                # Convert timestamp (Unix milliseconds) to datetime
                timestamp_ms = int(row[0])
                timestamp_dt = datetime.fromtimestamp(timestamp_ms / 1000)
                
                data.append({
                    'timestamp': timestamp_dt,
                    'symbol': row[1],
                    'open': float(row[2]),
                    'high': float(row[3]),
                    'low': float(row[4]),
                    'close': float(row[5]),
                    'volume': float(row[6])
                })
            
            df = pl.DataFrame(data)
            
            print(f"✅ 成功获取 {len(df)} 条 {symbol} 数据")
            return df
            
        except Exception as e:
            print(f"❌ 获取历史数据失败: {e}")
            return None
    
    def calculate_factors_for_data(self, 
                                  df: pl.DataFrame,
                                  factor_configs: Dict[str, Dict[str, Any]],
                                  symbol: Optional[str] = None) -> pl.DataFrame:
        """
        为历史数据计算因子
        
        Args:
            df: 历史价格数据
            factor_configs: 因子配置 {instance_name: {'factor_class': 'RsiFactor', 'params': {...}}}
            symbol: 交易对符号
            
        Returns:
            包含因子值的DataFrame
        """
        if df.is_empty():
            print("⚠️ 输入数据为空")
            return df
        
        # 使用DataFrame中的symbol或传入的symbol
        if symbol is None:
            if 'symbol' in df.columns:
                symbol = df['symbol'][0]
            else:
                symbol = 'UNKNOWN'
        
        print(f"🔄 为 {symbol} 计算 {len(factor_configs)} 个因子...")
        
        # 创建因子实例
        factor_instances = self.factor_adapter.create_factor_set(factor_configs)
        
        if not factor_instances:
            print("❌ 没有创建成功的因子实例")
            return df
        
        # 初始化因子值存储
        factor_values = {name: [] for name in factor_instances.keys()}
        
        # 逐行计算因子
        for row in df.iter_rows(named=True):
            # 创建KlineEvent
            kline_event = KlineEvent(
                symbol=symbol,
                exchange="BINANCE",  # Assuming crypto data is from Binance
                market="CRYPTO",     # Market type is crypto
                timestamp=int(row['timestamp'].timestamp() * 1000),
                open=row['open'],
                high=row['high'],
                low=row['low'],
                close=row['close'],
                volume=int(row['volume'])
            )
            
            # 计算每个因子
            for factor_name, factor_instance in factor_instances.items():
                try:
                    value = factor_instance.calculate(symbol, kline_event)
                    factor_values[factor_name].append(value)
                except Exception as e:
                    print(f"⚠️ 计算因子 {factor_name} 失败: {e}")
                    factor_values[factor_name].append(None)
        
        # 将因子值添加到DataFrame
        for factor_name, values in factor_values.items():
            df = df.with_columns(pl.Series(factor_name, values))
        
        # 统计计算结果
        valid_factors = []
        for factor_name in factor_instances.keys():
            valid_count = df[factor_name].drop_nulls().len()
            total_count = len(df)
            valid_ratio = valid_count / total_count if total_count > 0 else 0
            
            if valid_ratio > 0.1:  # 至少10%的数据有效
                valid_factors.append(factor_name)
            
            print(f"   {factor_name}: {valid_count}/{total_count} ({valid_ratio:.1%}) 有效")
        
        print(f"✅ 因子计算完成，{len(valid_factors)}/{len(factor_instances)} 个因子有效")
        
        return df
    
    def create_ml_dataset(self, 
                         symbols: List[str],
                         start_time: str,
                         end_time: str,
                         factor_count: int = 30,
                         max_records_per_symbol: int = 10000) -> Optional[pl.DataFrame]:
        """
        创建机器学习数据集
        
        Args:
            symbols: 交易对列表
            start_time: 开始时间
            end_time: 结束时间  
            factor_count: 要使用的因子数量
            max_records_per_symbol: 每个交易对的最大记录数
            
        Returns:
            ML数据集DataFrame
        """
        if not self.is_connected:
            if not self.connect():
                return None
        
        print(f"🚀 开始创建ML数据集...")
        print(f"   交易对: {symbols}")
        print(f"   时间范围: {start_time} ~ {end_time}")
        print(f"   因子数量: {factor_count}")
        
        # 获取推荐因子配置
        recommended_factors = self.factor_adapter.get_recommended_factors(factor_count)
        factor_configs = {}
        
        for rec in recommended_factors:
            factor_configs[rec['instance_name']] = {
                'factor_class': rec['factor_class'],
                'params': rec['params']
            }
        
        print(f"🔧 准备计算因子: {list(factor_configs.keys())[:5]}...")
        
        # 收集所有交易对的数据
        all_data = []
        
        for symbol in symbols:
            print(f"\\n📊 处理 {symbol}...")
            
            # 获取历史数据
            df = self.fetch_historical_data(
                symbol, start_time, end_time, 
                limit=max_records_per_symbol
            )
            
            if df is None or df.is_empty():
                print(f"⚠️ {symbol} 数据为空，跳过")
                continue
            
            # 计算因子
            df_with_factors = self.calculate_factors_for_data(df, factor_configs, symbol)
            
            # 添加到总数据集
            all_data.append(df_with_factors)
        
        if not all_data:
            print("❌ 没有收集到任何有效数据")
            return None
        
        # 合并所有数据
        combined_df = pl.concat(all_data)
        
        # 移除包含空值过多的行
        factor_columns = list(factor_configs.keys())
        
        # 计算每行的有效因子数量
        valid_factor_counts = []
        for row in combined_df.iter_rows(named=True):
            valid_count = sum(1 for col in factor_columns if row.get(col) is not None)
            valid_factor_counts.append(valid_count)
        
        combined_df = combined_df.with_columns(
            pl.Series('valid_factor_count', valid_factor_counts)
        )
        
        # 筛选有效因子数量足够的行
        min_valid_factors = max(1, len(factor_columns) // 2)  # 至少一半因子有效
        combined_df = combined_df.filter(pl.col('valid_factor_count') >= min_valid_factors)
        
        print(f"\\n✅ ML数据集创建完成:")
        print(f"   总记录数: {len(combined_df):,}")
        print(f"   交易对数: {combined_df['symbol'].n_unique()}")
        print(f"   因子数量: {len(factor_columns)}")
        print(f"   时间跨度: {combined_df['timestamp'].min()} ~ {combined_df['timestamp'].max()}")
        
        return combined_df.drop('valid_factor_count')
    
    def export_dataset(self, 
                      df: pl.DataFrame, 
                      output_path: str = "/home/jovyan/work/lxk/quant/ml_lightgbm/results/clickhouse_dataset.csv") -> None:
        """导出数据集"""
        try:
            # 确保输出目录存在
            output_dir = Path(output_path).parent
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 导出CSV
            df.write_csv(output_path)
            
            # 导出Parquet（更高效的格式）
            parquet_path = str(output_path).replace('.csv', '.parquet')
            df.write_parquet(parquet_path)
            
            print(f"✅ 数据集已导出:")
            print(f"   CSV: {output_path}")
            print(f"   Parquet: {parquet_path}")
            print(f"   大小: {len(df):,} 行 x {len(df.columns)} 列")
            
        except Exception as e:
            print(f"❌ 导出数据集失败: {e}")
    
    async def stream_calculate_factors(self, 
                                      symbol: str,
                                      factor_configs: Dict[str, Dict[str, Any]],
                                      start_time: str,
                                      end_time: str,
                                      batch_size: int = 1000) -> None:
        """
        流式计算因子（用于大数据集）
        
        Args:
            symbol: 交易对
            factor_configs: 因子配置
            start_time: 开始时间
            end_time: 结束时间
            batch_size: 批处理大小
        """
        print(f"🌊 开始流式计算 {symbol} 因子...")
        
        # 创建因子实例
        factor_instances = self.factor_adapter.create_factor_set(factor_configs)
        
        if not factor_instances:
            print("❌ 没有创建成功的因子实例")
            return
        
        # 分批获取数据
        current_time = datetime.fromisoformat(start_time)
        end_datetime = datetime.fromisoformat(end_time)
        
        batch_count = 0
        total_processed = 0
        
        while current_time < end_datetime:
            # 计算批次结束时间
            batch_end = current_time + timedelta(hours=batch_size // 60)  # 假设1分钟数据
            batch_end = min(batch_end, end_datetime)
            
            # 获取批次数据
            batch_df = self.fetch_historical_data(
                symbol,
                current_time.strftime('%Y-%m-%d %H:%M:%S'),
                batch_end.strftime('%Y-%m-%d %H:%M:%S'),
                limit=batch_size
            )
            
            if batch_df is None or batch_df.is_empty():
                current_time = batch_end
                continue
            
            # 计算因子
            batch_with_factors = self.calculate_factors_for_data(
                batch_df, factor_configs, symbol
            )
            
            batch_count += 1
            total_processed += len(batch_with_factors)
            
            print(f"   批次 {batch_count}: 处理 {len(batch_with_factors)} 条记录")
            
            # 这里可以保存批次结果或进行其他处理
            
            current_time = batch_end
            
            # 避免过快查询
            await asyncio.sleep(0.1)
        
        print(f"✅ 流式计算完成，总计处理 {total_processed:,} 条记录")


async def main():
    """测试ClickHouse数据适配器"""
    print("🧪 测试ClickHouse数据适配器...")
    
    # 创建适配器
    adapter = ClickHouseDataAdapter()
    
    # 连接数据库
    if not adapter.connect():
        print("❌ 无法连接到数据库")
        return
    
    # 获取可用交易对
    symbols = adapter.get_available_symbols()
    print(f"\\n📋 可用交易对: {symbols[:5]}...")
    
    if not symbols:
        print("❌ 没有可用的交易对数据")
        return
    
    # 测试数据范围
    test_symbol = 'BTCUSDT' if 'BTCUSDT' in symbols else symbols[0]
    data_range = adapter.get_data_range(test_symbol)
    
    if data_range:
        start_time, end_time = data_range
        
        # 使用一个安全的测试日期范围 (2024年的数据)
        test_end = datetime(2024, 10, 12, 16, 0, 0)
        test_start = test_end - timedelta(hours=24)
        
        print(f"\\n🔧 测试数据获取和因子计算...")
        
        # 创建小型ML数据集
        ml_dataset = adapter.create_ml_dataset(
            symbols=[test_symbol],
            start_time=test_start.strftime('%Y-%m-%d %H:%M:%S'),
            end_time=test_end.strftime('%Y-%m-%d %H:%M:%S'),
            factor_count=10,
            max_records_per_symbol=1000
        )
        
        if ml_dataset is not None:
            print(f"✅ 测试成功创建ML数据集: {ml_dataset.shape}")
            
            # 显示数据集预览
            print(f"\\n📊 数据集预览:")
            print(ml_dataset.head(3))
            
            # 导出测试数据集
            adapter.export_dataset(ml_dataset)
            
        else:
            print("❌ ML数据集创建失败")
    
    # 断开连接
    adapter.disconnect()
    print("✅ ClickHouse数据适配器测试完成")


if __name__ == "__main__":
    asyncio.run(main())
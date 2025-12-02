"""
测试历史数据下载并推送到ClickHouse
下载2025-10-19的BTC 1分钟合约数据
"""

import sys
import os
from datetime import datetime
import pandas as pd
import requests

# 导入下载器
from historical_downloader import BinanceHistoricalAPI, DownloadConfig

# ClickHouse配置
CH_HOST = "192.168.2.20"
CH_PORT = 8123
CH_USER = "default"
CH_PASSWORD = "qIU197346852"
CH_DATABASE = "test"
CH_TABLE = "crypto_spot_history_data_1min"

def test_download():
    """测试下载功能"""
    print("=" * 60)
    print("测试历史数据下载 - BTC 2024-10-19")
    print("=" * 60)

    # 配置
    market_type = "futures"  # 合约市场
    interval = "1m"
    symbol = "BTCUSDT"
    start_date = datetime(2024, 10, 19, 0, 0, 0)
    end_date = datetime(2024, 10, 20, 0, 0, 0)

    print(f"市场类型: {market_type}")
    print(f"交易对: {symbol}")
    print(f"周期: {interval}")
    print(f"日期: {start_date.strftime('%Y-%m-%d')}")
    print("-" * 60)

    # 创建API实例
    api = BinanceHistoricalAPI(market_type)

    # 下载数据
    print("\n开始下载...")
    df = api.download_symbol_klines(symbol, start_date, end_date, interval)

    if df.empty:
        print("❌ 下载失败，未获取到数据")
        return None

    print(f"✅ 下载成功！共 {len(df)} 条数据")
    print("\n数据预览:")
    print(df.head(10))
    print("\n数据统计:")
    print(f"  时间范围: {df['open_time'].min()} 至 {df['open_time'].max()}")
    print(f"  开盘价范围: {df['open'].min():.2f} - {df['open'].max():.2f}")
    print(f"  收盘价范围: {df['close'].min():.2f} - {df['close'].max():.2f}")
    print(f"  成交量总计: {df['volume'].sum():.4f}")

    # 保存到CSV
    output_file = f"test_{symbol}_{start_date.strftime('%Y%m%d')}_{interval}.csv"
    df.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"\n✅ 数据已保存到: {output_file}")

    return df

def push_to_clickhouse(df, num_rows=10):
    """推送数据到ClickHouse"""
    if df is None or df.empty:
        print("❌ 没有数据可推送")
        return

    print("\n" + "=" * 60)
    print(f"推送数据到ClickHouse (前{num_rows}条)")
    print("=" * 60)

    url = f"http://{CH_HOST}:{CH_PORT}/"
    params = {
        "user": CH_USER,
        "password": CH_PASSWORD,
        "database": CH_DATABASE
    }

    # 取前N条数据
    sample_df = df.head(num_rows).copy()

    # 准备数据
    rows = []
    for _, row in sample_df.iterrows():
        # 转换时间格式
        timestamp = int(row['open_time'].timestamp() * 1000)
        time_format = int(row['open_time'].strftime('%Y%m%d%H%M%S'))

        # 构建数据行
        data_row = {
            'symbol': row['symbol'],
            'timestamp': timestamp,
            'time': time_format,
            'open': float(row['open']),
            'high': float(row['high']),
            'low': float(row['low']),
            'close': float(row['close']),
            'volume': float(row['volume']),
            'quoteVolume': float(row['quote_volume']),
            'count': int(row['trades']),
            'buyVolume': float(row['taker_buy_volume']),
            'buyQuoteVolume': float(row['taker_buy_quote_volume']),
            'data_source': row['exchange']
        }
        rows.append(data_row)

    # 构建INSERT语句
    values = []
    for r in rows:
        value = f"('{r['symbol']}', {r['timestamp']}, {r['time']}, {r['open']}, {r['high']}, {r['low']}, {r['close']}, {r['volume']}, {r['quoteVolume']}, {r['count']}, {r['buyVolume']}, {r['buyQuoteVolume']}, '{r['data_source']}')"
        values.append(value)

    query = f"INSERT INTO {CH_TABLE} (symbol, timestamp, time, open, high, low, close, volume, quoteVolume, count, buyVolume, buyQuoteVolume, data_source) VALUES {','.join(values)}"

    # 执行插入
    try:
        response = requests.post(url, params=params, data=query.encode('utf-8'), timeout=30)

        if response.status_code == 200:
            print(f"✅ 成功推送 {num_rows} 条数据到ClickHouse")

            # 验证数据
            verify_query = f"SELECT symbol, time, open, close, volume FROM {CH_TABLE} WHERE symbol='BTCUSDT' AND time >= {rows[0]['time']} AND time <= {rows[-1]['time']} ORDER BY time LIMIT {num_rows}"
            verify_response = requests.post(url, params=params, data=verify_query.encode('utf-8'))

            print("\n验证已插入的数据:")
            print(verify_response.text)

        else:
            print(f"❌ 推送失败: {response.text}")

    except Exception as e:
        print(f"❌ 推送异常: {e}")

def main():
    """主函数"""
    # 1. 测试下载
    df = test_download()

    if df is not None:
        # 2. 推送到ClickHouse
        push_to_clickhouse(df, num_rows=10)

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 程序异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

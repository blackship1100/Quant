#!/usr/bin/env python3
"""
Python回测对比测试 - 与FMZ平台结果对比
使用与FMZ策略完全相同的逻辑和参数
"""

import numpy as np
import pandas as pd
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

print("📊 Python回测对比测试 (与FMZ平台对比)")

def create_sample_data():
    """创建示例数据 - 模拟1小时K线"""
    np.random.seed(42)  # 固定随机种子
    
    # 生成100根1小时K线
    start_time = pd.Timestamp('2024-01-01 00:00:00')
    times = pd.date_range(start_time, periods=100, freq='1H')
    
    # 生成价格数据
    base_price = 67000
    prices = []
    
    for i in range(100):
        # 模拟价格随机游走
        change = np.random.normal(0, 0.01)  # 1%标准差
        base_price = base_price * (1 + change)
        prices.append(base_price)
    
    # 构建OHLCV数据
    data = []
    for i, price in enumerate(prices):
        volatility = np.random.uniform(0.005, 0.02)  # 日内波动
        
        # 生成开高低收
        if i == 0:
            open_price = price
        else:
            open_price = data[i-1]['close']  # 连续性
        
        high_price = open_price * (1 + volatility * np.random.uniform(0, 1))
        low_price = open_price * (1 - volatility * np.random.uniform(0, 1))
        close_price = np.random.uniform(low_price, high_price)
        
        data.append({
            'timestamp': int(times[i].timestamp()),  # Unix时间戳(秒)
            'datetime': times[i],
            'open': round(open_price, 8),     # FMZ精度：8位小数
            'high': round(high_price, 8),
            'low': round(low_price, 8),
            'close': round(close_price, 8),
            'volume': round(np.random.uniform(100, 1000), 6)
        })
    
    return pd.DataFrame(data)

def calculate_technical_indicators(df):
    """计算技术指标 - 与FMZ算法保持一致"""
    
    # SMA14 - 简单移动平均
    df['sma_14'] = df['close'].rolling(window=14, min_periods=14).mean()
    
    # EMA14 - 指数移动平均 (使用传统算法)
    # 注意: 可能与pandas默认算法略有不同
    alpha = 2.0 / (14 + 1)  # 标准EMA算法
    df['ema_14'] = df['close'].ewm(alpha=alpha, adjust=False).mean()
    
    # RSI14 - 相对强弱指标
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))
    
    return df

def fmz_style_backtest(df):
    """FMZ风格回测 - 完全模拟FMZ执行逻辑"""
    
    # 初始参数
    initial_balance = 100000.0
    balance = initial_balance
    position = 0.0
    entry_price = 0.0
    fee_rate = 0.001  # 0.1%手续费
    
    trades = []
    
    # 从第30根K线开始（确保指标计算完整）
    for i in range(30, len(df) - 1):
        current = df.iloc[i]
        next_candle = df.iloc[i + 1]
        
        # 下一根K线开盘价成交（FMZ标准做法）
        execution_price = next_candle['open']
        current_rsi = current['rsi_14']
        
        # 买入信号：RSI < 30 且无持仓
        if current_rsi < 30 and position == 0:
            # 计算买入数量（使用90%资金）
            available_funds = balance * 0.9
            quantity = available_funds / execution_price
            quantity = round(quantity, 8)  # 精度限制
            
            cost = quantity * execution_price
            fee = cost * fee_rate
            total_cost = cost + fee
            
            if balance >= total_cost:
                balance -= total_cost
                position = quantity
                entry_price = execution_price
                
                trade_record = {
                    'timestamp': next_candle['timestamp'],
                    'datetime': next_candle['datetime'],
                    'side': 'buy',
                    'price': execution_price,
                    'quantity': quantity,
                    'fee': fee,
                    'rsi': current_rsi,
                    'balance_after': balance
                }
                trades.append(trade_record)
                
                print(f"买入: {next_candle['datetime']} "
                      f"价格:{execution_price:.8f} 数量:{quantity:.8f} "
                      f"手续费:{fee:.4f} RSI:{current_rsi:.2f}")
        
        # 卖出信号：RSI > 70 且有持仓
        elif current_rsi > 70 and position > 0:
            revenue = position * execution_price
            fee = revenue * fee_rate
            net_revenue = revenue - fee
            
            balance += net_revenue
            
            # 计算这笔交易盈亏
            pnl = (execution_price - entry_price) * position - trades[-1]['fee'] - fee
            
            trade_record = {
                'timestamp': next_candle['timestamp'],
                'datetime': next_candle['datetime'],
                'side': 'sell',
                'price': execution_price,
                'quantity': position,
                'fee': fee,
                'rsi': current_rsi,
                'pnl': pnl,
                'balance_after': balance
            }
            trades.append(trade_record)
            
            print(f"卖出: {next_candle['datetime']} "
                  f"价格:{execution_price:.8f} 数量:{position:.8f} "
                  f"手续费:{fee:.4f} RSI:{current_rsi:.2f} 盈亏:{pnl:.4f}")
            
            position = 0
            entry_price = 0
    
    # 强制平仓
    if position > 0:
        final_price = df['close'].iloc[-1]
        revenue = position * final_price
        fee = revenue * fee_rate
        balance += (revenue - fee)
        
        final_pnl = (final_price - entry_price) * position - fee
        print(f"强制平仓: 价格:{final_price:.8f} 数量:{position:.8f} 盈亏:{final_pnl:.4f}")
        position = 0
    
    return trades, balance

def analyze_results(trades, final_balance, initial_balance=100000):
    """分析回测结果"""
    
    total_pnl = final_balance - initial_balance
    return_rate = (final_balance / initial_balance - 1) * 100
    
    # 交易统计
    total_trades = len(trades)
    total_fees = sum(trade.get('fee', 0) for trade in trades)
    
    # 盈亏统计
    sell_trades = [t for t in trades if t['side'] == 'sell' and 'pnl' in t]
    win_trades = [t for t in sell_trades if t['pnl'] > 0]
    loss_trades = [t for t in sell_trades if t['pnl'] < 0]
    
    win_count = len(win_trades)
    loss_count = len(loss_trades)
    win_rate = (win_count / (win_count + loss_count)) * 100 if (win_count + loss_count) > 0 else 0
    
    return {
        'initial_balance': initial_balance,
        'final_balance': final_balance,
        'total_pnl': total_pnl,
        'return_rate': return_rate,
        'total_trades': total_trades,
        'win_count': win_count,
        'loss_count': loss_count,
        'win_rate': win_rate,
        'total_fees': total_fees
    }

def main():
    print("🚀 开始Python回测...")
    
    # 1. 生成测试数据
    df = create_sample_data()
    print(f"✅ 生成数据: {len(df)}根K线")
    print(f"   起始时间: {df['datetime'].iloc[0]}")
    print(f"   结束时间: {df['datetime'].iloc[-1]}")
    
    # 2. 计算技术指标
    df = calculate_technical_indicators(df)
    print("✅ 计算技术指标完成")
    
    # 3. 输出前几个指标值供对比
    print("\n=== 技术指标对比数据 ===")
    for i in range(20, min(25, len(df))):
        row = df.iloc[i]
        if not pd.isna(row['sma_14']):
            print(f"时间: {row['datetime']}")
            print(f"收盘价: {row['close']:.8f}")
            print(f"SMA14: {row['sma_14']:.8f}")
            print(f"EMA14: {row['ema_14']:.8f}")
            print(f"RSI14: {row['rsi_14']:.4f}")
            print("---")
    
    # 4. 执行回测
    print("\n=== 开始交易 ===")
    trades, final_balance = fmz_style_backtest(df)
    
    # 5. 分析结果
    results = analyze_results(trades, final_balance)
    
    print("\n=== 回测结果 ===")
    print(f"初始资金: {results['initial_balance']:.4f}")
    print(f"最终余额: {results['final_balance']:.4f}")
    print(f"总收益: {results['total_pnl']:.4f}")
    print(f"收益率: {results['return_rate']:.2f}%")
    print(f"总交易次数: {results['total_trades']}")
    print(f"盈利交易: {results['win_count']}")
    print(f"亏损交易: {results['loss_count']}")
    if results['win_count'] + results['loss_count'] > 0:
        print(f"胜率: {results['win_rate']:.2f}%")
    print(f"总手续费: {results['total_fees']:.4f}")
    
    print("\n=== 详细交易记录 ===")
    for trade in trades:
        log_msg = f"{trade['datetime']} {trade['side']} "
        log_msg += f"价格:{trade['price']:.8f} 数量:{trade['quantity']:.8f} "
        log_msg += f"手续费:{trade['fee']:.8f} RSI:{trade['rsi']:.2f}"
        
        if 'pnl' in trade:
            log_msg += f" 盈亏:{trade['pnl']:.4f}"
        
        print(log_msg)
    
    # 6. 输出对比验证数据
    print("\n=== 对比验证数据 ===")
    print(f"数据起始: {df['datetime'].iloc[0]}")
    print(f"数据结束: {df['datetime'].iloc[-1]}")
    print(f"数据点数: {len(df)}")
    print("手续费率: 0.1%")
    print("订单执行: 下一K线开盘价")
    print("RSI周期: 14")
    print("买入阈值: RSI < 30")
    print("卖出阈值: RSI > 70")
    
    # 输出首末K线数据
    first = df.iloc[0]
    last = df.iloc[-1]
    print(f"首根K线: 时间:{first['datetime']} 开盘:{first['open']:.8f} 收盘:{first['close']:.8f}")
    print(f"末根K线: 时间:{last['datetime']} 开盘:{last['open']:.8f} 收盘:{last['close']:.8f}")
    
    # 保存详细结果
    results_detail = {
        'strategy_params': {
            'symbol': 'BTCUSDT',
            'timeframe': '1H',
            'rsi_period': 14,
            'buy_threshold': 30,
            'sell_threshold': 70,
            'fee_rate': 0.001,
            'execution_method': 'next_open'
        },
        'results': results,
        'trades': trades
    }
    
    # 保存结果用于对比
    import json
    with open('python_backtest_results.json', 'w', encoding='utf-8') as f:
        json.dump(results_detail, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"\n💾 详细结果已保存: python_backtest_results.json")
    
    print(f"\n📋 FMZ平台对比清单:")
    print(f"   ✅ 在FMZ平台运行相同策略")
    print(f"   ✅ 对比技术指标数值")
    print(f"   ✅ 对比交易信号时机")
    print(f"   ✅ 对比最终收益结果")
    print(f"   ✅ 检查差异并调整算法")

if __name__ == "__main__":
    main()
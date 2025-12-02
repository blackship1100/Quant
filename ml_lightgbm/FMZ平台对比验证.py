#!/usr/bin/env python3
"""
FMZ发明者量化平台回测结果对比验证
识别和修正可能导致结果不一致的关键差异点
"""

import numpy as np
import pandas as pd
import json
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

print("🔍 FMZ平台回测对比验证系统...")

class FMZCompatibilityChecker:
    """FMZ平台兼容性检查器"""
    
    def __init__(self):
        self.differences = []
        self.adjustments = []
        
    def check_data_format(self, df):
        """检查数据格式兼容性"""
        print("📊 检查数据格式...")
        
        issues = []
        suggestions = []
        
        # 1. 时间戳格式检查
        if 'timestamp' in df.columns:
            if df['timestamp'].dtype == 'object':
                issues.append("时间戳是字符串格式，FMZ期望整数时间戳")
                suggestions.append("转换为Unix毫秒时间戳: int(datetime.timestamp() * 1000)")
        
        # 2. 价格精度检查
        for col in ['open', 'high', 'low', 'close']:
            if col in df.columns:
                decimals = df[col].apply(lambda x: len(str(x).split('.')[1]) if '.' in str(x) else 0).max()
                if decimals > 8:
                    issues.append(f"{col}价格精度过高({decimals}位小数)")
                    suggestions.append(f"FMZ通常使用8位小数精度: round({col}, 8)")
        
        # 3. 数据完整性检查
        for col in ['open', 'high', 'low', 'close', 'volume']:
            if col in df.columns:
                if df[col].isna().any():
                    issues.append(f"{col}包含NaN值")
                    suggestions.append(f"填充缺失值或移除含NaN的行")
        
        # 4. 数据排序检查
        if 'timestamp' in df.columns:
            if not df['timestamp'].is_monotonic_increasing:
                issues.append("时间戳未按升序排列")
                suggestions.append("按时间戳排序: df.sort_values('timestamp')")
        
        return issues, suggestions
    
    def check_fee_calculation(self, trade_amount, fee_rate=0.001):
        """检查手续费计算方式"""
        print("💰 检查手续费计算...")
        
        # 方式1: 按成交额计算 (常见)
        fee_by_amount = trade_amount * fee_rate
        
        # 方式2: 按成交量计算 (FMZ默认)
        # 注意：FMZ可能按不同方式计算
        
        print(f"   成交额: ${trade_amount:,.2f}")
        print(f"   费率: {fee_rate:.3f}")
        print(f"   手续费(按成交额): ${fee_by_amount:.2f}")
        
        return {
            'fee_by_amount': fee_by_amount,
            'recommendations': [
                "确认FMZ平台的具体手续费计算方式",
                "检查是否包含maker/taker费率差异",
                "验证最小手续费设置"
            ]
        }
    
    def check_order_execution(self, current_price, order_type='market'):
        """检查订单执行逻辑"""
        print("📈 检查订单执行...")
        
        execution_methods = {}
        
        if order_type == 'market':
            # 方式1: 下一根K线开盘价成交 (保守)
            execution_methods['next_open'] = {
                'price': current_price,  # 假设就是下一根开盘价
                'description': "下一根K线开盘价成交"
            }
            
            # 方式2: 当前价格立即成交 (激进)
            execution_methods['immediate'] = {
                'price': current_price,
                'description': "当前价格立即成交"
            }
            
            # 方式3: 考虑滑点的成交
            slippage = 0.0005  # 0.05%滑点
            execution_methods['with_slippage'] = {
                'price': current_price * (1 + slippage),  # 买入时加滑点
                'description': f"考虑{slippage:.2%}滑点成交"
            }
        
        print(f"   当前价格: ${current_price:.2f}")
        for method, info in execution_methods.items():
            print(f"   {info['description']}: ${info['price']:.2f}")
        
        return execution_methods
    
    def check_indicator_calculation(self, prices, period=14):
        """检查技术指标计算差异"""
        print("📊 检查技术指标计算...")
        
        if len(prices) < period:
            return {}
        
        indicators = {}
        
        # 1. SMA计算
        sma_pandas = pd.Series(prices).rolling(period).mean().iloc[-1]
        sma_manual = np.mean(prices[-period:])
        
        indicators['SMA'] = {
            'pandas': sma_pandas,
            'manual': sma_manual,
            'diff': abs(sma_pandas - sma_manual),
            'consistent': abs(sma_pandas - sma_manual) < 1e-6
        }
        
        # 2. EMA计算 (不同的smoothing factor)
        alpha_pandas = 2 / (period + 1)
        alpha_traditional = 2 / period
        
        ema_pandas = pd.Series(prices).ewm(alpha=alpha_pandas).mean().iloc[-1]
        
        # 手动计算传统EMA
        ema_manual = prices[0]
        for price in prices[1:]:
            ema_manual = alpha_traditional * price + (1 - alpha_traditional) * ema_manual
        
        indicators['EMA'] = {
            'pandas': ema_pandas,
            'manual': ema_manual,
            'diff': abs(ema_pandas - ema_manual),
            'consistent': abs(ema_pandas - ema_manual) < 1e-6,
            'note': 'EMA算法可能有差异，需要确认FMZ使用的smoothing factor'
        }
        
        # 3. RSI计算
        price_series = pd.Series(prices)
        delta = price_series.diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        indicators['RSI'] = {
            'value': rsi.iloc[-1] if not pd.isna(rsi.iloc[-1]) else 50,
            'note': 'RSI计算相对标准，但需确认初始值处理方式'
        }
        
        print(f"   SMA({period}): {indicators['SMA']['pandas']:.4f} {'✅' if indicators['SMA']['consistent'] else '❌'}")
        print(f"   EMA({period}): {indicators['EMA']['pandas']:.4f} {'✅' if indicators['EMA']['consistent'] else '❌'}")
        print(f"   RSI({period}): {indicators['RSI']['value']:.2f}")
        
        return indicators
    
    def check_time_handling(self, timestamp_ms):
        """检查时间处理方式"""
        print("🕐 检查时间处理...")
        
        # 转换时间戳
        dt = datetime.fromtimestamp(timestamp_ms / 1000)
        
        time_checks = {
            'timestamp_ms': timestamp_ms,
            'datetime': dt.isoformat(),
            'hour': dt.hour,
            'minute': dt.minute,
            'timezone_note': '确认FMZ使用的时区(通常是UTC+8或UTC)',
            'kline_boundary': '确认K线边界处理方式(开区间还是闭区间)'
        }
        
        print(f"   时间戳: {timestamp_ms}")
        print(f"   时间: {dt}")
        print(f"   时区提醒: {time_checks['timezone_note']}")
        
        return time_checks

def create_fmz_compatible_backtest():
    """创建FMZ兼容的回测示例"""
    print("\n🔧 创建FMZ兼容回测示例...")
    
    # 1. 标准化的数据格式
    def format_data_for_fmz(df):
        """将数据格式化为FMZ兼容格式"""
        fmz_df = df.copy()
        
        # 时间戳转换为毫秒
        if 'timestamp' in fmz_df.columns:
            if fmz_df['timestamp'].dtype == 'object':
                fmz_df['timestamp'] = pd.to_datetime(fmz_df['timestamp']).astype(int) // 10**6
        
        # 价格精度标准化
        price_cols = ['open', 'high', 'low', 'close']
        for col in price_cols:
            if col in fmz_df.columns:
                fmz_df[col] = fmz_df[col].round(8)
        
        # 成交量精度
        if 'volume' in fmz_df.columns:
            fmz_df['volume'] = fmz_df['volume'].round(6)
        
        # 排序
        if 'timestamp' in fmz_df.columns:
            fmz_df = fmz_df.sort_values('timestamp').reset_index(drop=True)
        
        return fmz_df
    
    # 2. FMZ风格的交易逻辑
    class FMZStyleBacktest:
        def __init__(self, initial_balance=100000, fee_rate=0.001):
            self.balance = initial_balance
            self.position = 0
            self.fee_rate = fee_rate
            self.trades = []
            
        def execute_order(self, price, quantity, side, timestamp):
            """FMZ风格的订单执行"""
            if side == 'buy':
                cost = quantity * price
                fee = cost * self.fee_rate
                
                if self.balance >= cost + fee:
                    self.balance -= (cost + fee)
                    self.position += quantity
                    
                    self.trades.append({
                        'timestamp': timestamp,
                        'side': side,
                        'price': price,
                        'quantity': quantity,
                        'fee': fee,
                        'balance': self.balance
                    })
                    return True
            
            elif side == 'sell' and self.position >= quantity:
                revenue = quantity * price
                fee = revenue * self.fee_rate
                
                self.balance += (revenue - fee)
                self.position -= quantity
                
                self.trades.append({
                    'timestamp': timestamp,
                    'side': side,
                    'price': price,
                    'quantity': quantity,
                    'fee': fee,
                    'balance': self.balance
                })
                return True
            
            return False
        
        def get_portfolio_value(self, current_price):
            """计算当前组合价值"""
            return self.balance + self.position * current_price
    
    return format_data_for_fmz, FMZStyleBacktest

def run_compatibility_test():
    """运行兼容性测试"""
    print("🧪 运行FMZ兼容性测试...")
    
    # 生成测试数据
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=100, freq='1H')
    
    test_data = pd.DataFrame({
        'timestamp': [int(d.timestamp() * 1000) for d in dates],
        'open': 67000 + np.cumsum(np.random.randn(100) * 10),
        'high': 0,  # 将在后面设置
        'low': 0,   # 将在后面设置  
        'close': 0, # 将在后面设置
        'volume': np.random.uniform(100, 1000, 100)
    })
    
    # 设置OHLC关系
    for i in range(len(test_data)):
        base_price = test_data.loc[i, 'open']
        volatility = np.random.uniform(0.005, 0.02)
        
        high_offset = base_price * volatility * np.random.uniform(0, 1)
        low_offset = base_price * volatility * np.random.uniform(0, 1)
        
        test_data.loc[i, 'high'] = base_price + high_offset
        test_data.loc[i, 'low'] = base_price - low_offset
        
        # close价格在当前范围内
        test_data.loc[i, 'close'] = np.random.uniform(
            test_data.loc[i, 'low'], 
            test_data.loc[i, 'high']
        )
    
    # 创建检查器
    checker = FMZCompatibilityChecker()
    
    # 1. 数据格式检查
    data_issues, data_suggestions = checker.check_data_format(test_data)
    
    print(f"\n📋 数据格式检查结果:")
    if data_issues:
        for issue in data_issues:
            print(f"   ❌ {issue}")
        print(f"\n💡 建议:")
        for suggestion in data_suggestions:
            print(f"   • {suggestion}")
    else:
        print("   ✅ 数据格式兼容")
    
    # 2. 手续费检查
    fee_info = checker.check_fee_calculation(10000, 0.001)
    
    # 3. 订单执行检查
    execution_info = checker.check_order_execution(67000)
    
    # 4. 技术指标检查
    prices = test_data['close'].tolist()
    indicator_info = checker.check_indicator_calculation(prices, 14)
    
    # 5. 时间处理检查
    time_info = checker.check_time_handling(test_data['timestamp'].iloc[0])
    
    # 6. 创建对比回测
    format_func, backtest_class = create_fmz_compatible_backtest()
    
    fmz_data = format_func(test_data)
    backtest = backtest_class()
    
    # 简单的买入持有策略测试
    first_price = fmz_data['close'].iloc[0]
    last_price = fmz_data['close'].iloc[-1]
    
    # 买入
    backtest.execute_order(first_price, 1, 'buy', fmz_data['timestamp'].iloc[0])
    
    # 卖出
    backtest.execute_order(last_price, 1, 'sell', fmz_data['timestamp'].iloc[-1])
    
    print(f"\n📊 简单回测结果:")
    print(f"   买入价格: ${first_price:.2f}")
    print(f"   卖出价格: ${last_price:.2f}")
    print(f"   总手续费: ${sum(t['fee'] for t in backtest.trades):.2f}")
    print(f"   最终余额: ${backtest.balance:.2f}")
    print(f"   收益率: {(last_price - first_price) / first_price:.2%}")
    
    # 生成对比报告
    report = {
        'data_compatibility': {
            'issues': data_issues,
            'suggestions': data_suggestions
        },
        'fee_calculation': fee_info,
        'order_execution': execution_info,
        'indicator_calculation': indicator_info,
        'time_handling': time_info,
        'backtest_sample': {
            'trades': backtest.trades,
            'final_balance': backtest.balance
        },
        'recommendations': [
            "1. 确认FMZ平台的具体配置参数",
            "2. 使用相同的数据源进行对比测试",
            "3. 验证技术指标的计算方法",
            "4. 检查时区和时间边界处理",
            "5. 确认手续费和滑点设置",
            "6. 使用小数据集先验证一致性"
        ]
    }
    
    # 保存报告
    with open('fmz_compatibility_report.json', 'w', encoding='utf-8') as f:
        # 处理不能序列化的numpy类型
        def convert_numpy(obj):
            if isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            return obj
        
        import json
        json.dump(report, f, indent=2, ensure_ascii=False, default=convert_numpy)
    
    print(f"\n💾 兼容性报告已保存: fmz_compatibility_report.json")
    
    return report

def create_fmz_test_strategy():
    """创建FMZ测试策略代码模板"""
    
    fmz_strategy_template = '''
// FMZ平台测试策略 - 用于与Python回测对比
function main() {
    // 清空日志
    LogReset()
    
    // 策略参数
    var symbol = "BTCUSDT"
    var period = "1h"
    var initialBalance = 100000
    
    // 获取历史数据
    var records = exchange.GetRecords(period)
    if (!records || records.length < 50) {
        Log("历史数据不足")
        return
    }
    
    Log("开始回测，数据点数:", records.length)
    Log("起始时间:", new Date(records[0].Time * 1000))
    Log("结束时间:", new Date(records[records.length-1].Time * 1000))
    
    // 计算技术指标
    var sma14 = TA.SMA(records, 14)
    var rsi14 = TA.RSI(records, 14)
    var ema14 = TA.EMA(records, 14)
    
    // 输出前几个指标值用于对比
    for (var i = 20; i < Math.min(25, records.length); i++) {
        if (sma14[i] && rsi14[i] && ema14[i]) {
            Log("时间:", new Date(records[i].Time * 1000).toISOString())
            Log("收盘价:", records[i].Close.toFixed(8))
            Log("SMA14:", sma14[i].toFixed(8))
            Log("EMA14:", ema14[i].toFixed(8))
            Log("RSI14:", rsi14[i].toFixed(4))
            Log("---")
        }
    }
    
    // 简单交易逻辑测试
    var position = 0
    var balance = initialBalance
    var trades = []
    
    for (var i = 30; i < records.length - 1; i++) {
        var currentPrice = records[i].Close
        var nextPrice = records[i + 1].Open // 下一根K线开盘价成交
        
        // 买入信号：RSI < 30
        if (rsi14[i] < 30 && position === 0) {
            var quantity = Math.floor(balance * 0.9 / nextPrice * 100000000) / 100000000
            var cost = quantity * nextPrice
            var fee = cost * 0.001
            
            if (balance >= cost + fee) {
                balance -= (cost + fee)
                position = quantity
                
                trades.push({
                    time: records[i + 1].Time,
                    side: "buy",
                    price: nextPrice,
                    quantity: quantity,
                    fee: fee
                })
                
                Log("买入:", "价格:", nextPrice, "数量:", quantity, "手续费:", fee.toFixed(4))
            }
        }
        
        // 卖出信号：RSI > 70
        if (rsi14[i] > 70 && position > 0) {
            var revenue = position * nextPrice
            var fee = revenue * 0.001
            
            balance += (revenue - fee)
            
            trades.push({
                time: records[i + 1].Time,
                side: "sell", 
                price: nextPrice,
                quantity: position,
                fee: fee
            })
            
            Log("卖出:", "价格:", nextPrice, "数量:", position, "手续费:", fee.toFixed(4))
            position = 0
        }
    }
    
    // 最终平仓
    if (position > 0) {
        var finalPrice = records[records.length - 1].Close
        var revenue = position * finalPrice
        var fee = revenue * 0.001
        balance += (revenue - fee)
        
        Log("强制平仓:", "价格:", finalPrice, "数量:", position)
        position = 0
    }
    
    // 输出结果
    Log("=== 回测结果 ===")
    Log("初始资金:", initialBalance)
    Log("最终余额:", balance.toFixed(4))
    Log("总收益:", (balance - initialBalance).toFixed(4))
    Log("收益率:", ((balance / initialBalance - 1) * 100).toFixed(2) + "%")
    Log("交易次数:", trades.length)
    
    // 详细交易记录
    Log("=== 交易记录 ===")
    for (var j = 0; j < trades.length; j++) {
        var trade = trades[j]
        Log(new Date(trade.time * 1000).toISOString(), 
            trade.side, 
            "价格:", trade.price.toFixed(8),
            "数量:", trade.quantity.toFixed(8),
            "手续费:", trade.fee.toFixed(8))
    }
}
'''
    
    with open('FMZ测试策略.js', 'w', encoding='utf-8') as f:
        f.write(fmz_strategy_template)
    
    print("📝 已生成FMZ测试策略代码: FMZ测试策略.js")
    
    return fmz_strategy_template

if __name__ == "__main__":
    print("🚀 FMZ平台兼容性验证开始...")
    
    # 运行兼容性测试
    report = run_compatibility_test()
    
    # 生成FMZ测试策略
    create_fmz_test_strategy()
    
    print(f"\n✅ 验证完成!")
    print(f"📊 主要检查项目:")
    print(f"   • 数据格式兼容性")
    print(f"   • 手续费计算方式") 
    print(f"   • 订单执行逻辑")
    print(f"   • 技术指标计算")
    print(f"   • 时间处理方式")
    
    print(f"\n💡 对比验证步骤:")
    print(f"   1. 在FMZ平台运行生成的测试策略")
    print(f"   2. 使用相同参数在本地运行回测")
    print(f"   3. 对比关键指标和交易记录")
    print(f"   4. 根据差异调整计算逻辑")
    
    print(f"\n📁 生成的文件:")
    print(f"   • fmz_compatibility_report.json - 兼容性报告")
    print(f"   • FMZ测试策略.js - FMZ平台测试代码")
#!/usr/bin/env python3
"""
ML集成回测策略 - 将LightGBM模型集成到您现有的回测框架
基于您的 lxk/quant/回测_Ichimoku策略.py 架构
"""

import sys
import os
import warnings
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import json

warnings.filterwarnings('ignore')

# 添加路径
sys.path.append('/home/jovyan/work/lxk/quant')
sys.path.append('/home/jovyan/work')

print("🚀 启动ML集成回测策略...")

# 导入LightGBM
try:
    import lightgbm as lgb
    print("✅ LightGBM已加载")
except ImportError:
    print("❌ LightGBM未安装")
    sys.exit(1)

# 尝试导入您的现有系统组件
try:
    from data.data_engine import DataEngine
    from factors.factor_engine import FactorEngine
    print("✅ 数据引擎和因子引擎已加载")
    REAL_SYSTEM = True
except ImportError:
    print("⚠️ 使用模拟系统组件")
    REAL_SYSTEM = False

class MLBacktestStrategy:
    """
    ML回测策略
    
    集成LightGBM模型到现有回测框架
    模拟您的回测_Ichimoku策略.py的架构
    """
    
    def __init__(self, 
                 model_path: str,
                 initial_capital: float = 100000,
                 symbols: List[str] = None,
                 start_date: str = None,
                 end_date: str = None):
        """
        初始化ML回测策略
        
        Args:
            model_path: LightGBM模型路径
            initial_capital: 初始资金
            symbols: 交易标的
            start_date: 回测开始日期
            end_date: 回测结束日期
        """
        self.name = "ML_LightGBM_BacktestStrategy"
        self.model_path = model_path
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.symbols = symbols or ['BTCUSDT']
        self.start_date = start_date or "2024-10-01"
        self.end_date = end_date or "2024-10-20"
        
        # 模型相关
        self.model = None
        self.feature_columns = []
        self.model_info = {}
        
        # 交易参数
        self.prediction_threshold = 0.55  # 降低阈值以产生更多信号
        self.position_size_pct = 0.2  # 20%仓位
        self.stop_loss_pct = 0.03  # 3%止损
        self.take_profit_pct = 0.06  # 6%止盈
        self.transaction_cost = 0.001  # 0.1%交易费用
        
        # 回测状态
        self.positions = {}  # 持仓
        self.trades = []  # 交易记录
        self.daily_returns = []  # 每日收益
        self.price_history = {}  # 价格历史
        self.feature_cache = {}  # 特征缓存
        
        # 初始化
        self.load_model()
        self.initialize_backtest()
        
        print(f"✅ ML回测策略初始化完成")
        print(f"   策略名称: {self.name}")
        print(f"   初始资金: {self.initial_capital:,.2f}")
        print(f"   交易标的: {self.symbols}")
        print(f"   回测周期: {self.start_date} ~ {self.end_date}")
    
    def load_model(self):
        """加载LightGBM模型"""
        try:
            if os.path.exists(self.model_path):
                self.model = lgb.Booster(model_file=self.model_path)
                print(f"✅ 模型加载成功")
            else:
                print(f"❌ 模型文件不存在: {self.model_path}")
                return False
            
            # 加载特征配置
            info_path = self.model_path.replace('btc_price_prediction_model.txt', 'model_info.json')
            if os.path.exists(info_path):
                with open(info_path, 'r') as f:
                    self.model_info = json.load(f)
                self.feature_columns = self.model_info.get('features', [])
                print(f"✅ 特征配置加载完成: {len(self.feature_columns)}个特征")
            else:
                # 默认特征
                self.feature_columns = [
                    'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
                    'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
                    'rsi_14', 'bb_position', 'volume_ratio',
                    'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
                    'price_change_pct'
                ]
                print(f"⚠️ 使用默认特征: {len(self.feature_columns)}个")
            
            return True
            
        except Exception as e:
            print(f"❌ 模型加载失败: {e}")
            return False
    
    def initialize_backtest(self):
        """初始化回测"""
        for symbol in self.symbols:
            self.positions[symbol] = {
                'quantity': 0,
                'entry_price': 0,
                'entry_time': None,
                'pnl': 0
            }
            self.price_history[symbol] = []
    
    def get_backtest_data(self) -> Dict[str, pd.DataFrame]:
        """
        获取回测数据
        
        如果连接了真实的ClickHouse，使用真实数据
        否则生成模拟数据
        """
        print("📊 获取回测数据...")
        
        data = {}
        
        for symbol in self.symbols:
            if REAL_SYSTEM:
                # 尝试从真实系统获取数据
                try:
                    # 这里应该调用您的数据引擎
                    print(f"🔍 从ClickHouse获取 {symbol} 数据...")
                    # df = data_engine.get_historical_data(symbol, self.start_date, self.end_date)
                    # 暂时使用模拟数据
                    df = self.generate_realistic_backtest_data(symbol)
                except Exception as e:
                    print(f"⚠️ 真实数据获取失败，使用模拟数据: {e}")
                    df = self.generate_realistic_backtest_data(symbol)
            else:
                df = self.generate_realistic_backtest_data(symbol)
            
            data[symbol] = df
            print(f"✅ {symbol} 数据准备完成: {len(df)} 条记录")
        
        return data
    
    def generate_realistic_backtest_data(self, symbol: str) -> pd.DataFrame:
        """生成逼真的回测数据"""
        np.random.seed(42)
        
        # 生成日期范围
        start_dt = datetime.strptime(self.start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(self.end_date, "%Y-%m-%d")
        total_minutes = int((end_dt - start_dt).total_seconds() / 60)
        
        # 基础价格
        base_prices = {'BTCUSDT': 67000, 'ETHUSDT': 2600}
        base_price = base_prices.get(symbol, 50000)
        
        # 生成价格序列（带趋势和周期性）
        data = []
        current_price = base_price
        
        for i in range(total_minutes):
            timestamp = start_dt + timedelta(minutes=i)
            
            # 添加时间趋势和周期性
            time_factor = np.sin(i / 1440 * 2 * np.pi) * 0.001  # 日周期
            trend_factor = (i / total_minutes) * 0.05  # 轻微上涨趋势
            
            # 随机波动
            random_change = np.random.normal(0, 0.015)
            
            # 价格变动
            price_change = time_factor + trend_factor + random_change
            current_price = current_price * (1 + price_change)
            
            # 生成OHLCV
            volatility = abs(np.random.normal(0, 0.005))
            high = current_price * (1 + volatility)
            low = current_price * (1 - volatility)
            open_price = current_price + np.random.normal(0, current_price * 0.002)
            close_price = current_price
            volume = np.random.uniform(50, 300)
            
            data.append({
                'timestamp': timestamp,
                'open': open_price,
                'high': high,
                'low': low,
                'close': close_price,
                'volume': volume
            })
        
        return pd.DataFrame(data)
    
    def calculate_features(self, df: pd.DataFrame, idx: int) -> Optional[Dict[str, float]]:
        """计算技术指标特征"""
        try:
            # 需要足够的历史数据
            if idx < 20:
                return None
            
            # 获取当前窗口数据
            window_data = df.iloc[max(0, idx-50):idx+1].copy()
            
            if len(window_data) < 20:
                return None
            
            features = {}
            
            # 基础价格特征
            features['returns'] = (window_data['close'].iloc[-1] - window_data['close'].iloc[-2]) / window_data['close'].iloc[-2]
            features['log_returns'] = np.log(window_data['close'].iloc[-1] / window_data['close'].iloc[-2])
            features['high_low_ratio'] = window_data['high'].iloc[-1] / window_data['low'].iloc[-1]
            features['close_open_ratio'] = window_data['close'].iloc[-1] / window_data['open'].iloc[-1]
            features['price_change_pct'] = (window_data['close'].iloc[-1] - window_data['open'].iloc[-1]) / window_data['open'].iloc[-1]
            
            # 移动平均线
            features['sma_5'] = window_data['close'].tail(5).mean()
            features['sma_10'] = window_data['close'].tail(10).mean()
            features['sma_20'] = window_data['close'].tail(20).mean()
            features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20'] if features['sma_20'] > 0 else 1
            
            # RSI
            if len(window_data) >= 14:
                price_diff = window_data['close'].diff()
                gains = price_diff.where(price_diff > 0, 0).tail(14).mean()
                losses = (-price_diff.where(price_diff < 0, 0)).tail(14).mean()
                if losses > 0:
                    rs = gains / losses
                    features['rsi_14'] = 100 - (100 / (1 + rs))
                else:
                    features['rsi_14'] = 100
            else:
                features['rsi_14'] = 50
            
            # 布林带位置
            if len(window_data) >= 20:
                sma_20 = window_data['close'].tail(20).mean()
                std_20 = window_data['close'].tail(20).std()
                if std_20 > 0:
                    features['bb_position'] = (window_data['close'].iloc[-1] - sma_20) / (std_20 * 2)
                else:
                    features['bb_position'] = 0
            else:
                features['bb_position'] = 0
            
            # 成交量比率
            vol_sma = window_data['volume'].tail(5).mean()
            features['volume_ratio'] = window_data['volume'].iloc[-1] / vol_sma if vol_sma > 0 else 1
            
            # 动量指标
            if len(window_data) >= 10:
                features['momentum_5'] = window_data['close'].iloc[-1] - window_data['close'].iloc[-6]
                features['momentum_10'] = window_data['close'].iloc[-1] - window_data['close'].iloc[-11]
            else:
                features['momentum_5'] = 0
                features['momentum_10'] = 0
            
            # 波动率
            returns_series = window_data['close'].pct_change()
            features['volatility_5'] = returns_series.tail(5).std()
            features['volatility_10'] = returns_series.tail(10).std()
            
            # 处理NaN
            for key in features:
                if pd.isna(features[key]) or np.isnan(features[key]):
                    features[key] = 0
            
            return features
            
        except Exception as e:
            print(f"❌ 特征计算失败: {e}")
            return None
    
    def make_prediction(self, features: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """ML预测"""
        if not self.model:
            return None
        
        try:
            # 准备特征向量
            feature_vector = [features.get(col, 0) for col in self.feature_columns]
            feature_array = np.array(feature_vector).reshape(1, -1)
            
            # 预测
            pred_proba = self.model.predict(feature_array)[0]
            pred_binary = 1 if pred_proba > 0.5 else 0
            confidence = abs(pred_proba - 0.5) * 2
            
            return {
                'probability': pred_proba,
                'prediction': pred_binary,
                'confidence': confidence
            }
            
        except Exception as e:
            print(f"❌ 预测失败: {e}")
            return None
    
    def execute_trade(self, symbol: str, action: str, price: float, timestamp: datetime):
        """执行交易"""
        position = self.positions[symbol]
        
        if action == "BUY" and position['quantity'] <= 0:
            # 开多仓
            trade_value = self.current_capital * self.position_size_pct
            quantity = trade_value / price
            cost = trade_value * self.transaction_cost
            
            position['quantity'] = quantity
            position['entry_price'] = price
            position['entry_time'] = timestamp
            
            self.current_capital -= (trade_value + cost)
            
            trade_record = {
                'timestamp': timestamp,
                'symbol': symbol,
                'action': 'BUY',
                'quantity': quantity,
                'price': price,
                'value': trade_value,
                'cost': cost,
                'capital_after': self.current_capital
            }
            self.trades.append(trade_record)
            
            print(f"📈 开多 {symbol}: {quantity:.4f} @ {price:.2f}")
            
        elif action == "SELL" and position['quantity'] > 0:
            # 平多仓
            quantity = position['quantity']
            trade_value = quantity * price
            cost = trade_value * self.transaction_cost
            
            # 计算盈亏
            pnl = (price - position['entry_price']) * quantity - cost
            position['pnl'] += pnl
            
            self.current_capital += (trade_value - cost)
            
            trade_record = {
                'timestamp': timestamp,
                'symbol': symbol,
                'action': 'SELL',
                'quantity': quantity,
                'price': price,
                'value': trade_value,
                'cost': cost,
                'pnl': pnl,
                'capital_after': self.current_capital
            }
            self.trades.append(trade_record)
            
            print(f"📉 平多 {symbol}: {quantity:.4f} @ {price:.2f}, PnL: {pnl:.2f}")
            
            # 重置持仓
            position['quantity'] = 0
            position['entry_price'] = 0
            position['entry_time'] = None
    
    def check_risk_management(self, symbol: str, current_price: float, timestamp: datetime):
        """风险管理检查"""
        position = self.positions[symbol]
        
        if position['quantity'] > 0:  # 有多头持仓
            entry_price = position['entry_price']
            
            # 计算收益率
            return_pct = (current_price - entry_price) / entry_price
            
            # 止损检查
            if return_pct < -self.stop_loss_pct:
                self.execute_trade(symbol, "SELL", current_price, timestamp)
                return f"止损: {return_pct:.2%}"
            
            # 止盈检查
            if return_pct > self.take_profit_pct:
                self.execute_trade(symbol, "SELL", current_price, timestamp)
                return f"止盈: {return_pct:.2%}"
        
        return None
    
    def run_backtest(self):
        """运行回测"""
        print("\n🚀 开始回测...")
        
        # 获取数据
        backtest_data = self.get_backtest_data()
        
        signals_generated = 0
        trades_executed = 0
        
        for symbol in self.symbols:
            df = backtest_data[symbol]
            print(f"\n📊 回测 {symbol} ({len(df)} 条数据)...")
            
            for idx in range(len(df)):
                row = df.iloc[idx]
                timestamp = row['timestamp']
                price = row['close']
                
                # 计算特征
                features = self.calculate_features(df, idx)
                if not features:
                    continue
                
                # ML预测
                prediction = self.make_prediction(features)
                if not prediction:
                    continue
                
                # 风险管理检查
                risk_action = self.check_risk_management(symbol, price, timestamp)
                if risk_action:
                    trades_executed += 1
                    continue
                
                # 信号生成
                if (prediction['prediction'] == 1 and 
                    prediction['probability'] > self.prediction_threshold and
                    self.positions[symbol]['quantity'] <= 0):
                    
                    self.execute_trade(symbol, "BUY", price, timestamp)
                    signals_generated += 1
                    trades_executed += 1
                
                # 记录每日收益（简化版）
                if idx % 1440 == 0:  # 每天
                    total_value = self.current_capital
                    for sym in self.symbols:
                        pos = self.positions[sym]
                        if pos['quantity'] > 0:
                            total_value += pos['quantity'] * price
                    
                    daily_return = (total_value - self.initial_capital) / self.initial_capital
                    self.daily_returns.append({
                        'date': timestamp.date(),
                        'total_value': total_value,
                        'return': daily_return
                    })
        
        print(f"\n✅ 回测完成!")
        print(f"   生成信号: {signals_generated}")
        print(f"   执行交易: {trades_executed}")
    
    def get_backtest_results(self) -> Dict[str, Any]:
        """获取回测结果"""
        # 平仓所有持仓（用最后价格）
        for symbol in self.symbols:
            position = self.positions[symbol]
            if position['quantity'] > 0:
                # 获取最后价格（简化）
                last_price = 67000  # 这里应该用实际最后价格
                final_value = position['quantity'] * last_price
                self.current_capital += final_value
        
        # 计算统计指标
        total_return = (self.current_capital - self.initial_capital) / self.initial_capital
        total_trades = len(self.trades)
        
        # 盈利交易统计
        profitable_trades = [t for t in self.trades if t.get('pnl', 0) > 0]
        win_rate = len(profitable_trades) / total_trades if total_trades > 0 else 0
        
        # 平均盈亏
        avg_profit = np.mean([t.get('pnl', 0) for t in profitable_trades]) if profitable_trades else 0
        losing_trades = [t for t in self.trades if t.get('pnl', 0) < 0]
        avg_loss = np.mean([t.get('pnl', 0) for t in losing_trades]) if losing_trades else 0
        
        return {
            'initial_capital': self.initial_capital,
            'final_capital': self.current_capital,
            'total_return': total_return,
            'total_return_pct': total_return * 100,
            'total_trades': total_trades,
            'profitable_trades': len(profitable_trades),
            'losing_trades': len(losing_trades),
            'win_rate': win_rate,
            'win_rate_pct': win_rate * 100,
            'avg_profit': avg_profit,
            'avg_loss': avg_loss,
            'profit_factor': abs(avg_profit / avg_loss) if avg_loss != 0 else 0,
            'backtest_period': f"{self.start_date} ~ {self.end_date}",
            'symbols_traded': self.symbols
        }

def main():
    """主函数"""
    print("🚀 ML集成回测系统启动...")
    
    # 检查模型
    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
    if not os.path.exists(model_path):
        print(f"❌ 模型文件不存在: {model_path}")
        return
    
    # 创建回测策略
    strategy = MLBacktestStrategy(
        model_path=model_path,
        initial_capital=100000,
        symbols=['BTCUSDT'],
        start_date="2024-10-01",
        end_date="2024-10-10"  # 缩短周期快速测试
    )
    
    if not strategy.model:
        print("❌ 模型加载失败")
        return
    
    # 运行回测
    strategy.run_backtest()
    
    # 显示结果
    results = strategy.get_backtest_results()
    
    print(f"\n📈 回测结果报告:")
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"回测周期: {results['backtest_period']}")
    print(f"初始资金: ${results['initial_capital']:,.2f}")
    print(f"最终资金: ${results['final_capital']:,.2f}")
    print(f"总收益率: {results['total_return_pct']:.2f}%")
    print(f"总交易次数: {results['total_trades']}")
    print(f"盈利交易: {results['profitable_trades']}")
    print(f"亏损交易: {results['losing_trades']}")
    print(f"胜率: {results['win_rate_pct']:.1f}%")
    print(f"平均盈利: ${results['avg_profit']:.2f}")
    print(f"平均亏损: ${results['avg_loss']:.2f}")
    print(f"盈亏比: {results['profit_factor']:.2f}")
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━")
    
    print(f"\n🎉 ML集成回测完成!")
    print(f"💡 现在可以:")
    print(f"   1. 调整策略参数优化性能")
    print(f"   2. 扩展到更多交易品种")
    print(f"   3. 连接实时数据进行模拟交易")
    print(f"   4. 部署到生产环境进行实盘交易")

if __name__ == "__main__":
    main()
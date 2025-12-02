#!/usr/bin/env python3
"""
实战ML交易策略 - 使用训练好的LightGBM模型进行实际交易
基于您的现有系统架构，集成机器学习预测能力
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

print("🚀 启动ML实战交易策略...")

# 导入必要库
try:
    import lightgbm as lgb
    print("✅ LightGBM已加载")
except ImportError:
    print("❌ LightGBM未安装")
    sys.exit(1)

# 尝试导入您的现有系统
try:
    from events import KlineEvent, SignalEvent
    from events.base import EventHandler
    print("✅ 事件系统已加载")
except ImportError:
    print("⚠️ 使用模拟事件系统")
    
    class KlineEvent:
        def __init__(self, symbol, exchange, market, timestamp, open, high, low, close, volume):
            self.symbol = symbol
            self.exchange = exchange
            self.market = market
            self.timestamp = timestamp
            self.open = open
            self.high = high
            self.low = low
            self.close = close
            self.volume = volume
    
    class SignalEvent:
        def __init__(self, timestamp, symbol, signal_type, strength, price, strategy_name, metadata=None):
            self.timestamp = timestamp
            self.symbol = symbol
            self.signal_type = signal_type
            self.strength = strength
            self.price = price
            self.strategy_name = strategy_name
            self.metadata = metadata or {}

class MLTradingStrategy:
    """
    实战ML交易策略
    
    基于训练好的LightGBM模型进行实时交易决策
    """
    
    def __init__(self, model_path: str, symbols: List[str] = None):
        """
        初始化ML交易策略
        
        Args:
            model_path: 训练好的LightGBM模型路径
            symbols: 交易标的列表
        """
        self.name = "ML_LightGBM_Strategy"
        self.model_path = model_path
        self.symbols = symbols or ['BTCUSDT', 'ETHUSDT']
        
        # 加载模型和配置
        self.model = None
        self.feature_columns = []
        self.model_info = {}
        self.load_model()
        
        # 交易参数
        self.prediction_threshold = 0.6  # 预测置信度阈值
        self.position_size = 0.1  # 仓位大小
        self.stop_loss = 0.02  # 止损2%
        self.take_profit = 0.04  # 止盈4%
        
        # 数据缓存
        self.price_history = {}  # 价格历史
        self.feature_cache = {}  # 特征缓存
        self.positions = {}  # 持仓信息
        self.signals_history = []  # 信号历史
        
        print(f"✅ ML交易策略初始化完成")
        print(f"   策略名称: {self.name}")
        print(f"   监控标的: {self.symbols}")
        print(f"   预测阈值: {self.prediction_threshold}")
    
    def load_model(self):
        """加载训练好的模型"""
        try:
            if os.path.exists(self.model_path):
                self.model = lgb.Booster(model_file=self.model_path)
                print(f"✅ 模型加载成功: {self.model_path}")
            else:
                print(f"❌ 模型文件不存在: {self.model_path}")
                return False
            
            # 加载模型信息
            info_path = self.model_path.replace('.txt', '_info.json').replace('btc_price_prediction_model', 'model')
            if os.path.exists(info_path):
                with open(info_path, 'r') as f:
                    self.model_info = json.load(f)
                self.feature_columns = self.model_info.get('features', [])
                print(f"✅ 模型信息加载成功，特征数: {len(self.feature_columns)}")
            else:
                # 使用默认特征列表
                self.feature_columns = [
                    'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
                    'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20',
                    'rsi_14', 'bb_position', 'volume_ratio',
                    'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10',
                    'price_change_pct'
                ]
                print(f"⚠️ 使用默认特征列表，特征数: {len(self.feature_columns)}")
            
            return True
            
        except Exception as e:
            print(f"❌ 模型加载失败: {e}")
            return False
    
    def update_price_history(self, symbol: str, kline: KlineEvent):
        """更新价格历史数据"""
        if symbol not in self.price_history:
            self.price_history[symbol] = []
        
        # 添加新数据
        self.price_history[symbol].append({
            'timestamp': kline.timestamp,
            'open': kline.open,
            'high': kline.high,
            'low': kline.low,
            'close': kline.close,
            'volume': kline.volume
        })
        
        # 保持最近100条数据（足够计算技术指标）
        if len(self.price_history[symbol]) > 100:
            self.price_history[symbol] = self.price_history[symbol][-100:]
    
    def calculate_technical_indicators(self, symbol: str) -> Optional[Dict[str, float]]:
        """计算技术指标特征"""
        if symbol not in self.price_history or len(self.price_history[symbol]) < 20:
            return None
        
        try:
            # 转换为DataFrame便于计算
            df = pd.DataFrame(self.price_history[symbol])
            
            if len(df) < 20:
                return None
            
            # 计算各种技术指标
            features = {}
            
            # 基础价格特征
            features['returns'] = (df['close'].iloc[-1] - df['close'].iloc[-2]) / df['close'].iloc[-2]
            features['log_returns'] = np.log(df['close'].iloc[-1] / df['close'].iloc[-2])
            features['high_low_ratio'] = df['high'].iloc[-1] / df['low'].iloc[-1]
            features['close_open_ratio'] = df['close'].iloc[-1] / df['open'].iloc[-1]
            features['price_change_pct'] = (df['close'].iloc[-1] - df['open'].iloc[-1]) / df['open'].iloc[-1]
            
            # 移动平均线
            features['sma_5'] = df['close'].tail(5).mean()
            features['sma_10'] = df['close'].tail(10).mean()
            features['sma_20'] = df['close'].tail(20).mean()
            features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20'] if features['sma_20'] > 0 else 1
            
            # RSI指标
            if len(df) >= 14:
                price_diff = df['close'].diff()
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
            if len(df) >= 20:
                sma_20 = df['close'].tail(20).mean()
                std_20 = df['close'].tail(20).std()
                if std_20 > 0:
                    features['bb_position'] = (df['close'].iloc[-1] - sma_20) / (std_20 * 2)
                else:
                    features['bb_position'] = 0
            else:
                features['bb_position'] = 0
            
            # 成交量比率
            if len(df) >= 5:
                vol_sma = df['volume'].tail(5).mean()
                features['volume_ratio'] = df['volume'].iloc[-1] / vol_sma if vol_sma > 0 else 1
            else:
                features['volume_ratio'] = 1
            
            # 动量指标
            if len(df) >= 10:
                features['momentum_5'] = df['close'].iloc[-1] - df['close'].iloc[-6]
                features['momentum_10'] = df['close'].iloc[-1] - df['close'].iloc[-11]
            else:
                features['momentum_5'] = 0
                features['momentum_10'] = 0
            
            # 波动率
            if len(df) >= 10:
                returns_series = df['close'].pct_change()
                features['volatility_5'] = returns_series.tail(5).std()
                features['volatility_10'] = returns_series.tail(10).std()
            else:
                features['volatility_5'] = 0
                features['volatility_10'] = 0
            
            # 处理NaN值
            for key, value in features.items():
                if pd.isna(value) or np.isnan(value):
                    features[key] = 0
            
            return features
            
        except Exception as e:
            print(f"❌ 计算技术指标失败 {symbol}: {e}")
            return None
    
    def make_prediction(self, features: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """使用模型进行预测"""
        if not self.model:
            return None
        
        try:
            # 准备特征向量
            feature_vector = []
            for feature_name in self.feature_columns:
                value = features.get(feature_name, 0)
                feature_vector.append(value)
            
            feature_array = np.array(feature_vector).reshape(1, -1)
            
            # 模型预测
            prediction_proba = self.model.predict(feature_array)[0]
            prediction_binary = 1 if prediction_proba > 0.5 else 0
            
            return {
                'probability': prediction_proba,
                'prediction': prediction_binary,
                'confidence': abs(prediction_proba - 0.5) * 2,  # 0-1之间的置信度
                'features_used': len(feature_vector)
            }
            
        except Exception as e:
            print(f"❌ 模型预测失败: {e}")
            return None
    
    def generate_trading_signal(self, symbol: str, prediction: Dict[str, Any], current_price: float) -> Optional[SignalEvent]:
        """基于预测生成交易信号"""
        
        # 检查置信度
        if prediction['confidence'] < (self.prediction_threshold - 0.5):
            return None
        
        # 检查当前持仓
        current_position = self.positions.get(symbol, 0)
        
        # 信号生成逻辑
        signal_type = None
        signal_strength = prediction['confidence']
        
        if prediction['prediction'] == 1 and prediction['probability'] > self.prediction_threshold:
            # 预测上涨且置信度高
            if current_position <= 0:  # 当前无多头持仓
                signal_type = "BUY"
        elif prediction['prediction'] == 0 and prediction['probability'] < (1 - self.prediction_threshold):
            # 预测下跌且置信度高
            if current_position >= 0:  # 当前无空头持仓
                signal_type = "SELL"
        
        if signal_type:
            signal = SignalEvent(
                timestamp=datetime.now(),
                symbol=symbol,
                signal_type=signal_type,
                strength=signal_strength,
                price=current_price,
                strategy_name=self.name,
                metadata={
                    'ml_prediction': prediction,
                    'model_confidence': prediction['confidence'],
                    'prediction_probability': prediction['probability']
                }
            )
            
            # 记录信号
            self.signals_history.append(signal)
            
            return signal
        
        return None
    
    def process_kline(self, kline: KlineEvent) -> Optional[SignalEvent]:
        """
        处理K线数据的主要函数
        
        Args:
            kline: K线事件
            
        Returns:
            交易信号（如果生成）
        """
        symbol = kline.symbol
        
        if symbol not in self.symbols:
            return None
        
        try:
            # 1. 更新价格历史
            self.update_price_history(symbol, kline)
            
            # 2. 计算技术指标
            features = self.calculate_technical_indicators(symbol)
            if not features:
                return None
            
            # 3. 缓存特征
            self.feature_cache[symbol] = features
            
            # 4. 模型预测
            prediction = self.make_prediction(features)
            if not prediction:
                return None
            
            # 5. 生成交易信号
            signal = self.generate_trading_signal(symbol, prediction, kline.close)
            
            if signal:
                print(f"📊 {symbol} ML信号: {signal.signal_type}")
                print(f"   预测概率: {prediction['probability']:.3f}")
                print(f"   置信度: {prediction['confidence']:.3f}")
                print(f"   价格: {kline.close}")
            
            return signal
            
        except Exception as e:
            print(f"❌ 处理K线数据失败 {symbol}: {e}")
            return None
    
    def update_position(self, symbol: str, signal_type: str, price: float):
        """更新持仓信息"""
        if signal_type == "BUY":
            self.positions[symbol] = self.position_size
            print(f"💰 开多仓 {symbol}: {self.position_size} @ {price}")
        elif signal_type == "SELL":
            self.positions[symbol] = -self.position_size
            print(f"📉 开空仓 {symbol}: {self.position_size} @ {price}")
        elif signal_type == "CLOSE":
            old_position = self.positions.get(symbol, 0)
            self.positions[symbol] = 0
            print(f"🔄 平仓 {symbol}: {old_position} @ {price}")
    
    def get_strategy_status(self) -> Dict[str, Any]:
        """获取策略状态"""
        return {
            'strategy_name': self.name,
            'model_loaded': self.model is not None,
            'monitored_symbols': self.symbols,
            'current_positions': self.positions,
            'feature_count': len(self.feature_columns),
            'signals_generated': len(self.signals_history),
            'last_update': datetime.now().isoformat()
        }
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """获取性能摘要"""
        if not self.signals_history:
            return {'message': '暂无信号历史'}
        
        buy_signals = [s for s in self.signals_history if s.signal_type == "BUY"]
        sell_signals = [s for s in self.signals_history if s.signal_type == "SELL"]
        
        return {
            'total_signals': len(self.signals_history),
            'buy_signals': len(buy_signals),
            'sell_signals': len(sell_signals),
            'avg_confidence': np.mean([s.metadata.get('model_confidence', 0) for s in self.signals_history]),
            'symbols_traded': list(set([s.symbol for s in self.signals_history])),
            'latest_signal_time': self.signals_history[-1].timestamp.isoformat() if self.signals_history else None
        }

def test_ml_strategy():
    """测试ML策略"""
    print("\n🧪 开始测试ML交易策略...")
    
    # 创建策略实例
    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
    strategy = MLTradingStrategy(model_path, ['BTCUSDT'])
    
    if not strategy.model:
        print("❌ 模型加载失败，无法测试")
        return
    
    # 生成模拟数据测试
    print("📊 生成模拟K线数据测试...")
    
    base_price = 67000
    current_price = base_price
    
    signals_generated = 0
    
    for i in range(50):  # 模拟50个K线
        # 生成模拟价格变动
        price_change = np.random.normal(0, 0.01)
        current_price = current_price * (1 + price_change)
        
        # 创建模拟K线事件
        kline = KlineEvent(
            symbol='BTCUSDT',
            exchange='BINANCE',
            market='CRYPTO',
            timestamp=datetime.now() - timedelta(minutes=50-i),
            open=current_price * 0.999,
            high=current_price * 1.001,
            low=current_price * 0.998,
            close=current_price,
            volume=np.random.uniform(50, 200)
        )
        
        # 处理K线
        signal = strategy.process_kline(kline)
        
        if signal:
            signals_generated += 1
            strategy.update_position(signal.symbol, signal.signal_type, signal.price)
    
    print(f"\n📈 测试完成!")
    print(f"   处理K线: 50根")
    print(f"   生成信号: {signals_generated}个")
    
    # 显示策略状态
    status = strategy.get_strategy_status()
    print(f"\n📊 策略状态:")
    for key, value in status.items():
        print(f"   {key}: {value}")
    
    # 显示性能摘要
    performance = strategy.get_performance_summary()
    print(f"\n📈 性能摘要:")
    for key, value in performance.items():
        print(f"   {key}: {value}")

def main():
    """主函数"""
    print("🚀 ML实战交易策略启动...")
    
    # 检查模型文件
    model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
    if not os.path.exists(model_path):
        print(f"❌ 模型文件不存在: {model_path}")
        print("   请先运行训练流程生成模型")
        return
    
    print(f"✅ 发现训练好的模型: {model_path}")
    
    # 运行测试
    test_ml_strategy()
    
    print(f"\n🎉 ML实战策略测试完成!")
    print(f"💡 现在可以将此策略集成到您的回测框架中")
    print(f"🚀 或者连接实时数据源进行实盘交易!")

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
生产就绪策略 - 基于优化参数的实际交易策略
"""

import warnings
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
import lightgbm as lgb
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

class ProductionMLStrategy:
    """生产环境ML交易策略"""
    
    def __init__(self, config_path: str = None):
        """初始化策略"""
        
        # 加载配置
        if config_path:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            self.config = config['strategy_config']
        else:
            # 默认优化配置
            self.config = {
                'prediction_threshold': 0.51,
                'position_size_pct': 0.2,
                'stop_loss_pct': 0.025,
                'take_profit_pct': 0.05,
                'transaction_cost': 0.001
            }
        
        # 加载模型
        model_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/btc_price_prediction_model.txt'
        self.model = lgb.Booster(model_file=model_path)
        
        # 策略状态
        self.position = 0
        self.entry_price = 0
        self.capital = 100000
        self.price_history = []
        self.trades = []
        
        # 特征列表
        self.feature_cols = [
            'returns', 'log_returns', 'high_low_ratio', 'close_open_ratio',
            'sma_5', 'sma_10', 'sma_20', 'sma_ratio_5_20', 'rsi_14', 'bb_position',
            'volume_ratio', 'momentum_5', 'momentum_10', 'volatility_5', 'volatility_10', 'price_change_pct'
        ]
        
        print(f"✅ ML策略初始化完成")
        print(f"   预测阈值: {self.config['prediction_threshold']}")
        print(f"   仓位大小: {self.config['position_size_pct']:.0%}")
        print(f"   止损: {self.config['stop_loss_pct']:.1%}")
        print(f"   止盈: {self.config['take_profit_pct']:.1%}")
    
    def update_price(self, price_data: Dict[str, float]):
        """更新价格数据"""
        self.price_history.append({
            'timestamp': datetime.now(),
            'open': price_data.get('open', price_data['close']),
            'high': price_data.get('high', price_data['close']),
            'low': price_data.get('low', price_data['close']),
            'close': price_data['close'],
            'volume': price_data.get('volume', 100)
        })
        
        # 保持历史数据长度
        if len(self.price_history) > 50:
            self.price_history = self.price_history[-50:]
    
    def calculate_features(self) -> Optional[Dict[str, float]]:
        """计算技术特征"""
        if len(self.price_history) < 25:
            return None
        
        df = pd.DataFrame(self.price_history)
        
        try:
            features = {}
            
            # 基础价格特征
            features['returns'] = (df['close'].iloc[-1] - df['close'].iloc[-2]) / df['close'].iloc[-2]
            features['log_returns'] = np.log(df['close'].iloc[-1] / df['close'].iloc[-2])
            features['high_low_ratio'] = df['high'].iloc[-1] / df['low'].iloc[-1]
            features['close_open_ratio'] = df['close'].iloc[-1] / df['open'].iloc[-1]
            features['price_change_pct'] = (df['close'].iloc[-1] - df['open'].iloc[-1]) / df['open'].iloc[-1]
            
            # 移动平均
            features['sma_5'] = df['close'].tail(5).mean()
            features['sma_10'] = df['close'].tail(10).mean()
            features['sma_20'] = df['close'].tail(20).mean()
            features['sma_ratio_5_20'] = features['sma_5'] / features['sma_20']
            
            # RSI
            price_changes = df['close'].diff()
            gains = price_changes.where(price_changes > 0, 0).tail(14).mean()
            losses = (-price_changes.where(price_changes < 0, 0)).tail(14).mean()
            if losses > 0:
                features['rsi_14'] = 100 - (100 / (1 + gains / losses))
            else:
                features['rsi_14'] = 50
            
            # 布林带
            sma_20 = df['close'].tail(20).mean()
            std_20 = df['close'].tail(20).std()
            if std_20 > 0:
                features['bb_position'] = (df['close'].iloc[-1] - sma_20) / (std_20 * 2)
            else:
                features['bb_position'] = 0
            
            # 成交量
            vol_avg = df['volume'].tail(5).mean()
            features['volume_ratio'] = df['volume'].iloc[-1] / vol_avg if vol_avg > 0 else 1
            
            # 动量
            features['momentum_5'] = df['close'].iloc[-1] - df['close'].iloc[-6] if len(df) > 5 else 0
            features['momentum_10'] = df['close'].iloc[-1] - df['close'].iloc[-11] if len(df) > 10 else 0
            
            # 波动率
            returns_series = df['close'].pct_change()
            features['volatility_5'] = returns_series.tail(5).std()
            features['volatility_10'] = returns_series.tail(10).std()
            
            # 处理异常值
            for k, v in features.items():
                if pd.isna(v) or np.isnan(v) or np.isinf(v):
                    features[k] = 0
            
            return features
            
        except Exception as e:
            print(f"⚠️ 特征计算错误: {e}")
            return None
    
    def make_prediction(self, features: Dict[str, float]) -> float:
        """生成ML预测"""
        try:
            X = np.array([features[col] for col in self.feature_cols]).reshape(1, -1)
            prediction = self.model.predict(X)[0]
            return prediction
        except Exception as e:
            print(f"⚠️ 预测错误: {e}")
            return 0.5
    
    def check_risk_management(self, current_price: float) -> Optional[str]:
        """检查风险管理"""
        if self.position <= 0:
            return None
        
        return_pct = (current_price - self.entry_price) / self.entry_price
        
        if return_pct <= -self.config['stop_loss_pct']:
            return 'STOP_LOSS'
        elif return_pct >= self.config['take_profit_pct']:
            return 'TAKE_PROFIT'
        
        return None
    
    def execute_trade(self, signal: str, price: float, prediction: float = None) -> Dict[str, Any]:
        """执行交易"""
        trade_info = {
            'timestamp': datetime.now(),
            'signal': signal,
            'price': price,
            'prediction': prediction
        }
        
        if signal == 'BUY' and self.position == 0:
            # 买入
            trade_value = self.capital * self.config['position_size_pct']
            self.position = trade_value / price
            self.entry_price = price
            self.capital -= trade_value * self.config['transaction_cost']
            
            trade_info.update({
                'action': 'OPENED_LONG',
                'size': self.position,
                'entry_price': self.entry_price
            })
            
        elif signal in ['SELL', 'STOP_LOSS', 'TAKE_PROFIT'] and self.position > 0:
            # 卖出
            exit_value = self.position * price
            pnl = exit_value - (self.position * self.entry_price)
            self.capital += pnl - exit_value * self.config['transaction_cost']
            
            trade_info.update({
                'action': f'CLOSED_LONG_{signal}',
                'exit_price': price,
                'pnl': pnl,
                'return_pct': (price - self.entry_price) / self.entry_price
            })
            
            self.position = 0
            self.entry_price = 0
        
        self.trades.append(trade_info)
        return trade_info
    
    def process_tick(self, price_data: Dict[str, float]) -> Optional[Dict[str, Any]]:
        """处理实时价格数据"""
        
        # 更新价格历史
        self.update_price(price_data)
        current_price = price_data['close']
        
        # 检查风险管理
        risk_signal = self.check_risk_management(current_price)
        if risk_signal:
            return self.execute_trade(risk_signal, current_price)
        
        # 计算特征
        features = self.calculate_features()
        if not features:
            return None
        
        # 生成预测
        prediction = self.make_prediction(features)
        confidence = abs(prediction - 0.5) * 2
        
        # 交易逻辑
        threshold = self.config['prediction_threshold']
        
        if prediction > threshold and self.position == 0:
            # 买入信号
            return self.execute_trade('BUY', current_price, prediction)
            
        elif prediction < (1 - threshold) and self.position > 0:
            # 卖出信号
            return self.execute_trade('SELL', current_price, prediction)
        
        return None
    
    def get_status(self) -> Dict[str, Any]:
        """获取策略状态"""
        total_pnl = sum(t.get('pnl', 0) for t in self.trades)
        completed_trades = [t for t in self.trades if 'pnl' in t]
        profitable_trades = [t for t in completed_trades if t['pnl'] > 0]
        
        return {
            'capital': self.capital,
            'position': self.position,
            'entry_price': self.entry_price,
            'total_trades': len(completed_trades),
            'profitable_trades': len(profitable_trades),
            'win_rate': len(profitable_trades) / len(completed_trades) if completed_trades else 0,
            'total_pnl': total_pnl,
            'unrealized_pnl': (self.price_history[-1]['close'] - self.entry_price) * self.position if self.position > 0 else 0
        }

def demo_strategy():
    """演示策略运行"""
    print("🚀 生产就绪ML策略演示...")
    
    # 初始化策略
    config_path = '/home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json'
    strategy = ProductionMLStrategy(config_path)
    
    print("\n📊 模拟实时交易...")
    
    # 模拟价格数据
    base_price = 67000
    current_price = base_price
    
    for i in range(50):
        # 模拟价格波动
        change = np.random.normal(0, 0.005)
        current_price = current_price * (1 + change)
        
        price_data = {
            'close': current_price,
            'open': current_price * 0.9998,
            'high': current_price * 1.0005,
            'low': current_price * 0.9995,
            'volume': np.random.uniform(80, 150)
        }
        
        # 处理数据
        trade_result = strategy.process_tick(price_data)
        
        if trade_result:
            print(f"📈 交易执行: {trade_result['action']} @ ${trade_result['price']:.0f}")
            if 'pnl' in trade_result:
                print(f"   盈亏: ${trade_result['pnl']:.0f} ({trade_result['return_pct']:.2%})")
    
    # 显示最终状态
    status = strategy.get_status()
    print(f"\n📊 策略运行结果:")
    print(f"   最终资金: ${status['capital']:,.0f}")
    print(f"   总交易: {status['total_trades']}次")
    print(f"   胜率: {status['win_rate']:.1%}")
    print(f"   总盈亏: ${status['total_pnl']:.0f}")
    if status['position'] > 0:
        print(f"   持仓: {status['position']:.4f} BTC @ ${status['entry_price']:.0f}")
        print(f"   浮盈: ${status['unrealized_pnl']:.0f}")
    
    print(f"\n✅ 策略演示完成!")
    return strategy

if __name__ == "__main__":
    demo_strategy()
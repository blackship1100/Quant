#!/usr/bin/env python3
"""
ML策略基类

功能：
1. 机器学习策略基础框架
2. 模型预测接口
3. 信号生成逻辑
4. 风险控制集成
"""

import sys
from pathlib import Path
import polars as pl
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import joblib

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))

from trading.strategies.base import BaseStrategy
from events import FactorUpdateEvent, SignalEvent
from events.trading import SignalType


class MLStrategyBase(BaseStrategy):
    """
    机器学习策略基类
    
    集成LightGBM模型进行交易信号生成
    """
    
    def __init__(self, 
                 name: str,
                 model_path: Optional[str] = None,
                 feature_columns: Optional[List[str]] = None,
                 prediction_threshold: float = 0.5,
                 position_size: float = 1.0):
        """
        初始化ML策略
        
        Args:
            name: 策略名称
            model_path: 模型文件路径
            feature_columns: 特征列名列表
            prediction_threshold: 预测阈值
            position_size: 仓位大小
        """
        super().__init__(name)
        
        self.model_path = model_path
        self.feature_columns = feature_columns or []
        self.prediction_threshold = prediction_threshold
        self.position_size = position_size
        
        # 模型相关
        self.model = None
        self.model_info = None
        self.task_type = 'classification'  # 默认分类任务
        
        # 预测缓存
        self.prediction_cache: Dict[str, float] = {}
        self.feature_buffer: Dict[str, Dict[str, float]] = {}  # {symbol: {feature: value}}
        
        # 风险控制参数
        self.max_position = 1.0
        self.stop_loss = 0.05  # 5%止损
        self.take_profit = 0.10  # 10%止盈
        
        # 当前持仓
        self.current_positions: Dict[str, float] = {}  # {symbol: position_size}
        self.entry_prices: Dict[str, float] = {}  # {symbol: entry_price}
    
    def initialize(self) -> None:
        """策略初始化"""
        super().initialize()
        
        if self.model_path:
            self.load_model(self.model_path)
        
        print(f"🤖 ML策略初始化完成: {self.name}")
        print(f"   模型类型: {self.task_type}")
        print(f"   特征数量: {len(self.feature_columns)}")
        print(f"   预测阈值: {self.prediction_threshold}")
    
    def load_model(self, model_path: str) -> None:
        """
        加载训练好的模型
        
        Args:
            model_path: 模型文件路径
        """
        try:
            import lightgbm as lgb
            
            # 加载LightGBM模型
            self.model = lgb.Booster(model_file=model_path)
            
            # 加载模型信息
            info_path = str(model_path).replace('.txt', '_info.pkl')
            if Path(info_path).exists():
                self.model_info = joblib.load(info_path)
                self.task_type = self.model_info.get('task_type', 'classification')
                
                # 如果没有指定特征列，使用模型保存的特征列
                if not self.feature_columns and 'feature_names' in self.model_info:
                    self.feature_columns = self.model_info['feature_names']
            
            # 从模型获取特征名
            if not self.feature_columns and hasattr(self.model, 'feature_name'):
                self.feature_columns = self.model.feature_name()
            
            print(f"✅ 模型加载成功: {model_path}")
            print(f"   任务类型: {self.task_type}")
            print(f"   特征数量: {len(self.feature_columns)}")
            
        except Exception as e:
            print(f"❌ 模型加载失败: {e}")
            self.model = None
    
    def update_feature_buffer(self, symbol: str, feature_name: str, value: float) -> None:
        """
        更新特征缓存
        
        Args:
            symbol: 交易对
            feature_name: 特征名
            value: 特征值
        """
        if symbol not in self.feature_buffer:
            self.feature_buffer[symbol] = {}
        
        self.feature_buffer[symbol][feature_name] = value
    
    def get_feature_vector(self, symbol: str) -> Optional[np.ndarray]:
        """
        获取特征向量
        
        Args:
            symbol: 交易对
            
        Returns:
            特征向量，如果特征不完整则返回None
        """
        if symbol not in self.feature_buffer:
            return None
        
        feature_values = []
        missing_features = []
        
        for feature_name in self.feature_columns:
            if feature_name in self.feature_buffer[symbol]:
                feature_values.append(self.feature_buffer[symbol][feature_name])
            else:
                missing_features.append(feature_name)
        
        if missing_features:
            # print(f"⚠️ {symbol} 缺少特征: {missing_features}")
            return None
        
        return np.array(feature_values).reshape(1, -1)
    
    def predict(self, symbol: str) -> Optional[float]:
        """
        模型预测
        
        Args:
            symbol: 交易对
            
        Returns:
            预测结果，None表示无法预测
        """
        if self.model is None:
            return None
        
        # 获取特征向量
        feature_vector = self.get_feature_vector(symbol)
        if feature_vector is None:
            return None
        
        try:
            # 模型预测
            prediction = self.model.predict(feature_vector)[0]
            
            # 缓存预测结果
            self.prediction_cache[symbol] = prediction
            
            return prediction
            
        except Exception as e:
            print(f"❌ 预测失败 {symbol}: {e}")
            return None
    
    def generate_signal(self, symbol: str, current_price: float) -> Optional[SignalEvent]:
        """
        生成交易信号
        
        Args:
            symbol: 交易对
            current_price: 当前价格
            
        Returns:
            交易信号事件
        """
        # 获取预测结果
        prediction = self.predict(symbol)
        if prediction is None:
            return None
        
        # 风险控制检查
        if not self._risk_check(symbol, current_price):
            return None
        
        # 根据任务类型生成信号
        signal_type = None
        signal_strength = 0.0
        
        if self.task_type == 'classification':
            # 分类任务：预测概率转为信号
            if prediction > self.prediction_threshold:
                signal_type = SignalType.LONG
                signal_strength = min(prediction * self.position_size, self.max_position)
            elif prediction < (1 - self.prediction_threshold):
                signal_type = SignalType.SHORT  
                signal_strength = min((1 - prediction) * self.position_size, self.max_position)
        
        else:  # regression
            # 回归任务：预测值转为信号
            if prediction > 0:
                signal_type = SignalType.LONG
                signal_strength = min(abs(prediction) * self.position_size, self.max_position)
            elif prediction < 0:
                signal_type = SignalType.SHORT
                signal_strength = min(abs(prediction) * self.position_size, self.max_position)
        
        # 生成信号事件
        if signal_type is not None:
            return SignalEvent(
                timestamp=datetime.now(),
                symbol=symbol,
                signal_type=signal_type,
                strength=signal_strength,
                price=current_price,
                strategy_name=self.name,
                metadata={
                    'prediction': prediction,
                    'threshold': self.prediction_threshold,
                    'task_type': self.task_type
                }
            )
        
        return None
    
    def _risk_check(self, symbol: str, current_price: float) -> bool:
        """
        风险控制检查
        
        Args:
            symbol: 交易对
            current_price: 当前价格
            
        Returns:
            是否通过风险检查
        """
        # 检查当前持仓
        current_position = self.current_positions.get(symbol, 0)
        
        # 如果有持仓，检查止损止盈
        if abs(current_position) > 0 and symbol in self.entry_prices:
            entry_price = self.entry_prices[symbol]
            price_change = (current_price - entry_price) / entry_price
            
            # 多头持仓检查
            if current_position > 0:\n                if price_change < -self.stop_loss:  # 止损\n                    print(f"🛑 {symbol} 多头止损触发: {price_change:.2%}")\n                    return False\n                elif price_change > self.take_profit:  # 止盈\n                    print(f"💰 {symbol} 多头止盈触发: {price_change:.2%}")\n                    return False\n            \n            # 空头持仓检查\n            elif current_position < 0:\n                if price_change > self.stop_loss:  # 止损\n                    print(f"🛑 {symbol} 空头止损触发: {price_change:.2%}")\n                    return False\n                elif price_change < -self.take_profit:  # 止盈\n                    print(f"💰 {symbol} 空头止盈触发: {price_change:.2%}")\n                    return False\n        \n        return True\n    \n    def update_position(self, symbol: str, position_size: float, price: float) -> None:\n        """\n        更新持仓信息\n        \n        Args:\n            symbol: 交易对\n            position_size: 仓位大小\n            price: 成交价格\n        """\n        self.current_positions[symbol] = position_size\n        if position_size != 0:\n            self.entry_prices[symbol] = price\n        else:\n            # 平仓时清除入场价格\n            self.entry_prices.pop(symbol, None)\n    \n    def on_factor_update(self, event: FactorUpdateEvent) -> Optional[SignalEvent]:\n        """\n        处理因子更新事件\n        \n        Args:\n            event: 因子更新事件\n            \n        Returns:\n            可能的交易信号\n        """\n        # 调用父类方法更新因子缓存\n        super().on_factor_update(event)\n        \n        # 更新ML特征缓存\n        factor_name = getattr(event, 'factor_name', event.factor_type)\n        if factor_name in self.feature_columns:\n            self.update_feature_buffer(event.symbol, factor_name, event.value)\n        \n        # 检查是否可以生成预测\n        feature_vector = self.get_feature_vector(event.symbol)\n        if feature_vector is not None:\n            # 从因子缓存获取当前价格\n            current_price = self._factor_cache.get(event.symbol, {}).get('close', event.price if hasattr(event, 'price') else 0)\n            if current_price > 0:\n                return self.generate_signal(event.symbol, current_price)\n        \n        return None\n    \n    def get_model_info(self) -> Dict[str, Any]:\n        """\n        获取模型信息\n        \n        Returns:\n            模型信息字典\n        """\n        return {\n            'model_loaded': self.model is not None,\n            'model_path': self.model_path,\n            'task_type': self.task_type,\n            'feature_count': len(self.feature_columns),\n            'feature_columns': self.feature_columns,\n            'prediction_threshold': self.prediction_threshold,\n            'current_positions': self.current_positions,\n            'model_info': self.model_info\n        }\n    \n    def get_feature_importance(self) -> Dict[str, float]:\n        """\n        获取特征重要性\n        \n        Returns:\n            特征重要性字典\n        """\n        if self.model_info and 'feature_importance' in self.model_info:\n            return self.model_info['feature_importance']\n        elif self.model and hasattr(self.model, 'feature_importance'):\n            importance = self.model.feature_importance()\n            return dict(zip(self.feature_columns, importance))\n        else:\n            return {}\n    \n    def get_prediction_stats(self) -> Dict[str, Any]:\n        """\n        获取预测统计信息\n        \n        Returns:\n            预测统计\n        """\n        if not self.prediction_cache:\n            return {'count': 0}\n        \n        predictions = list(self.prediction_cache.values())\n        \n        return {\n            'count': len(predictions),\n            'mean': np.mean(predictions),\n            'std': np.std(predictions),\n            'min': np.min(predictions),\n            'max': np.max(predictions),\n            'symbols': list(self.prediction_cache.keys())\n        }\n    \n    def reset_state(self) -> None:\n        """\n        重置策略状态\n        """\n        self.prediction_cache.clear()\n        self.feature_buffer.clear()\n        self.current_positions.clear()\n        self.entry_prices.clear()\n        self._factor_cache.clear()\n        \n        print(f"🔄 {self.name} 状态已重置")\n\n\nif __name__ == "__main__":\n    # 测试代码\n    from events import FactorUpdateEvent\n    \n    # 创建测试策略\n    strategy = MLStrategyBase(\n        name="TestMLStrategy",\n        feature_columns=['rsi_14', 'sma_20', 'macd'],\n        prediction_threshold=0.6\n    )\n    \n    strategy.initialize()\n    \n    # 模拟因子更新\n    test_events = [\n        FactorUpdateEvent(\n            timestamp=datetime.now(),\n            symbol="BTCUSDT",\n            factor_type="rsi_14",\n            value=65.5\n        ),\n        FactorUpdateEvent(\n            timestamp=datetime.now(),\n            symbol="BTCUSDT", \n            factor_type="sma_20",\n            value=45000.0\n        ),\n        FactorUpdateEvent(\n            timestamp=datetime.now(),\n            symbol="BTCUSDT",\n            factor_type="macd",\n            value=150.0\n        )\n    ]\n    \n    # 处理事件\n    for event in test_events:\n        signal = strategy.on_factor_update(event)\n        if signal:\n            print(f"生成信号: {signal}")\n    \n    # 获取策略信息\n    info = strategy.get_model_info()\n    print(f"策略信息: {info}")\n    \n    stats = strategy.get_prediction_stats()\n    print(f"预测统计: {stats}")\n    \n    print("✅ ML策略基类测试完成")
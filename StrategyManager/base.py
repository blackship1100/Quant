#!/usr/bin/env python3
"""
量化策略基类 v1.0
- 统一的策略接口设计
- 支持多种策略类型
- 内置风险管理
- 高性能回测支持
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
import polars as pl
import numpy as np
from dataclasses import dataclass
from datetime import datetime


class StrategyType(Enum):
    """策略类型枚举"""
    FACTOR_SELECTION = "factor_selection"  # 因子选股
    TIMING = "timing"                      # 择时策略
    PAIRS_TRADING = "pairs_trading"        # 配对交易
    MEAN_REVERSION = "mean_reversion"      # 均值回归
    MOMENTUM = "momentum"                  # 动量策略
    ARBITRAGE = "arbitrage"               # 套利策略
    MULTI_FACTOR = "multi_factor"         # 多因子策略
    CUSTOM = "custom"                     # 自定义策略


class SignalType(Enum):
    """交易信号类型"""
    BUY = 1          # 买入
    SELL = -1        # 卖出
    HOLD = 0         # 持有
    CLOSE_LONG = -2  # 平多
    CLOSE_SHORT = 2  # 平空


@dataclass
class TradingSignal:
    """交易信号数据结构"""
    stock_code: str
    time: int
    signal: SignalType
    strength: float = 1.0      # 信号强度 [0, 1]
    target_weight: float = 0.0  # 目标权重
    price: Optional[float] = None
    reason: str = ""           # 信号原因
    confidence: float = 0.5    # 信号置信度


@dataclass
class Position:
    """持仓信息"""
    stock_code: str
    quantity: int
    avg_price: float
    current_price: float
    market_value: float
    unrealized_pnl: float
    entry_time: int
    days_held: int = 0


@dataclass
class StrategyConfig:
    """策略配置"""
    name: str
    strategy_type: StrategyType
    universe: List[str]           # 股票池
    rebalance_frequency: str = "daily"  # 调仓频率
    max_positions: int = 10       # 最大持仓数
    max_weight_per_stock: float = 0.2  # 单股最大权重
    transaction_cost: float = 0.003    # 交易成本
    slippage: float = 0.001           # 滑点
    benchmark: str = "000300.SH"      # 基准指数
    start_cash: float = 1000000       # 初始资金
    
    # 风险管理参数
    max_drawdown: float = 0.15        # 最大回撤
    stop_loss: float = -0.08          # 止损线
    take_profit: float = 0.15         # 止盈线
    
    # 策略特定参数
    strategy_params: Dict[str, Any] = None


class BaseStrategy(ABC):
    """
    量化策略基类
    
    设计原则:
    1. 高性能: 基于Polars的向量化计算
    2. 模块化: 清晰的职责分离
    3. 可扩展: 支持多种策略类型
    4. 风险控制: 内置风险管理机制
    """
    
    def __init__(self, config: StrategyConfig):
        """
        初始化策略
        
        Args:
            config: 策略配置
        """
        self.config = config
        self.name = config.name
        self.strategy_type = config.strategy_type
        
        # 策略状态
        self.is_initialized = False
        self.current_positions = {}  # Dict[str, Position]
        self.cash = config.start_cash
        self.total_value = config.start_cash
        
        # 性能追踪
        self.trade_history = []
        self.performance_metrics = {}
        self.daily_returns = []
        
        # 风险管理
        self.max_drawdown_current = 0.0
        self.peak_value = config.start_cash
        
    @abstractmethod
    def initialize(self, data: pl.DataFrame) -> None:
        """
        策略初始化 - 子类必须实现
        
        Args:
            data: 历史数据，用于策略预热
        """
        pass
    
    @abstractmethod
    def generate_signals(self, 
                        data: pl.DataFrame, 
                        current_time: int) -> List[TradingSignal]:
        """
        生成交易信号 - 子类必须实现
        
        Args:
            data: 当前可用的市场数据
            current_time: 当前时间戳
            
        Returns:
            交易信号列表
        """
        pass
    
    def on_data(self, data: pl.DataFrame, current_time: int) -> List[TradingSignal]:
        """
        数据更新回调 - 策略主入口
        
        Args:
            data: 新的市场数据
            current_time: 当前时间戳
            
        Returns:
            交易信号列表
        """
        # 1. 更新持仓信息
        self._update_positions(data, current_time)
        
        # 2. 风险检查
        if not self._risk_check():
            return []
        
        # 3. 生成交易信号
        signals = self.generate_signals(data, current_time)
        
        # 4. 信号过滤和风险控制
        filtered_signals = self._filter_signals(signals)
        
        # 5. 资金管理
        sized_signals = self._apply_position_sizing(filtered_signals)
        
        return sized_signals
    
    def _update_positions(self, data: pl.DataFrame, current_time: int) -> None:
        """
        更新持仓信息
        """
        if not self.current_positions:
            return
            
        # 获取当前价格
        current_prices = data.filter(
            pl.col('time') == current_time
        ).select(['stock_code', 'close']).to_dict(as_series=False)
        
        price_dict = dict(zip(current_prices['stock_code'], 
                             current_prices['close']))
        
        # 更新每个持仓
        total_market_value = self.cash
        
        for stock_code, position in self.current_positions.items():
            if stock_code in price_dict:
                position.current_price = price_dict[stock_code]
                position.market_value = position.quantity * position.current_price
                position.unrealized_pnl = (position.current_price - position.avg_price) * position.quantity
                position.days_held += 1
                
                total_market_value += position.market_value
        
        # 更新组合总值
        self.total_value = total_market_value
        
        # 更新回撤
        if self.total_value > self.peak_value:
            self.peak_value = self.total_value
        
        self.max_drawdown_current = (self.peak_value - self.total_value) / self.peak_value
    
    def _risk_check(self) -> bool:
        """
        风险检查
        
        Returns:
            是否通过风险检查
        """
        # 1. 最大回撤检查
        if self.max_drawdown_current > self.config.max_drawdown:
            self._log_warning(f"达到最大回撤限制: {self.max_drawdown_current:.2%}")
            return False
        
        # 2. 资金检查
        if self.cash < 0:
            self._log_warning("可用资金不足")
            return False
        
        # 3. 持仓检查
        if len(self.current_positions) >= self.config.max_positions:
            # 可以继续交易已持有的股票，但不能开新仓
            pass
        
        return True
    
    def _filter_signals(self, signals: List[TradingSignal]) -> List[TradingSignal]:
        """
        信号过滤
        """
        if not signals:
            return []
        
        filtered = []
        
        for signal in signals:
            # 1. 股票池检查
            if signal.stock_code not in self.config.universe:
                continue
            
            # 2. 信号强度检查
            if signal.strength < 0.1:  # 信号强度太弱
                continue
            
            # 3. 重复信号检查
            if self._is_duplicate_signal(signal):
                continue
            
            # 4. 止损止盈检查
            if not self._check_stop_conditions(signal):
                continue
            
            filtered.append(signal)
        
        return filtered
    
    def _apply_position_sizing(self, signals: List[TradingSignal]) -> List[TradingSignal]:
        """
        资金管理和仓位分配
        """
        if not signals:
            return []
        
        # 计算可用资金
        available_cash = self._calculate_available_cash()
        
        # 按信号强度排序
        signals.sort(key=lambda x: x.strength, reverse=True)
        
        sized_signals = []
        
        for signal in signals:
            # 计算目标仓位
            target_weight = self._calculate_target_weight(signal)
            target_value = target_weight * self.total_value
            
            # 检查资金约束
            if signal.signal in [SignalType.BUY] and target_value > available_cash:
                # 调整为可用资金
                target_value = available_cash
                target_weight = target_value / self.total_value
            
            signal.target_weight = target_weight
            sized_signals.append(signal)
            
            # 更新可用资金
            if signal.signal in [SignalType.BUY]:
                available_cash -= target_value
        
        return sized_signals
    
    def _calculate_target_weight(self, signal: TradingSignal) -> float:
        """
        计算目标权重
        """
        base_weight = min(0.1, self.config.max_weight_per_stock)  # 基础权重
        
        # 根据信号强度调整
        adjusted_weight = base_weight * signal.strength
        
        # 根据置信度调整
        adjusted_weight *= signal.confidence
        
        return min(adjusted_weight, self.config.max_weight_per_stock)
    
    def _calculate_available_cash(self) -> float:
        """
        计算可用资金
        """
        # 预留一定比例作为风险缓冲
        buffer_ratio = 0.05
        return self.cash * (1 - buffer_ratio)
    
    def _is_duplicate_signal(self, signal: TradingSignal) -> bool:
        """
        检查是否为重复信号
        """
        # 简单实现：检查是否已持仓
        if signal.signal == SignalType.BUY:
            return signal.stock_code in self.current_positions
        elif signal.signal == SignalType.SELL:
            return signal.stock_code not in self.current_positions
        
        return False
    
    def _check_stop_conditions(self, signal: TradingSignal) -> bool:
        """
        检查止损止盈条件
        """
        if signal.stock_code not in self.current_positions:
            return True
        
        position = self.current_positions[signal.stock_code]
        
        # 计算收益率
        return_rate = (position.current_price - position.avg_price) / position.avg_price
        
        # 止损检查
        if return_rate <= self.config.stop_loss:
            signal.signal = SignalType.SELL
            signal.reason = f"止损 (收益率: {return_rate:.2%})"
            return True
        
        # 止盈检查
        if return_rate >= self.config.take_profit:
            signal.signal = SignalType.SELL
            signal.reason = f"止盈 (收益率: {return_rate:.2%})"
            return True
        
        return True
    
    def get_positions(self) -> Dict[str, Position]:
        """
        获取当前持仓
        """
        return self.current_positions.copy()
    
    def get_performance_metrics(self) -> Dict[str, float]:
        """
        获取策略性能指标
        """
        if not self.daily_returns:
            return {}
        
        returns = np.array(self.daily_returns)
        
        return {
            'total_return': (self.total_value / self.config.start_cash) - 1,
            'annualized_return': np.mean(returns) * 252,
            'volatility': np.std(returns) * np.sqrt(252),
            'sharpe_ratio': np.mean(returns) / (np.std(returns) + 1e-8) * np.sqrt(252),
            'max_drawdown': self.max_drawdown_current,
            'win_rate': self._calculate_win_rate(),
            'profit_loss_ratio': self._calculate_pl_ratio()
        }
    
    def _calculate_win_rate(self) -> float:
        """计算胜率"""
        if not self.trade_history:
            return 0.0
        
        winning_trades = sum(1 for trade in self.trade_history if trade.get('pnl', 0) > 0)
        return winning_trades / len(self.trade_history)
    
    def _calculate_pl_ratio(self) -> float:
        """计算盈亏比"""
        if not self.trade_history:
            return 0.0
        
        profits = [trade['pnl'] for trade in self.trade_history if trade.get('pnl', 0) > 0]
        losses = [abs(trade['pnl']) for trade in self.trade_history if trade.get('pnl', 0) < 0]
        
        if not profits or not losses:
            return 0.0
        
        avg_profit = np.mean(profits)
        avg_loss = np.mean(losses)
        
        return avg_profit / avg_loss if avg_loss > 0 else 0.0
    
    def _log_info(self, message: str) -> None:
        """记录信息日志"""
        print(f"[INFO] {self.name}: {message}")
    
    def _log_warning(self, message: str) -> None:
        """记录警告日志"""
        print(f"[WARNING] {self.name}: {message}")
    
    def _log_error(self, message: str) -> None:
        """记录错误日志"""
        print(f"[ERROR] {self.name}: {message}")
    
    def __str__(self) -> str:
        return f"{self.name} ({self.strategy_type.value})"
    
    def __repr__(self) -> str:
        return f"BaseStrategy(name='{self.name}', type={self.strategy_type}, positions={len(self.current_positions)})"
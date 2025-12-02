#!/usr/bin/env python3
"""
风险规则定义 - 各种具体的风险控制规则
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Set, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from events.trading import OrderEvent


@dataclass
class RiskViolation:
    """风险违规记录"""
    rule_name: str
    violation_type: str
    message: str
    severity: str  # 'warning', 'error', 'critical'
    timestamp: int
    metadata: Optional[Dict] = None  # 额外数据，如current_volume等


class IRiskRule(ABC):
    """风险规则抽象接口"""
    
    @abstractmethod
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        """
        检查订单是否违反风险规则
        
        Args:
            order: 待检查的订单
            context: 上下文信息（当前持仓、市场数据等）
            
        Returns:
            违规记录列表，空列表表示通过检查
        """
        pass
    
    @property
    @abstractmethod
    def rule_name(self) -> str:
        """规则名称"""
        pass


class SingleOrderRiskRule(IRiskRule):
    """单笔订单风险规则"""
    
    def __init__(self, max_order_value: float = 100000.0,
                 max_order_value_pct: float = 0.1):
        """
        Args:
            max_order_value: 单笔订单最大金额
            max_order_value_pct: 单笔订单占总资产的最大比例
        """
        self.max_order_value = max_order_value
        self.max_order_value_pct = max_order_value_pct
    
    @property
    def rule_name(self) -> str:
        return "SingleOrderRisk"
    
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        violations = []
        
        symbol = order.symbol
        quantity = order.quantity
        
        # 获取当前价格
        current_price = context.get('market_prices', {}).get(symbol, 100.0)
        order_value = quantity * current_price
        
        # 检查绝对金额限制
        if order_value > self.max_order_value:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="max_order_value",
                message=f"订单金额 {order_value:.2f} 超过限制 {self.max_order_value:.2f}",
                severity="error",
                timestamp=order.timestamp
            ))
        
        # 检查相对比例限制
        total_portfolio_value = context.get('total_portfolio_value', 1000000.0)
        order_pct = order_value / total_portfolio_value
        if order_pct > self.max_order_value_pct:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="max_order_value_pct",
                message=f"订单占比 {order_pct:.2%} 超过限制 {self.max_order_value_pct:.2%}",
                severity="error",
                timestamp=order.timestamp
            ))
        
        return violations


class PositionConcentrationRule(IRiskRule):
    """持仓集中度风险规则"""
    
    def __init__(self, max_position_pct: float = 0.15,
                 max_single_stock_pct: float = 0.10,
                 max_positions_count: int = 30):
        """
        Args:
            max_position_pct: 单股票最大持仓比例（包含本次订单）
            max_single_stock_pct: 单股票持仓占比上限
            max_positions_count: 最大持仓股票数
        """
        self.max_position_pct = max_position_pct
        self.max_single_stock_pct = max_single_stock_pct
        self.max_positions_count = max_positions_count
    
    @property
    def rule_name(self) -> str:
        return "PositionConcentration"
    
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        violations = []
        
        symbol = order.symbol
        side = order.side
        quantity = order.quantity
        
        current_positions = context.get('current_positions', {})
        current_price = context.get('market_prices', {}).get(symbol, 100.0)
        total_portfolio_value = context.get('total_portfolio_value', 1000000.0)
        
        # 计算执行订单后的持仓
        current_position_qty = current_positions.get(symbol, {}).get('quantity', 0)
        if side == 'buy':
            new_position_qty = current_position_qty + quantity
        else:
            new_position_qty = current_position_qty - quantity
        
        # 检查执行后的持仓比例
        new_position_value = abs(new_position_qty) * current_price
        new_position_pct = new_position_value / total_portfolio_value
        
        if new_position_pct > self.max_position_pct:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="max_position_concentration",
                message=f"{symbol} 执行后持仓比例 {new_position_pct:.2%} 超过限制 {self.max_position_pct:.2%}",
                severity="error",
                timestamp=order.timestamp
            ))
        
        # 检查持仓股票数量限制（仅对新开仓检查）
        if side == 'buy' and current_position_qty == 0:
            active_positions_count = len([p for p in current_positions.values() if p.get('quantity', 0) != 0])
            if active_positions_count >= self.max_positions_count:
                violations.append(RiskViolation(
                    rule_name=self.rule_name,
                    violation_type="max_positions_count",
                    message=f"持仓股票数 {active_positions_count} 达到上限 {self.max_positions_count}",
                    severity="error",
                    timestamp=order.timestamp
                ))
        
        return violations


class LiquidityRiskRule(IRiskRule):
    """流动性风险规则 - 双重流动性检查机制"""
    
    def __init__(self, 
                 avg_volume_limit: float = 0.2,      # 平均成交量限制20%
                 instant_volume_limit: float = 0.1,  # 即时成交量限制10%
                 min_volume_threshold: int = 1000,   # 最小成交量阈值
                 avg_volume_factor=None):             # 平均成交量因子
        """
        双重流动性检查机制:
        1. 平均成交量检查（基于因子数据，如果可用）
        2. 即时成交量检查（基于当前市场数据）
        3. 最小成交量阈值检查
        
        Args:
            avg_volume_limit: 订单量占平均成交量的最大比例
            instant_volume_limit: 订单量占即时成交量的最大比例  
            min_volume_threshold: 最小成交量阈值
            avg_volume_factor: 平均成交量因子实例
        """
        self.avg_volume_limit = avg_volume_limit
        self.instant_volume_limit = instant_volume_limit
        self.min_volume_threshold = min_volume_threshold
        self.avg_volume_factor = avg_volume_factor
    
    @property
    def rule_name(self) -> str:
        return "LiquidityRisk"
    
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        violations = []
        
        symbol = order.symbol
        quantity = order.quantity
        
        # 规则1: 平均成交量检查（如果配置了avg_volume因子）
        if self.avg_volume_factor:
            avg_volume = self.avg_volume_factor.get_current_value(symbol)
            if avg_volume and avg_volume > 0:
                avg_impact = quantity / avg_volume
                if avg_impact > self.avg_volume_limit:
                    severity = "error" if avg_impact > self.avg_volume_limit * 1.5 else "warning"
                    violations.append(RiskViolation(
                        rule_name=self.rule_name,
                        violation_type="excessive_avg_volume_impact",
                        message=f"{symbol} 订单量{quantity}超过平均成交量限制: "
                               f"冲击{avg_impact:.1%} > {self.avg_volume_limit:.0%} "
                               f"(平均量{avg_volume:.0f}) - {'订单被拒绝' if severity == 'error' else '警告'}",
                        severity=severity,
                        timestamp=order.timestamp
                    ))
        
        # 规则2: 即时成交量检查（从context获取当前成交量）
        current_volume = None
        
        # 尝试从context中的market_data获取当前成交量
        market_data = context.get('market_data', {})
        if symbol in market_data and 'volume' in market_data[symbol]:
            current_volume = market_data[symbol]['volume']
        
        # 如果没有从market_data获取到，尝试从avg_volume_factor的buffer获取
        if not current_volume and self.avg_volume_factor:
            if hasattr(self.avg_volume_factor, '_volume_buffers') and symbol in self.avg_volume_factor._volume_buffers:
                buffer = self.avg_volume_factor._volume_buffers[symbol]
                if buffer:
                    current_volume = buffer[-1]  # 获取最新成交量
        
        # 执行即时成交量检查
        if current_volume and current_volume > 0:
            instant_impact = quantity / current_volume
            if instant_impact > self.instant_volume_limit:
                violations.append(RiskViolation(
                    rule_name=self.rule_name,
                    violation_type="excessive_instant_volume_impact",
                    message=f"{symbol} 订单量{quantity}超过即时成交量限制: "
                           f"冲击{instant_impact:.1%} > {self.instant_volume_limit:.0%} "
                           f"(当前量{current_volume:.0f}) - 订单被拒绝",
                    severity="error",
                    timestamp=order.timestamp,
                    metadata={'current_volume': current_volume}  # 存储当前成交量供调整使用
                ))
        
        return violations


class ComplianceRule(IRiskRule):
    """合规风险规则"""
    
    def __init__(self, trading_hours=None):
        """
        初始化合规规则

        Args:
            trading_hours: 交易时间限制，支持以下格式：
                - None: 24小时交易（默认）
                - dict: {'start': 570, 'end': 960}  # 9:30-16:00
                - list: [{'start': 570, 'end': 720}, {'start': 780, 'end': 960}]  # 多时段
                - str: '24/7' 或 'disabled' 表示24小时交易
        """
        self.blacklist: Set[str] = set()
        self.restricted_list: Set[str] = set()

        # 设置交易时间限制
        if trading_hours is None or trading_hours == '24/7' or trading_hours == 'disabled':
            # 默认24小时交易
            self.trading_hours = None  # None表示不检查时间
            self.check_trading_hours = False
        elif isinstance(trading_hours, dict):
            # 单时段格式
            self.trading_hours = trading_hours
            self.check_trading_hours = True
        elif isinstance(trading_hours, list):
            # 多时段格式
            self.trading_hours = trading_hours
            self.check_trading_hours = True
        else:
            # 默认24小时交易
            self.trading_hours = None
            self.check_trading_hours = False
    
    @property
    def rule_name(self) -> str:
        return "Compliance"
    
    def add_to_blacklist(self, symbols: List[str]) -> None:
        """添加到黑名单"""
        self.blacklist.update(symbols)
    
    def add_to_restricted(self, symbols: List[str]) -> None:
        """添加到限制交易列表"""
        self.restricted_list.update(symbols)
    
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        violations = []
        
        symbol = order.symbol
        
        # 检查黑名单
        if symbol in self.blacklist:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="blacklisted_symbol",
                message=f"{symbol} 在交易黑名单中",
                severity="critical",
                timestamp=order.timestamp
            ))
        
        # 检查限制交易列表
        if symbol in self.restricted_list:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="restricted_symbol",
                message=f"{symbol} 在限制交易列表中",
                severity="warning",
                timestamp=order.timestamp
            ))
        
        # 检查交易时间（可选）
        if self.check_trading_hours and self.trading_hours is not None:
            from datetime import timezone, timedelta

            # 将UTC时间戳转换为中国时区时间（UTC+8）
            utc_time = datetime.fromtimestamp(order.timestamp / 1000, tz=timezone.utc)
            china_time = utc_time.astimezone(timezone(timedelta(hours=8)))
            current_minutes = china_time.hour * 60 + china_time.minute

            # 检查是否在任何一个交易时间段内
            in_trading_hours = False
            if isinstance(self.trading_hours, dict):
                # 单时段格式
                in_trading_hours = self.trading_hours['start'] <= current_minutes <= self.trading_hours['end']
            elif isinstance(self.trading_hours, list):
                # 多时段格式
                for time_period in self.trading_hours:
                    if time_period['start'] <= current_minutes <= time_period['end']:
                        in_trading_hours = True
                        break

            if not in_trading_hours:
                violations.append(RiskViolation(
                    rule_name=self.rule_name,
                    violation_type="outside_trading_hours",
                    message=f"订单时间 {china_time.strftime('%H:%M')} (中国时间) 在交易时间外",
                    severity="error",
                    timestamp=order.timestamp
                ))
        
        return violations


class SignalFrequencyRule(IRiskRule):
    """信号频率限制规则"""
    
    def __init__(self, max_orders_per_hour: int = 10,
                 max_orders_per_symbol_per_hour: int = 3):
        """
        Args:
            max_orders_per_hour: 每小时最大订单数
            max_orders_per_symbol_per_hour: 每股票每小时最大订单数
        """
        self.max_orders_per_hour = max_orders_per_hour
        self.max_orders_per_symbol_per_hour = max_orders_per_symbol_per_hour
        self.order_history: List[Dict] = []
    
    @property
    def rule_name(self) -> str:
        return "SignalFrequency"
    
    def record_order(self, order: OrderEvent) -> None:
        """记录订单历史"""
        self.order_history.append({
            'symbol': order.symbol,
            'timestamp': order.timestamp,
            'side': order.side
        })
        
        # 清理1小时以前的记录
        cutoff_time = order.timestamp - 3600 * 1000  # 1小时前
        self.order_history = [
            h for h in self.order_history if h['timestamp'] > cutoff_time
        ]
    
    def check(self, order: OrderEvent, context: Dict) -> List[RiskViolation]:
        violations = []
        
        symbol = order.symbol
        current_time = order.timestamp
        one_hour_ago = current_time - 3600 * 1000
        
        # 统计过去1小时的订单
        recent_orders = [h for h in self.order_history if h['timestamp'] > one_hour_ago]
        recent_orders_count = len(recent_orders)
        
        # 检查总订单频率
        if recent_orders_count >= self.max_orders_per_hour:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="too_frequent_orders",
                message=f"过去1小时订单数 {recent_orders_count} 超过限制 {self.max_orders_per_hour}",
                severity="warning",
                timestamp=order.timestamp
            ))
        
        # 检查单股票订单频率
        symbol_orders_count = len([h for h in recent_orders if h['symbol'] == symbol])
        if symbol_orders_count >= self.max_orders_per_symbol_per_hour:
            violations.append(RiskViolation(
                rule_name=self.rule_name,
                violation_type="too_frequent_symbol_orders",
                message=f"{symbol} 过去1小时订单数 {symbol_orders_count} 超过限制 {self.max_orders_per_symbol_per_hour}",
                severity="warning",
                timestamp=order.timestamp
            ))
        
        return violations
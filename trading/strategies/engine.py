#!/usr/bin/env python3
"""
策略引擎实现 - 事件驱动的策略管理和路由
"""

from typing import List, Dict, Optional, Set
from events import event_bus, FactorUpdateEvent, SignalEvent
from .interfaces import IStrategy, IStrategyEngine


class StrategyEngine(IStrategyEngine):
    """
    策略引擎具体实现 - 完全事件驱动
    
    职责：
    1. 管理策略注册和因子订阅关系
    2. 监听FactorEvent，路由到相关策略
    3. 收集策略生成的SignalEvent并发布
    4. 管理信号历史记录
    5. 跟踪每个策略的因子就绪状态
    """
    
    def __init__(self):
        self._strategies: Dict[str, IStrategy] = {}
        self._recent_signals: List[SignalEvent] = []
        self._max_signals_history = 1000
        
        # 因子订阅关系: {factor_type: {strategy_name1, strategy_name2}}
        self._factor_subscriptions: Dict[str, Set[str]] = {}
        
        # 策略因子就绪状态跟踪: {strategy_name: {symbol: {factor_type: is_ready}}}
        self._strategy_factor_status: Dict[str, Dict[str, Dict[str, bool]]] = {}
        
        # 订阅FactorUpdateEvent（具体类），策略只关心因子值更新
        event_bus.subscribe(FactorUpdateEvent, self)
        
        print(f"🎯 策略引擎初始化完成")
    
    def register_strategy(self, strategy: IStrategy) -> None:
        """
        注册策略 - 自动订阅策略所需的因子类型
        """
        if not strategy.is_initialized:
            strategy.initialize()
        
        # 注册策略
        self._strategies[strategy.name] = strategy
        
        # 初始化策略因子状态跟踪
        self._strategy_factor_status[strategy.name] = {}
        
        # 解析策略需要的因子类型并建立订阅关系
        required_factors = strategy.get_required_factors()
        for factor_type in required_factors.keys():
            if factor_type not in self._factor_subscriptions:
                self._factor_subscriptions[factor_type] = set()
            self._factor_subscriptions[factor_type].add(strategy.name)
        
        print(f"📋 注册策略: {strategy.name}")
        print(f"   需要因子: {list(required_factors.keys())}")
    
    def unregister_strategy(self, strategy_name: str) -> None:
        """注销策略"""
        strategy = self._strategies.pop(strategy_name, None)
        if strategy:
            # 清理因子订阅关系
            for factor_type, subscribers in self._factor_subscriptions.items():
                subscribers.discard(strategy_name)
            
            strategy.reset()
            print(f"📋 注销策略: {strategy_name}")
    
    def get_strategy(self, name: str) -> Optional[IStrategy]:
        """获取策略"""
        return self._strategies.get(name)
    
    def get_strategies_by_factor(self, factor_type: str) -> List[IStrategy]:
        """获取需要指定因子的所有策略"""
        subscribers = self._factor_subscriptions.get(factor_type, set())
        return [self._strategies[name] for name in subscribers if name in self._strategies]
    
    def route_factor_event(self, event: FactorUpdateEvent) -> List[SignalEvent]:
        """
        路由因子事件到相关策略 - 修复版：区分单因子和多因子策略
        
        Args:
            event: 因子更新事件
            
        Returns:
            生成的信号事件列表
        """
        signals = []
        factor_name = event.factor_name  # 使用具体的因子名称，如 rsi_14
        factor_type = event.factor_type  # 因子类型，如 rsi
        symbol = event.symbol
        
        # 找到订阅该因子类型的所有策略
        # TODO: 未来可以改为精确匹配 factor_name
        interested_strategies = self.get_strategies_by_factor(factor_type)
        
        for strategy in interested_strategies:
            try:
                strategy_name = strategy.name
                required_factors = strategy.get_required_factors()
                
                # 区分单因子和多因子策略
                if len(required_factors) == 1:
                    # 🔧 单因子策略：直接处理，无需状态管理
                    signal = strategy.on_factor_update(event)
                    if signal:
                        signals.append(signal)
                else:
                    # 🔧 多因子策略：需要等所有因子都就绪
                    # 更新该策略的因子状态
                    if symbol not in self._strategy_factor_status[strategy_name]:
                        # 初始化该股票的因子状态
                        self._strategy_factor_status[strategy_name][symbol] = {
                            factor: False for factor in required_factors.keys()
                        }
                    
                    # 标记当前因子为就绪
                    self._strategy_factor_status[strategy_name][symbol][factor_type] = True
                    
                    # 检查该策略在此股票上是否所有因子都就绪
                    symbol_factor_status = self._strategy_factor_status[strategy_name][symbol]
                    all_factors_ready = all(symbol_factor_status.values())
                    
                    if all_factors_ready:
                        # 所有因子就绪，调用策略
                        signal = strategy.on_factor_update(event)
                        
                        if signal:
                            signals.append(signal)
                            
                        # 重置因子状态，等待下一轮完整的因子更新
                        for factor in symbol_factor_status:
                            symbol_factor_status[factor] = False
                    
            except Exception as e:
                print(f"❌ 策略{strategy.name}处理因子{factor_type}更新失败: {e}")
        
        return signals
    
    def get_required_factors(self) -> Dict[str, List[str]]:
        """
        获取所有策略需要的因子类型
        
        Returns:
            因子需求映射: {'rsi': ['strategy1', 'strategy2']}
        """
        result = {}
        for factor_type, subscribers in self._factor_subscriptions.items():
            result[factor_type] = list(subscribers)
        return result
    
    def get_recent_signals(self, count: int = 10) -> List[SignalEvent]:
        """获取最近的信号"""
        return self._recent_signals[-count:] if self._recent_signals else []
    
    async def handle(self, event) -> None:
        """统一事件处理入口"""
        if isinstance(event, FactorUpdateEvent):
            await self._handle_factor_update(event)
        elif isinstance(event, SignalEvent):
            self._handle_signal(event)
    
    async def _handle_factor_update(self, event: FactorUpdateEvent) -> None:
        """
        处理因子更新事件 - 核心路由逻辑
        """
        try:
            # 路由到相关策略并收集信号
            signals = self.route_factor_event(event)
            
            # 发布生成的信号
            for signal in signals:
                await event_bus.publish(signal)
                
        except Exception as e:
            print(f"❌ 处理因子更新事件失败: {e}")
    
    def _handle_signal(self, event: SignalEvent) -> None:
        """收集信号事件"""
        self._recent_signals.append(event)
        
        # 保持历史记录大小
        if len(self._recent_signals) > self._max_signals_history:
            self._recent_signals = self._recent_signals[-self._max_signals_history:]
        
        # 输出信号日志
        print(f"📈 {event.symbol} {event.direction.upper()} "
              f"(强度: {event.strength:.2f})")
    
    def get_subscription_stats(self) -> Dict[str, int]:
        """获取订阅统计信息"""
        stats = {}
        for factor_type, subscribers in self._factor_subscriptions.items():
            stats[factor_type] = len(subscribers)
        return stats
    
    def print_subscription_info(self) -> None:
        """打印订阅信息"""
        print(f"\n📊 策略-因子订阅关系:")
        for factor_type, subscribers in self._factor_subscriptions.items():
            print(f"  {factor_type}: {list(subscribers)}")

        print(f"\n📋 已注册策略: {list(self._strategies.keys())}")

    def clear_all_states(self) -> None:
        """清理所有策略状态，释放内存"""
        total_cleared = 0

        # 清理每个策略的状态
        for strategy_name, strategy in self._strategies.items():
            if hasattr(strategy, 'clear_states'):
                strategy.clear_states()
            elif hasattr(strategy, 'clear_cache'):
                strategy.clear_cache()
                print(f"🧹 {strategy_name} 已清理缓存（无clear_states方法）")
            total_cleared += 1

        # 清理最近信号缓存
        if hasattr(self, '_recent_signals'):
            signals_cleared = len(self._recent_signals)
            self._recent_signals.clear()
            print(f"🧹 策略引擎信号缓存已清理：{signals_cleared}个信号")

        print(f"🧹 策略引擎已清理：{total_cleared}个策略")

    def get_memory_usage(self) -> dict:
        """获取内存使用情况"""
        strategy_memory = {}
        total_memory = 0

        for strategy_name, strategy in self._strategies.items():
            if hasattr(strategy, 'get_memory_usage'):
                usage = strategy.get_memory_usage()
                strategy_memory[strategy_name] = usage
                total_memory += usage.get('estimated_memory_kb', 0)

        return {
            'registered_strategies': len(self._strategies),
            'factor_subscriptions': len(self._factor_subscriptions),
            'strategy_details': strategy_memory,
            'total_estimated_memory_kb': total_memory
        }


# 全局策略引擎实例
strategy_engine = StrategyEngine()
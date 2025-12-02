#!/usr/bin/env python3
"""
回测框架适配器

专门用于将ML策略集成到现有的Ichimoku回测框架中
"""

import sys
import asyncio
from pathlib import Path
import polars as pl
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))

# 导入现有回测框架组件
from market.data.providers.clickhouse import ClickHouseProvider
from trading.portfolio.portfolio_managers import BacktestPortfolioManager
from trading.portfolio.position_sizer import SizingMethod, PercentageSizer
from risk import RiskManager
from trading.execution import BacktestExecutionEngine
from analysis import PerformanceAnalyzer
from backtest import BacktestEngine
from events import event_bus, KlineEvent
from events.base import EventHandler

# 导入ML框架组件
try:
    from ..strategies.ml_strategy_base import MLStrategyBase
    from ..strategies.multi_factor_strategy import MultiFactorStrategy
except ImportError:
    from strategies.ml_strategy_base import MLStrategyBase
    from strategies.multi_factor_strategy import MultiFactorStrategy
from .clickhouse_data_adapter import ClickHouseDataAdapter
from .factor_library_adapter import FactorLibraryAdapter


class BacktestFrameworkAdapter:
    """
    回测框架适配器
    
    将ML策略集成到现有的回测框架中
    """
    
    def __init__(self,
                 clickhouse_host: str = '192.168.2.20',
                 clickhouse_port: int = 8123,
                 clickhouse_username: str = 'default',
                 clickhouse_password: str = 'qIU197346852',
                 clickhouse_database: str = 'test',
                 clickhouse_table: str = 'crypto_spot_history_data_1min'):
        """
        初始化回测框架适配器
        """
        # ClickHouse连接参数
        self.clickhouse_config = {
            'host': clickhouse_host,
            'port': clickhouse_port,
            'username': clickhouse_username,
            'password': clickhouse_password,
            'database': clickhouse_database,
            'table': clickhouse_table
        }
        
        # 初始化适配器组件
        self.data_adapter = ClickHouseDataAdapter(**self.clickhouse_config)
        self.factor_adapter = FactorLibraryAdapter()
        
        # 回测框架组件
        self.provider = None
        self.portfolio_manager = None
        self.risk_manager = None
        self.execution_engine = None
        self.performance_analyzer = None
        self.backtest_engine = None
        
        # ML策略
        self.ml_strategies = {}
        
        # 回测结果
        self.backtest_results = {}
        
    def initialize_backtest_components(self, initial_capital: float = 100000.0) -> bool:
        """初始化回测组件"""
        try:
            print("🏗️ 初始化回测框架组件...")
            
            # 1. 初始化数据源
            self.provider = ClickHouseProvider(**self.clickhouse_config)
            if not self.provider.connect():
                print("❌ ClickHouse数据源连接失败")
                return False
            print("✅ ClickHouse数据源连接成功")
            
            # 2. 初始化投资组合管理器
            self.portfolio_manager = BacktestPortfolioManager(
                initial_cash=initial_capital,
                sizing_method=SizingMethod.PERCENTAGE
            )
            
            # 配置头寸计算器
            self.portfolio_manager.position_sizer.sizer = PercentageSizer(
                max_position_pct=0.95,
                cash_usage_pct=0.95
            )
            
            # 设置风险参数
            self.portfolio_manager.set_risk_parameters(
                min_order_value=10.0,
                max_position_count=10
            )
            print("✅ 投资组合管理器初始化完成")
            
            # 3. 初始化风险管理器
            self.risk_manager = RiskManager()
            print("✅ 风险管理器初始化完成")
            
            # 4. 初始化执行引擎
            self.execution_engine = BacktestExecutionEngine()
            print("✅ 执行引擎初始化完成")
            
            # 5. 初始化绩效分析器
            self.performance_analyzer = PerformanceAnalyzer(initial_capital=initial_capital)
            event_bus.subscribe(KlineEvent, self.performance_analyzer)
            
            # 设置关联
            self.portfolio_manager._performance_analyzer = self.performance_analyzer
            print("✅ 绩效分析器初始化完成")
            
            # 6. 初始化回测引擎
            self.backtest_engine = BacktestEngine()
            print("✅ 回测引擎初始化完成")
            
            return True
            
        except Exception as e:
            print(f"❌ 回测组件初始化失败: {e}")
            return False
    
    def create_ml_strategy_from_model(self, 
                                     strategy_name: str,
                                     model_path: str,
                                     feature_columns: List[str],
                                     prediction_threshold: float = 0.6) -> Optional[MLStrategyBase]:
        """
        从训练好的模型创建ML策略
        
        Args:
            strategy_name: 策略名称
            model_path: 模型文件路径
            feature_columns: 特征列名列表
            prediction_threshold: 预测阈值
            
        Returns:
            ML策略实例
        """
        try:
            strategy = MLStrategyBase(
                name=strategy_name,
                model_path=model_path,
                feature_columns=feature_columns,
                prediction_threshold=prediction_threshold,
                position_size=0.1
            )
            
            # 初始化策略
            strategy.initialize()
            
            # 缓存策略
            self.ml_strategies[strategy_name] = strategy
            
            print(f"✅ 创建ML策略: {strategy_name}")
            return strategy
            
        except Exception as e:
            print(f"❌ 创建ML策略失败: {e}")
            return None
    
    def create_multi_factor_ml_strategy(self, 
                                       strategy_name: str,
                                       model_configs: List[Dict[str, Any]],
                                       combination_method: str = 'weighted_average',
                                       top_k_selection: int = 5) -> Optional[MultiFactorStrategy]:
        """
        创建多因子ML策略
        
        Args:
            strategy_name: 策略名称
            model_configs: 模型配置列表
            combination_method: 信号组合方法
            top_k_selection: 选择股票数量
            
        Returns:
            多因子策略实例
        """
        try:
            strategy = MultiFactorStrategy(
                name=strategy_name,
                model_configs=model_configs,
                combination_method=combination_method,
                rebalance_frequency='daily',
                top_k_selection=top_k_selection
            )
            
            # 初始化策略
            strategy.initialize()
            
            # 缓存策略
            self.ml_strategies[strategy_name] = strategy
            
            print(f"✅ 创建多因子ML策略: {strategy_name}")
            return strategy
            
        except Exception as e:
            print(f"❌ 创建多因子ML策略失败: {e}")
            return None
    
    def setup_factor_calculation(self, 
                                symbols: List[str],
                                factor_configs: Dict[str, Dict[str, Any]]) -> bool:
        """
        设置因子计算
        
        Args:
            symbols: 交易对列表
            factor_configs: 因子配置
            
        Returns:
            是否设置成功
        """
        try:
            print(f"🔧 设置因子计算...")
            print(f"   交易对: {symbols}")
            print(f"   因子数量: {len(factor_configs)}")
            
            # 创建因子实例
            factor_instances = self.factor_adapter.create_factor_set(factor_configs)
            
            if not factor_instances:
                print("❌ 没有创建成功的因子实例")
                return False
            
            # 创建因子计算事件处理器
            class FactorCalculationHandler(EventHandler):
                def __init__(self, factor_instances, ml_strategies):
                    self.factor_instances = factor_instances
                    self.ml_strategies = ml_strategies
                
                def can_handle(self, event):
                    return isinstance(event, KlineEvent)
                
                async def handle(self, event):
                    # 计算所有因子
                    for factor_name, factor_instance in self.factor_instances.items():
                        try:
                            value = factor_instance.calculate(event.symbol, event)
                            
                            # 将因子值传递给ML策略
                            for strategy in self.ml_strategies.values():
                                if factor_name in strategy.feature_columns:
                                    strategy.update_feature_buffer(event.symbol, factor_name, value)
                        except Exception as e:
                            # 静默处理因子计算错误
                            pass
            
            # 注册因子计算处理器
            factor_handler = FactorCalculationHandler(factor_instances, self.ml_strategies)
            event_bus.subscribe(KlineEvent, factor_handler)
            
            print("✅ 因子计算设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 因子计算设置失败: {e}")
            return False
    
    async def run_ml_backtest(self, 
                             symbols: List[str],
                             start_time: str,
                             end_time: str,
                             strategy_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        运行ML策略回测
        
        Args:
            symbols: 交易对列表
            start_time: 开始时间
            end_time: 结束时间
            strategy_names: 要运行的策略名称列表，None表示运行所有策略
            
        Returns:
            回测结果
        """
        if not self.backtest_engine:
            print("❌ 回测引擎未初始化")
            return {}
        
        if strategy_names is None:
            strategy_names = list(self.ml_strategies.keys())
        
        if not strategy_names:
            print("❌ 没有可运行的ML策略")
            return {}
        
        print(f"🚀 开始ML策略回测...")
        print(f"   交易对: {symbols}")
        print(f"   时间范围: {start_time} ~ {end_time}")
        print(f"   策略: {strategy_names}")
        
        try:
            # 设置回测参数
            resolutions = ['1min']
            success = await self.backtest_engine.initialize(
                provider=self.provider,
                symbols=symbols,
                start_time=start_time,
                end_time=end_time,
                resolutions=resolutions,
                timezone='UTC'
            )
            
            if not success:
                print("❌ 回测引擎初始化失败")
                return {}
            
            # 创建监控器
            monitor = self._create_backtest_monitor()
            
            # 注册事件监听
            self._register_event_handlers(monitor)
            
            # 运行回测
            print("⏳ 回测运行中...")
            await self.backtest_engine.run()
            
            # 收集结果
            results = self._collect_backtest_results(monitor)
            
            print("✅ ML策略回测完成")
            return results
            
        except Exception as e:
            print(f"❌ 回测运行失败: {e}")
            return {}
    
    def _create_backtest_monitor(self):
        """创建回测监控器"""
        class MLBacktestMonitor(EventHandler):
            def __init__(self):
                self.kline_count = 0
                self.signal_count = 0
                self.order_count = 0
                self.fill_count = 0
                self.strategy_signals = {}
                
            def can_handle(self, event):
                return True
            
            async def handle(self, event):
                if isinstance(event, KlineEvent):
                    self.kline_count += 1
                    
                    # 每1000个K线打印进度
                    if self.kline_count % 1000 == 0:
                        print(f"📊 回测进度: {self.kline_count:,} K线")
                
                from events.trading import SignalEvent, OrderEvent, FillEvent
                if isinstance(event, SignalEvent):
                    self.signal_count += 1
                    strategy_name = getattr(event, 'strategy_name', 'Unknown')
                    
                    if strategy_name not in self.strategy_signals:
                        self.strategy_signals[strategy_name] = 0
                    self.strategy_signals[strategy_name] += 1
                    
                    print(f"🔔 ML信号 #{self.signal_count}: {strategy_name} - {event.symbol}")
                
                elif isinstance(event, OrderEvent):
                    self.order_count += 1
                
                elif isinstance(event, FillEvent):
                    self.fill_count += 1
        
        return MLBacktestMonitor()
    
    def _register_event_handlers(self, monitor):
        """注册事件处理器"""
        # 注册监控器
        event_bus.subscribe(KlineEvent, monitor)
        
        from events.trading import SignalEvent, OrderEvent, FillEvent
        event_bus.subscribe(SignalEvent, monitor)
        event_bus.subscribe(OrderEvent, monitor)
        event_bus.subscribe(FillEvent, monitor)
        
        # 注册ML策略
        for strategy in self.ml_strategies.values():
            event_bus.subscribe(KlineEvent, strategy)
    
    def _collect_backtest_results(self, monitor) -> Dict[str, Any]:
        """收集回测结果"""
        # 获取投资组合最终状态
        portfolio_summary = self.portfolio_manager.get_portfolio_summary()
        performance_metrics = self.portfolio_manager.get_performance_metrics()
        
        # 获取绩效分析结果
        final_metrics = self.performance_analyzer.get_current_metrics()
        
        # 整理结果
        results = {
            'event_stats': {
                'kline_count': monitor.kline_count,
                'signal_count': monitor.signal_count,
                'order_count': monitor.order_count,
                'fill_count': monitor.fill_count
            },
            'strategy_signals': monitor.strategy_signals,
            'portfolio_summary': portfolio_summary,
            'performance_metrics': performance_metrics,
            'final_metrics': final_metrics,
            'ml_strategy_info': {}
        }
        
        # 收集ML策略信息
        for strategy_name, strategy in self.ml_strategies.items():
            results['ml_strategy_info'][strategy_name] = {
                'model_info': strategy.get_model_info(),
                'prediction_stats': strategy.get_prediction_stats(),
                'feature_importance': strategy.get_feature_importance()
            }
        
        return results
    
    def generate_ml_backtest_report(self, results: Dict[str, Any]) -> str:
        """生成ML回测报告"""
        from analysis.report_manager import ReportManager, ReportMode
        
        try:
            # 创建报告管理器
            report_manager = ReportManager(mode=ReportMode.BACKTEST)
            report_manager.register_data_source('performance', self.performance_analyzer)
            report_manager.register_data_source('backtest_engine', self.backtest_engine)
            report_manager.set_data_frequency('1min')
            
            # 生成报告
            report_path = report_manager.generate_report()
            
            # 添加ML特定信息到报告
            self._append_ml_info_to_report(report_path, results)
            
            print(f"📊 ML回测报告已生成: {report_path}")
            return report_path
            
        except Exception as e:
            print(f"❌ 生成报告失败: {e}")
            return ""
    
    def _append_ml_info_to_report(self, report_path: str, results: Dict[str, Any]):
        """在报告中添加ML特定信息"""
        try:
            # 读取现有报告
            with open(report_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 添加ML策略信息
            ml_section = "\\n\\n## ML策略分析\\n\\n"
            
            # 策略信号统计
            ml_section += "### 策略信号统计\\n\\n"
            for strategy_name, signal_count in results['strategy_signals'].items():
                ml_section += f"- {strategy_name}: {signal_count} 个信号\\n"
            
            # 模型信息
            ml_section += "\\n### 模型信息\\n\\n"
            for strategy_name, info in results['ml_strategy_info'].items():
                model_info = info['model_info']
                ml_section += f"**{strategy_name}**\\n"
                ml_section += f"- 模型加载: {'✅' if model_info['model_loaded'] else '❌'}\\n"
                ml_section += f"- 特征数量: {model_info['feature_count']}\\n"
                ml_section += f"- 预测阈值: {model_info['prediction_threshold']}\\n"
                
                # 预测统计
                pred_stats = info['prediction_stats']
                if pred_stats['count'] > 0:
                    ml_section += f"- 预测次数: {pred_stats['count']}\\n"
                    ml_section += f"- 预测均值: {pred_stats['mean']:.4f}\\n"
                
                ml_section += "\\n"
            
            # 写回文件
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(content + ml_section)
                
        except Exception as e:
            print(f"⚠️ 添加ML信息到报告失败: {e}")
    
    def cleanup(self):
        """清理资源"""
        print("🧹 清理系统资源...")
        
        # 清理分析器
        if self.performance_analyzer:
            self.performance_analyzer.clear_data()
        
        # 清理事件总线
        event_bus.clear_history()
        
        # 重置ML策略
        for strategy in self.ml_strategies.values():
            strategy.reset_state()
        
        # 停止回测引擎
        if self.backtest_engine:
            self.backtest_engine.stop()
        
        # 断开数据库连接
        if self.provider:
            self.provider.disconnect()
        
        if self.data_adapter:
            self.data_adapter.disconnect()
        
        print("✅ 资源清理完成")


async def main():
    """测试回测框架适配器"""
    print("🧪 测试回测框架适配器...")
    
    # 创建适配器
    adapter = BacktestFrameworkAdapter()
    
    # 初始化回测组件
    if not adapter.initialize_backtest_components():
        print("❌ 回测组件初始化失败")
        return
    
    # 连接数据源
    if not adapter.data_adapter.connect():
        print("❌ 数据源连接失败")
        return
    
    print("✅ 回测框架适配器测试通过")
    
    # 清理资源
    adapter.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
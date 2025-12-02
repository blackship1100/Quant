#!/usr/bin/env python3
"""
LightGBM机器学习框架与现有回测框架集成示例

展示如何将ML策略集成到现有的事件驱动回测框架中
"""

import sys
from pathlib import Path
import polars as pl
from typing import Dict, List, Any
from datetime import datetime, timedelta

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent))

# 导入现有回测框架
from backtest.backtest_engine import BacktestEngine
from market.data.providers.csv_reader import CSVDataProvider
from market.factors.engine import FactorEngine
from market.factors.registry import FactorRegistry
from trading.strategies.engine import StrategyEngine
from trading.execution.execution_engine import ExecutionEngine
from trading.portfolio.portfolio_manager import PortfolioManager
from analysis.performance_analyzer import PerformanceAnalyzer

# 导入ML框架
from ml_lightgbm.strategies.ml_strategy_base import MLStrategyBase
from ml_lightgbm.strategies.multi_factor_strategy import MultiFactorStrategy
from ml_lightgbm.experiments.quick_start import QuickStart


class MLBacktestIntegration:
    """
    ML框架与回测框架集成
    
    演示如何将训练好的LightGBM模型集成到现有回测系统中
    """
    
    def __init__(self, data_path: str = "/home/jovyan/work/lxk/quant/crypto_download"):
        self.data_path = data_path
        
        # 初始化回测组件
        self.data_provider = CSVDataProvider(data_path)
        self.factor_registry = FactorRegistry()
        self.factor_engine = FactorEngine()
        self.strategy_engine = StrategyEngine()
        self.execution_engine = ExecutionEngine()
        self.portfolio_manager = PortfolioManager(initial_capital=100000)
        self.backtest_engine = BacktestEngine()
        self.performance_analyzer = PerformanceAnalyzer()
        
        # ML组件
        self.quick_start = QuickStart(data_path)
        self.trained_models = {}
        
    def train_ml_models(self, 
                       symbols: List[str] = ['BTCUSDT'],
                       days: int = 180,
                       task_types: List[str] = ['classification']) -> Dict[str, Any]:
        """
        训练ML模型
        
        Args:
            symbols: 交易对列表
            days: 训练数据天数
            task_types: 任务类型列表
            
        Returns:
            训练结果
        """
        print("🤖 开始训练ML模型...")
        
        training_results = {}
        
        for task_type in task_types:
            print(f"\n训练 {task_type} 模型...")
            
            # 使用快速开始训练模型
            result = self.quick_start.run_quick_experiment(
                symbols=symbols,
                days=days,
                task_type=task_type,
                optimize=True,
                max_evals=30
            )
            
            if 'error' not in result:
                training_results[task_type] = result
                self.trained_models[task_type] = {
                    'model_path': result['model_path'],
                    'metadata': result.get('data_info', {}),
                    'performance': result.get('evaluation', {})
                }
                print(f"✅ {task_type} 模型训练完成")
            else:
                print(f"❌ {task_type} 模型训练失败: {result['error']}")
        
        return training_results
    
    def create_ml_strategy(self, 
                          strategy_name: str,
                          task_type: str = 'classification',
                          model_path: Optional[str] = None) -> MLStrategyBase:
        """
        创建ML策略
        
        Args:
            strategy_name: 策略名称
            task_type: 任务类型
            model_path: 模型路径
            
        Returns:
            ML策略实例
        """
        if model_path is None and task_type in self.trained_models:
            model_path = self.trained_models[task_type]['model_path']
        
        if model_path is None:
            raise ValueError(f"未找到 {task_type} 模型路径")
        
        # 创建ML策略
        strategy = MLStrategyBase(
            name=strategy_name,
            model_path=model_path,
            prediction_threshold=0.6,
            position_size=0.1
        )
        
        return strategy
    
    def create_multi_factor_strategy(self, 
                                   strategy_name: str = "MultiFactorML") -> MultiFactorStrategy:
        """
        创建多因子ML策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            多因子策略实例
        """
        # 构建模型配置
        model_configs = []
        
        for task_type, model_info in self.trained_models.items():
            config = {
                'name': f'{task_type}_model',
                'model_path': model_info['model_path'],
                'feature_columns': model_info['metadata'].get('selected_features', []),
                'threshold': 0.6,
                'weight': 1.0 / len(self.trained_models),  # 等权重
                'task_type': task_type
            }
            model_configs.append(config)
        
        if not model_configs:
            raise ValueError("没有可用的训练模型")
        
        # 创建多因子策略
        strategy = MultiFactorStrategy(
            name=strategy_name,
            model_configs=model_configs,
            combination_method='weighted_average',
            rebalance_frequency='daily',
            top_k_selection=5
        )
        
        return strategy
    
    def setup_backtest_environment(self, 
                                  symbols: List[str],
                                  start_date: str,
                                  end_date: str) -> None:
        """
        设置回测环境
        
        Args:
            symbols: 交易对列表
            start_date: 开始日期
            end_date: 结束日期
        """
        print("⚙️ 设置回测环境...")
        
        # 1. 注册基础因子
        self._register_basic_factors()
        
        # 2. 配置数据源
        for symbol in symbols:
            self.data_provider.add_symbol(symbol)
        
        # 3. 设置回测参数
        self.backtest_engine.set_date_range(start_date, end_date)
        self.backtest_engine.set_symbols(symbols)
        
        # 4. 连接组件
        self._connect_components()
        
        print("✅ 回测环境设置完成")
    
    def _register_basic_factors(self) -> None:
        """注册基础因子"""
        try:
            # 注册常用因子
            from market.factors.library.rsi import RSI
            from market.factors.library.sma import SMA
            from market.factors.library.macd import MACD
            
            self.factor_registry.register('rsi', RSI)
            self.factor_registry.register('sma', SMA) 
            self.factor_registry.register('macd', MACD)
            
            print("✅ 基础因子注册完成")
        except ImportError as e:
            print(f"⚠️ 因子注册失败: {e}")
    
    def _connect_components(self) -> None:
        """连接回测组件"""
        # 设置事件流
        self.backtest_engine.set_data_provider(self.data_provider)
        self.backtest_engine.set_factor_engine(self.factor_engine)
        self.backtest_engine.set_strategy_engine(self.strategy_engine)
        self.backtest_engine.set_execution_engine(self.execution_engine)
        self.backtest_engine.set_portfolio_manager(self.portfolio_manager)
    
    def run_ml_backtest(self, 
                       symbols: List[str] = ['BTCUSDT'],
                       start_date: str = '2024-01-01',
                       end_date: str = '2024-06-30',
                       strategy_type: str = 'single') -> Dict[str, Any]:
        """
        运行ML策略回测
        
        Args:
            symbols: 交易对列表
            start_date: 开始日期
            end_date: 结束日期
            strategy_type: 策略类型 ('single', 'multi')
            
        Returns:
            回测结果
        """
        print(f"🚀 开始ML策略回测: {strategy_type}")
        
        # 1. 设置回测环境
        self.setup_backtest_environment(symbols, start_date, end_date)
        
        # 2. 创建并注册策略
        if strategy_type == 'single':
            # 单模型策略
            if 'classification' in self.trained_models:
                strategy = self.create_ml_strategy('MLClassification', 'classification')
                self.strategy_engine.register_strategy(strategy)
                print("✅ 注册单模型分类策略")
            else:
                raise ValueError("没有可用的分类模型")
                
        elif strategy_type == 'multi':
            # 多因子策略
            strategy = self.create_multi_factor_strategy('MultiFactorML')
            self.strategy_engine.register_strategy(strategy)
            print("✅ 注册多因子策略")
        
        # 3. 配置因子
        self._configure_factors(symbols)
        
        # 4. 运行回测
        print("🔄 执行回测...")
        self.backtest_engine.run()
        
        # 5. 分析结果
        print("📊 分析回测结果...")
        results = self._analyze_backtest_results()
        
        print("✅ ML策略回测完成")
        return results
    
    def _configure_factors(self, symbols: List[str]) -> None:
        """配置因子计算"""
        # 为每个交易对配置因子
        for symbol in symbols:
            # RSI
            rsi_14 = self.factor_registry.create('rsi', period=14)
            rsi_7 = self.factor_registry.create('rsi', period=7)
            
            # SMA
            sma_20 = self.factor_registry.create('sma', period=20)
            sma_50 = self.factor_registry.create('sma', period=50)
            
            # 注册到因子引擎
            self.factor_engine.add_factor(symbol, 'rsi_14', rsi_14)
            self.factor_engine.add_factor(symbol, 'rsi_7', rsi_7)
            self.factor_engine.add_factor(symbol, 'sma_20', sma_20)
            self.factor_engine.add_factor(symbol, 'sma_50', sma_50)
    
    def _analyze_backtest_results(self) -> Dict[str, Any]:
        """分析回测结果"""
        # 获取组合表现
        portfolio_value = self.portfolio_manager.get_portfolio_value_history()
        trades = self.portfolio_manager.get_trade_history()
        positions = self.portfolio_manager.get_position_history()
        
        # 计算性能指标
        performance_metrics = self.performance_analyzer.calculate_metrics(
            portfolio_value, trades
        )
        
        # 生成报告
        report = self.performance_analyzer.generate_report(
            performance_metrics, trades, positions
        )
        
        results = {
            'portfolio_value': portfolio_value,
            'trades': trades,
            'positions': positions,
            'performance_metrics': performance_metrics,
            'report': report
        }
        
        return results
    
    def compare_strategies(self, 
                          symbols: List[str] = ['BTCUSDT'],
                          start_date: str = '2024-01-01',
                          end_date: str = '2024-06-30') -> Dict[str, Any]:
        """
        比较不同策略的表现
        
        Args:
            symbols: 交易对列表
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            策略比较结果
        """
        print("🔍 开始策略比较...")
        
        comparison_results = {}
        
        # 测试单模型策略
        if 'classification' in self.trained_models:
            print("\\n测试单模型分类策略...")
            single_results = self.run_ml_backtest(
                symbols, start_date, end_date, 'single'
            )
            comparison_results['single_classification'] = single_results
        
        # 测试多因子策略
        if len(self.trained_models) > 1:
            print("\\n测试多因子策略...")
            multi_results = self.run_ml_backtest(
                symbols, start_date, end_date, 'multi'
            )
            comparison_results['multi_factor'] = multi_results
        
        # 生成比较报告
        self._generate_comparison_report(comparison_results)
        
        return comparison_results
    
    def _generate_comparison_report(self, comparison_results: Dict[str, Any]) -> None:
        """生成策略比较报告"""
        print("\\n" + "="*60)
        print("📊 策略比较报告")
        print("="*60)
        
        for strategy_name, results in comparison_results.items():
            print(f"\\n🎯 {strategy_name.upper()}:")
            
            metrics = results.get('performance_metrics', {})
            
            # 关键指标
            total_return = metrics.get('total_return', 0) * 100
            sharpe_ratio = metrics.get('sharpe_ratio', 0)
            max_drawdown = metrics.get('max_drawdown', 0) * 100
            win_rate = metrics.get('win_rate', 0) * 100
            
            print(f"   总收益率: {total_return:+.2f}%")
            print(f"   夏普比率: {sharpe_ratio:.2f}")
            print(f"   最大回撤: {max_drawdown:.2f}%")
            print(f"   胜率: {win_rate:.1f}%")
            
            # 交易统计
            trades = results.get('trades', [])
            print(f"   交易次数: {len(trades)}")
        
        print("\\n" + "="*60)
    
    def run_full_pipeline(self, 
                         symbols: List[str] = ['BTCUSDT'],
                         training_days: int = 180,
                         backtest_start: str = '2024-01-01',
                         backtest_end: str = '2024-06-30') -> Dict[str, Any]:
        """
        运行完整的ML量化流水线
        
        Args:
            symbols: 交易对列表
            training_days: 训练数据天数
            backtest_start: 回测开始日期
            backtest_end: 回测结束日期
            
        Returns:
            完整流水线结果
        """
        print("🚀 运行完整ML量化流水线...")
        
        pipeline_results = {}
        
        try:
            # 1. 训练ML模型
            print("\\n📚 步骤1: 训练ML模型...")
            training_results = self.train_ml_models(
                symbols=symbols,
                days=training_days,
                task_types=['classification']
            )
            pipeline_results['training'] = training_results
            
            # 2. 策略回测
            print("\\n🔄 步骤2: 策略回测...")
            backtest_results = self.run_ml_backtest(
                symbols=symbols,
                start_date=backtest_start,
                end_date=backtest_end,
                strategy_type='single'
            )
            pipeline_results['backtest'] = backtest_results
            
            # 3. 结果总结
            print("\\n📊 步骤3: 结果总结...")
            self._print_pipeline_summary(pipeline_results)
            
            print("\\n✅ 完整流水线执行完成!")
            
        except Exception as e:
            print(f"\\n❌ 流水线执行失败: {e}")
            import traceback
            traceback.print_exc()
            pipeline_results['error'] = str(e)
        
        return pipeline_results
    
    def _print_pipeline_summary(self, results: Dict[str, Any]) -> None:
        """打印流水线总结"""
        print("\\n" + "="*50)
        print("🎯 ML量化流水线总结")
        print("="*50)
        
        # 训练结果
        training = results.get('training', {})
        if training:
            print("\\n📚 模型训练:")
            for task_type, result in training.items():
                eval_results = result.get('evaluation', {})
                if task_type == 'classification':
                    acc = eval_results.get('accuracy', 0)
                    auc = eval_results.get('roc_auc', 0)
                    print(f"   {task_type}: 准确率={acc:.1%}, AUC={auc:.3f}")
                else:
                    r2 = eval_results.get('r2', 0)
                    print(f"   {task_type}: R²={r2:.3f}")
        
        # 回测结果
        backtest = results.get('backtest', {})
        if backtest:
            print("\\n🔄 策略回测:")
            metrics = backtest.get('performance_metrics', {})
            total_return = metrics.get('total_return', 0) * 100
            sharpe_ratio = metrics.get('sharpe_ratio', 0)
            max_drawdown = metrics.get('max_drawdown', 0) * 100
            
            print(f"   总收益率: {total_return:+.2f}%")
            print(f"   夏普比率: {sharpe_ratio:.2f}")
            print(f"   最大回撤: {max_drawdown:.2f}%")
        
        print("\\n" + "="*50)


def main():
    """主函数 - 演示完整的集成流程"""
    print("🎉 LightGBM机器学习量化交易 - 集成示例")
    print("="*60)
    
    # 创建集成实例
    integration = MLBacktestIntegration()
    
    # 运行完整流水线
    results = integration.run_full_pipeline(
        symbols=['BTCUSDT'],
        training_days=90,  # 减少训练天数以便快速测试
        backtest_start='2024-01-01',
        backtest_end='2024-03-31'  # 减少回测时间
    )
    
    # 显示结果
    if 'error' not in results:
        print("\\n🎉 集成示例完成!")
        print("这个示例展示了如何将LightGBM模型集成到现有的回测框架中")
    else:
        print(f"\\n❌ 集成示例失败: {results['error']}")


if __name__ == "__main__":
    main()
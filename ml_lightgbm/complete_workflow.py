#!/usr/bin/env python3
"""
完整的ML量化工作流程

专门为你的环境定制：
1. 使用converted_factors_v3因子库
2. 连接ClickHouse数据库
3. 集成现有回测框架
4. BTC和ETH的1分钟数据
"""

import sys
import asyncio
from pathlib import Path
import polars as pl
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import warnings
import traceback

warnings.filterwarnings('ignore')

# 添加路径
sys.path.append(str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent))

# 导入适配器
from adapters.factor_library_adapter import FactorLibraryAdapter
from adapters.clickhouse_data_adapter import ClickHouseDataAdapter
from adapters.backtest_framework_adapter import BacktestFrameworkAdapter

# 导入ML框架
from data.dataset_builder import DatasetBuilder
from data.label_generator import LabelType
from models.lgb_trainer import LGBTrainer
from models.hyperopt_optimizer import HyperoptOptimizer
from models.model_evaluator import ModelEvaluator


class MLQuantWorkflow:
    """
    完整的ML量化工作流程
    
    集成你的因子库、ClickHouse数据和回测框架
    """
    
    def __init__(self):
        """初始化工作流程"""
        print("🚀 初始化ML量化工作流程...")
        
        # 初始化适配器
        self.factor_adapter = FactorLibraryAdapter()
        self.data_adapter = ClickHouseDataAdapter()
        self.backtest_adapter = BacktestFrameworkAdapter()
        
        # 初始化ML组件
        self.trainer = None
        self.optimizer = None
        self.evaluator = ModelEvaluator()
        
        # 工作流程状态
        self.workflow_results = {}
        self.trained_models = {}
        
        print("✅ ML量化工作流程初始化完成")
    
    async def run_complete_workflow(self, 
                                  symbols: List[str] = ['BTCUSDT', 'ETHUSDT'],
                                  training_days: int = 30,
                                  backtest_days: int = 7,
                                  factor_count: int = 20,
                                  task_type: str = 'classification') -> Dict[str, Any]:
        """
        运行完整的ML量化工作流程
        
        Args:
            symbols: 交易对列表
            training_days: 训练数据天数
            backtest_days: 回测天数
            factor_count: 使用的因子数量
            task_type: 任务类型
            
        Returns:
            完整工作流程结果
        """
        workflow_name = f"workflow_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        print(f"🎯 开始完整ML量化工作流程: {workflow_name}")
        print(f"   交易对: {symbols}")
        print(f"   训练天数: {training_days}")
        print(f"   回测天数: {backtest_days}")
        print(f"   因子数量: {factor_count}")
        print(f"   任务类型: {task_type}")
        
        results = {'workflow_name': workflow_name}
        
        try:
            # 步骤1: 数据准备和因子计算
            print(f"\\n📊 步骤1: 数据准备和因子计算...")
            data_results = await self._prepare_data_and_factors(
                symbols, training_days, factor_count
            )
            results['data_preparation'] = data_results
            
            if not data_results.get('success', False):
                print("❌ 数据准备失败")
                return results
            
            # 步骤2: 标签生成和数据预处理
            print(f"\\n🎯 步骤2: 标签生成和数据预处理...")
            preprocessing_results = self._generate_labels_and_preprocess(
                data_results['ml_dataset'], task_type
            )
            results['preprocessing'] = preprocessing_results
            
            if not preprocessing_results.get('success', False):
                print("❌ 数据预处理失败")
                return results
            
            # 步骤3: 模型训练和优化
            print(f"\\n🤖 步骤3: 模型训练和优化...")
            training_results = await self._train_and_optimize_model(
                preprocessing_results['processed_data'],
                preprocessing_results['target_column'],
                preprocessing_results['feature_columns'],
                task_type
            )
            results['training'] = training_results
            
            if not training_results.get('success', False):
                print("❌ 模型训练失败")
                return results
            
            # 步骤4: 策略回测
            print(f"\\n📈 步骤4: 策略回测...")
            backtest_results = await self._run_strategy_backtest(
                symbols, backtest_days, training_results
            )
            results['backtest'] = backtest_results
            
            # 步骤5: 结果分析和报告
            print(f"\\n📋 步骤5: 结果分析和报告...")
            analysis_results = self._analyze_and_report(results)
            results['analysis'] = analysis_results
            
            results['success'] = True
            print(f"\\n✅ 完整ML量化工作流程完成!")
            
        except Exception as e:
            print(f"\\n❌ 工作流程执行失败: {e}")
            traceback.print_exc()
            results['error'] = str(e)
            results['success'] = False
        
        finally:
            # 清理资源
            self._cleanup_resources()
        
        self.workflow_results[workflow_name] = results
        return results
    
    async def _prepare_data_and_factors(self, 
                                       symbols: List[str], 
                                       training_days: int,
                                       factor_count: int) -> Dict[str, Any]:
        """准备数据和计算因子"""
        try:
            # 连接ClickHouse
            if not self.data_adapter.connect():
                return {'success': False, 'error': 'ClickHouse连接失败'}
            
            # 获取可用交易对
            available_symbols = self.data_adapter.get_available_symbols()
            print(f"   可用交易对: {len(available_symbols)} 个")
            
            # 过滤有效交易对
            valid_symbols = [s for s in symbols if s in available_symbols]
            if not valid_symbols:
                return {'success': False, 'error': '没有有效的交易对'}
            
            print(f"   有效交易对: {valid_symbols}")
            
            # 计算时间范围
            end_time = datetime.now() - timedelta(days=1)  # 避免不完整的当天数据
            start_time = end_time - timedelta(days=training_days)
            
            start_time_str = start_time.strftime('%Y-%m-%d %H:%M:%S')
            end_time_str = end_time.strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"   数据时间范围: {start_time_str} ~ {end_time_str}")
            
            # 创建ML数据集（包含因子计算）
            ml_dataset = self.data_adapter.create_ml_dataset(
                symbols=valid_symbols,
                start_time=start_time_str,
                end_time=end_time_str,
                factor_count=factor_count,
                max_records_per_symbol=5000  # 限制数据量
            )
            
            if ml_dataset is None or ml_dataset.is_empty():
                return {'success': False, 'error': 'ML数据集创建失败'}
            
            print(f"   ✅ ML数据集创建成功: {ml_dataset.shape}")
            
            # 导出数据集
            dataset_path = f"/home/jovyan/work/lxk/quant/ml_lightgbm/results/datasets/clickhouse_dataset_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            self.data_adapter.export_dataset(ml_dataset, dataset_path)
            
            return {
                'success': True,
                'ml_dataset': ml_dataset,
                'valid_symbols': valid_symbols,
                'dataset_path': dataset_path,
                'time_range': (start_time_str, end_time_str),
                'factor_count': factor_count
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _generate_labels_and_preprocess(self, 
                                       ml_dataset: pl.DataFrame,
                                       task_type: str) -> Dict[str, Any]:
        """生成标签和预处理数据"""
        try:
            from data.label_generator import LabelGenerator
            from data.data_preprocessor import DataPreprocessor
            
            # 生成标签
            label_generator = LabelGenerator()
            
            # 为每个交易对分别生成标签
            labeled_datasets = []
            
            for symbol in ml_dataset['symbol'].unique():
                symbol_data = ml_dataset.filter(pl.col('symbol') == symbol)
                
                # 生成标签
                if task_type == 'classification':
                    labeled_data = label_generator.generate_all_labels(
                        symbol_data,
                        price_col='close',
                        forward_periods=[1, 3],  # 减少前瞻期数
                        label_types=[LabelType.BINARY_RETURN]
                    )
                    target_column = 'label_binary_1d'
                else:
                    labeled_data = label_generator.generate_all_labels(
                        symbol_data,
                        price_col='close',
                        forward_periods=[1, 3],
                        label_types=[LabelType.REGRESSION]
                    )
                    target_column = 'return_1d'
                
                labeled_datasets.append(labeled_data)
            
            # 合并所有标签数据
            combined_labeled = pl.concat(labeled_datasets)
            
            # 清理标签
            combined_labeled = label_generator.clean_labels(combined_labeled)
            
            print(f"   标签生成完成: {combined_labeled.shape}")
            
            # 数据预处理
            preprocessor = DataPreprocessor()
            
            # 简化的预处理流程
            processed_data = preprocessor.preprocess_pipeline(
                combined_labeled,
                target_column=target_column,
                steps=['missing', 'normalize']  # 简化预处理步骤
            )
            
            # 获取特征列
            feature_columns = [col for col in processed_data.columns 
                             if col not in [target_column, 'timestamp', 'symbol'] and
                             col not in ['open', 'high', 'low', 'close', 'volume'] and
                             not col.startswith('label_') and not col.startswith('return_')]
            
            print(f"   数据预处理完成: {processed_data.shape}")
            print(f"   特征列数量: {len(feature_columns)}")
            print(f"   目标列: {target_column}")
            
            return {
                'success': True,
                'processed_data': processed_data,
                'target_column': target_column,
                'feature_columns': feature_columns,
                'label_generator': label_generator,
                'preprocessor': preprocessor
            }
            
        except Exception as e:
            print(f"❌ 标签生成和预处理失败: {e}")
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    async def _train_and_optimize_model(self, 
                                       processed_data: pl.DataFrame,
                                       target_column: str,
                                       feature_columns: List[str],
                                       task_type: str) -> Dict[str, Any]:
        """训练和优化模型"""
        try:
            # 数据分割
            from data.label_generator import LabelGenerator
            label_generator = LabelGenerator()
            
            train_df, val_df, test_df = label_generator.split_by_time(
                processed_data, train_ratio=0.7, val_ratio=0.15
            )
            
            print(f"   数据分割: 训练={len(train_df)}, 验证={len(val_df)}, 测试={len(test_df)}")
            
            # 初始化训练器
            self.trainer = LGBTrainer(task_type)
            
            # 超参数优化（快速版本）
            print("   开始超参数优化...")
            self.optimizer = HyperoptOptimizer(task_type)
            
            opt_results = self.optimizer.quick_optimize(
                train_df, target_column, feature_columns, val_df
            )
            
            best_params = opt_results['best_params']
            print(f"   优化完成，最佳分数: {opt_results['best_score']:.4f}")
            
            # 使用最优参数训练模型
            print("   训练最终模型...")
            model = self.trainer.train(
                train_df, val_df, target_column, feature_columns, 
                best_params, num_boost_round=500, early_stopping_rounds=50
            )
            
            # 评估模型
            print("   评估模型性能...")
            eval_results = self.trainer.evaluate(test_df, target_column, feature_columns)
            
            # 保存模型
            model_path = f"/home/jovyan/work/lxk/quant/ml_lightgbm/results/models/model_{task_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            Path(model_path).parent.mkdir(parents=True, exist_ok=True)
            self.trainer.save_model(model_path)
            
            # 缓存训练好的模型
            self.trained_models[task_type] = {
                'model_path': model_path,
                'feature_columns': feature_columns,
                'target_column': target_column,
                'best_params': best_params,
                'eval_results': eval_results
            }
            
            print(f"   ✅ 模型训练完成，保存在: {model_path}")
            
            return {
                'success': True,
                'model_path': model_path,
                'feature_columns': feature_columns,
                'target_column': target_column,
                'best_params': best_params,
                'eval_results': eval_results,
                'optimization_results': opt_results,
                'data_splits': {
                    'train_size': len(train_df),
                    'val_size': len(val_df),
                    'test_size': len(test_df)
                }
            }
            
        except Exception as e:
            print(f"❌ 模型训练失败: {e}")
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    async def _run_strategy_backtest(self, 
                                   symbols: List[str],
                                   backtest_days: int,
                                   training_results: Dict[str, Any]) -> Dict[str, Any]:
        """运行策略回测"""
        try:
            # 初始化回测组件
            if not self.backtest_adapter.initialize_backtest_components():
                return {'success': False, 'error': '回测组件初始化失败'}
            
            # 创建ML策略
            strategy_name = "MLQuantStrategy"
            ml_strategy = self.backtest_adapter.create_ml_strategy_from_model(
                strategy_name=strategy_name,
                model_path=training_results['model_path'],
                feature_columns=training_results['feature_columns'],
                prediction_threshold=0.6
            )
            
            if ml_strategy is None:
                return {'success': False, 'error': 'ML策略创建失败'}
            
            # 设置因子计算
            # 从feature_columns推断因子配置
            factor_configs = {}
            for feature_name in training_results['feature_columns'][:10]:  # 限制因子数量
                # 简单的因子名称映射
                if 'rsi' in feature_name.lower():
                    factor_configs[feature_name] = {
                        'factor_class': 'RsiFactor',
                        'params': {'period': 14}
                    }
                elif 'ma' in feature_name.lower():
                    factor_configs[feature_name] = {
                        'factor_class': 'MaFactor', 
                        'params': {'period': 20}
                    }
                # 可以添加更多因子映射
            
            if factor_configs:
                self.backtest_adapter.setup_factor_calculation(symbols, factor_configs)
            
            # 计算回测时间范围
            end_time = datetime.now() - timedelta(days=1)
            start_time = end_time - timedelta(days=backtest_days)
            
            start_time_str = start_time.strftime('%Y-%m-%d %H:%M:%S')
            end_time_str = end_time.strftime('%Y-%m-%d %H:%M:%S')
            
            print(f"   回测时间范围: {start_time_str} ~ {end_time_str}")
            
            # 运行回测
            backtest_results = await self.backtest_adapter.run_ml_backtest(
                symbols=symbols,
                start_time=start_time_str,
                end_time=end_time_str,
                strategy_names=[strategy_name]
            )
            
            # 生成回测报告
            if backtest_results:
                report_path = self.backtest_adapter.generate_ml_backtest_report(backtest_results)
                backtest_results['report_path'] = report_path
            
            print(f"   ✅ 策略回测完成")
            
            return {
                'success': True,
                'backtest_results': backtest_results,
                'strategy_name': strategy_name,
                'time_range': (start_time_str, end_time_str)
            }
            
        except Exception as e:
            print(f"❌ 策略回测失败: {e}")
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    def _analyze_and_report(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """分析结果和生成报告"""
        try:
            # 整理关键指标
            analysis = {
                'workflow_summary': {
                    'workflow_name': results['workflow_name'],
                    'completion_time': datetime.now().isoformat(),
                    'success': results.get('success', False)
                }
            }
            
            # 数据准备分析
            if 'data_preparation' in results:
                data_prep = results['data_preparation']
                analysis['data_analysis'] = {
                    'symbols_count': len(data_prep.get('valid_symbols', [])),
                    'dataset_shape': str(data_prep.get('ml_dataset', pl.DataFrame()).shape),
                    'factor_count': data_prep.get('factor_count', 0)
                }
            
            # 模型性能分析
            if 'training' in results:
                training = results['training']
                eval_results = training.get('eval_results', {})
                
                analysis['model_performance'] = {
                    'model_path': training.get('model_path', ''),
                    'feature_count': len(training.get('feature_columns', [])),
                    'evaluation_metrics': eval_results
                }
            
            # 回测性能分析
            if 'backtest' in results:
                backtest = results['backtest']
                if backtest.get('success', False):
                    backtest_results = backtest.get('backtest_results', {})
                    
                    analysis['trading_performance'] = {
                        'strategy_name': backtest.get('strategy_name', ''),
                        'portfolio_summary': backtest_results.get('portfolio_summary', {}),
                        'performance_metrics': backtest_results.get('performance_metrics', {}),
                        'final_metrics': backtest_results.get('final_metrics', {}),
                        'report_path': backtest_results.get('report_path', '')
                    }
            
            # 生成综合报告
            report_path = self._generate_comprehensive_report(analysis)
            analysis['comprehensive_report_path'] = report_path
            
            return {
                'success': True,
                'analysis': analysis,
                'report_path': report_path
            }
            
        except Exception as e:
            print(f"❌ 结果分析失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _generate_comprehensive_report(self, analysis: Dict[str, Any]) -> str:
        """生成综合报告"""
        try:
            report_path = f"/home/jovyan/work/lxk/quant/ml_lightgbm/results/reports/comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            
            # 确保目录存在
            Path(report_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(f"# ML量化交易综合报告\\n\\n")
                f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\\n\\n")
                
                # 工作流程概要
                workflow = analysis.get('workflow_summary', {})
                f.write(f"## 工作流程概要\\n\\n")
                f.write(f"- 工作流程名称: {workflow.get('workflow_name', 'N/A')}\\n")
                f.write(f"- 完成状态: {'✅ 成功' if workflow.get('success', False) else '❌ 失败'}\\n")
                f.write(f"- 完成时间: {workflow.get('completion_time', 'N/A')}\\n\\n")
                
                # 数据分析
                data_analysis = analysis.get('data_analysis', {})
                if data_analysis:
                    f.write(f"## 数据分析\\n\\n")
                    f.write(f"- 交易对数量: {data_analysis.get('symbols_count', 0)}\\n")
                    f.write(f"- 数据集形状: {data_analysis.get('dataset_shape', 'N/A')}\\n")
                    f.write(f"- 因子数量: {data_analysis.get('factor_count', 0)}\\n\\n")
                
                # 模型性能
                model_perf = analysis.get('model_performance', {})
                if model_perf:
                    f.write(f"## 模型性能\\n\\n")
                    f.write(f"- 特征数量: {model_perf.get('feature_count', 0)}\\n")
                    
                    eval_metrics = model_perf.get('evaluation_metrics', {})
                    if 'accuracy' in eval_metrics:
                        f.write(f"- 准确率: {eval_metrics.get('accuracy', 0):.1%}\\n")
                        f.write(f"- F1分数: {eval_metrics.get('f1', 0):.3f}\\n")
                    elif 'r2' in eval_metrics:
                        f.write(f"- R²: {eval_metrics.get('r2', 0):.3f}\\n")
                        f.write(f"- RMSE: {eval_metrics.get('rmse', 0):.4f}\\n")
                    f.write(f"\\n")
                
                # 交易性能
                trading_perf = analysis.get('trading_performance', {})
                if trading_perf:
                    f.write(f"## 交易性能\\n\\n")
                    
                    portfolio = trading_perf.get('portfolio_summary', {})
                    metrics = trading_perf.get('performance_metrics', {})
                    final_metrics = trading_perf.get('final_metrics', {})
                    
                    if portfolio:
                        f.write(f"- 最终组合价值: ${portfolio.get('total_value', 0):,.2f}\\n")
                        f.write(f"- 现金余额: ${portfolio.get('cash_balance', 0):,.2f}\\n")
                    
                    if metrics:
                        f.write(f"- 总收益率: {metrics.get('total_return_pct', 0):+.2f}%\\n")
                    
                    if final_metrics:
                        f.write(f"- 夏普比率: {final_metrics.get('sharpe_ratio', 0):.3f}\\n")
                        f.write(f"- 最大回撤: {final_metrics.get('max_drawdown_pct', 0):.2f}%\\n")
                    
                    report_link = trading_perf.get('report_path', '')
                    if report_link:
                        f.write(f"\\n详细回测报告: {report_link}\\n")
                
                f.write(f"\\n---\\n")
                f.write(f"\\n*由ML量化工作流程自动生成*\\n")
            
            print(f"✅ 综合报告已生成: {report_path}")
            return report_path
            
        except Exception as e:
            print(f"❌ 生成综合报告失败: {e}")
            return ""
    
    def _cleanup_resources(self):
        """清理资源"""
        try:
            # 清理回测适配器
            self.backtest_adapter.cleanup()
            
            # 断开数据连接
            self.data_adapter.disconnect()
            
            print("🧹 资源清理完成")
        except Exception as e:
            print(f"⚠️ 资源清理异常: {e}")
    
    def print_workflow_summary(self, results: Dict[str, Any]):
        """打印工作流程摘要"""
        print("\\n" + "="*60)
        print("🎯 ML量化工作流程摘要")
        print("="*60)
        
        if results.get('success', False):
            print("✅ 工作流程执行成功!")
            
            # 数据统计
            if 'data_preparation' in results:
                data_prep = results['data_preparation']
                print(f"📊 数据统计:")
                print(f"   交易对: {data_prep.get('valid_symbols', [])}")
                print(f"   数据形状: {data_prep.get('ml_dataset', pl.DataFrame()).shape}")
            
            # 模型性能
            if 'training' in results:
                training = results['training']
                eval_results = training.get('eval_results', {})
                print(f"🤖 模型性能:")
                if 'accuracy' in eval_results:
                    print(f"   准确率: {eval_results.get('accuracy', 0):.1%}")
                    print(f"   F1分数: {eval_results.get('f1', 0):.3f}")
                elif 'r2' in eval_results:
                    print(f"   R²: {eval_results.get('r2', 0):.3f}")
                    print(f"   方向准确率: {eval_results.get('direction_accuracy', 0):.1%}")
            
            # 交易表现
            if 'backtest' in results and results['backtest'].get('success', False):
                backtest_results = results['backtest']['backtest_results']
                if 'performance_metrics' in backtest_results:
                    metrics = backtest_results['performance_metrics']
                    print(f"📈 交易表现:")
                    print(f"   总收益率: {metrics.get('total_return_pct', 0):+.2f}%")
                    
                if 'final_metrics' in backtest_results:
                    final_metrics = backtest_results['final_metrics']
                    print(f"   夏普比率: {final_metrics.get('sharpe_ratio', 0):.3f}")
                    print(f"   最大回撤: {final_metrics.get('max_drawdown_pct', 0):.2f}%")
            
            # 报告路径
            if 'analysis' in results:
                report_path = results['analysis'].get('report_path', '')
                if report_path:
                    print(f"📋 综合报告: {report_path}")
        
        else:
            print("❌ 工作流程执行失败")
            if 'error' in results:
                print(f"   错误信息: {results['error']}")
        
        print("="*60)


async def main():
    """主函数 - 运行完整的ML量化工作流程"""
    print("🚀 ML量化交易完整工作流程")
    print("="*60)
    print("🎯 专为你的环境定制:")
    print("   ✅ converted_factors_v3 因子库 (200+因子)")
    print("   ✅ ClickHouse数据库 (BTC/ETH 1分钟数据)")
    print("   ✅ 现有Ichimoku回测框架")
    print("="*60)
    
    # 创建工作流程
    workflow = MLQuantWorkflow()
    
    # 运行完整工作流程
    results = await workflow.run_complete_workflow(
        symbols=['BTCUSDT', 'ETHUSDT'],  # 你的主要交易对
        training_days=15,   # 减少训练天数便于快速测试
        backtest_days=3,    # 减少回测天数
        factor_count=15,    # 使用15个因子
        task_type='classification'  # 分类任务
    )
    
    # 显示结果摘要
    workflow.print_workflow_summary(results)
    
    print("\\n🎉 ML量化工作流程演示完成!")
    print("你现在可以:")
    print("  1. 调整参数重新运行工作流程")
    print("  2. 查看生成的模型和报告")
    print("  3. 在实盘环境中测试策略")


if __name__ == "__main__":
    asyncio.run(main())
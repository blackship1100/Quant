#!/usr/bin/env python3
"""
快速开始脚本

功能：
1. 一键运行完整的ML量化流程
2. 从数据收集到策略回测
3. 生成完整的实验报告
4. 便于快速验证和测试
"""

import os
import sys
from pathlib import Path
import polars as pl
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings('ignore')

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))
sys.path.append(str(Path(__file__).parent.parent))

from data.dataset_builder import DatasetBuilder
from data.label_generator import LabelType
from models.lgb_trainer import LGBTrainer
from models.hyperopt_optimizer import HyperoptOptimizer
from models.model_evaluator import ModelEvaluator


class QuickStart:
    """
    快速开始类
    
    提供一键式的ML量化实验流程
    """
    
    def __init__(self, 
                 data_path: str = "/home/jovyan/work/lxk/quant/crypto_download",
                 output_dir: str = "/home/jovyan/work/lxk/quant/ml_lightgbm/results"):
        """
        初始化快速开始
        
        Args:
            data_path: 数据路径
            output_dir: 输出目录
        """
        self.data_path = data_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化组件
        self.dataset_builder = DatasetBuilder(data_path)
        self.trainer = None
        self.optimizer = None
        self.evaluator = ModelEvaluator()
        
        # 实验结果
        self.experiment_results = {}
        
    def run_quick_experiment(self, 
                           symbols: List[str] = ['BTCUSDT'],
                           days: int = 90,
                           task_type: str = 'classification',
                           optimize: bool = True,
                           max_evals: int = 50) -> Dict[str, Any]:
        """
        运行快速实验
        
        Args:
            symbols: 交易对列表
            days: 数据天数
            task_type: 任务类型
            optimize: 是否进行超参数优化
            max_evals: 最大优化评估次数
            
        Returns:
            实验结果
        """
        print("🚀 开始快速ML量化实验...")
        print(f"交易对: {symbols}")
        print(f"数据天数: {days}")
        print(f"任务类型: {task_type}")
        print(f"超参数优化: {optimize}")
        
        experiment_name = f"quick_{task_type}_{days}d_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        experiment_dir = self.output_dir / experiment_name
        experiment_dir.mkdir(exist_ok=True)
        
        results = {'experiment_name': experiment_name, 'experiment_dir': str(experiment_dir)}\n        \n        try:\n            # 1. 构建数据集\n            print(\"\\n📊 步骤1: 构建数据集...\")\n            dataset_name = self._build_dataset(symbols, days, task_type)\n            results['dataset_name'] = dataset_name\n            \n            # 2. 加载数据\n            print(\"\\n📥 步骤2: 加载数据...\")\n            train_df, val_df, test_df, metadata = self.dataset_builder.load_dataset(dataset_name)\n            target_column = metadata['target_column']\n            feature_columns = metadata['selected_features']\n            results['data_info'] = {\n                'target_column': target_column,\n                'feature_count': len(feature_columns),\n                'train_samples': len(train_df),\n                'val_samples': len(val_df),\n                'test_samples': len(test_df)\n            }\n            \n            # 3. 模型训练\n            print(\"\\n🤖 步骤3: 模型训练...\")\n            self.trainer = LGBTrainer(task_type)\n            \n            if optimize:\n                # 超参数优化\n                print(\"   执行超参数优化...\")\n                self.optimizer = HyperoptOptimizer(task_type)\n                \n                opt_results = self.optimizer.optimize_hyperopt(\n                    train_df, target_column, feature_columns,\n                    val_df, max_evals=max_evals, space_type='default'\n                )\n                \n                best_params = opt_results['best_params']\n                results['optimization'] = {\n                    'best_score': opt_results['best_score'],\n                    'best_params': best_params\n                }\n                \n                # 使用最优参数训练\n                model = self.trainer.train(\n                    train_df, val_df, target_column, feature_columns, best_params\n                )\n            else:\n                # 使用默认参数\n                model = self.trainer.train(\n                    train_df, val_df, target_column, feature_columns\n                )\n                results['optimization'] = {'best_params': self.trainer.default_params}\n            \n            # 4. 模型评估\n            print(\"\\n📈 步骤4: 模型评估...\")\n            eval_results = self.evaluator.comprehensive_evaluate(\n                model, test_df, target_column, feature_columns, task_type, f\"QuickStart_{task_type}\"\n            )\n            results['evaluation'] = eval_results\n            \n            # 5. 保存模型\n            print(\"\\n💾 步骤5: 保存模型...\")\n            model_path = experiment_dir / \"model.txt\"\n            self.trainer.save_model(str(model_path))\n            results['model_path'] = str(model_path)\n            \n            # 6. 生成报告\n            print(\"\\n📝 步骤6: 生成实验报告...\")\n            report_path = self._generate_report(results, experiment_dir)\n            results['report_path'] = report_path\n            \n            # 保存完整结果\n            import joblib\n            results_path = experiment_dir / \"experiment_results.pkl\"\n            joblib.dump(results, results_path)\n            results['results_path'] = str(results_path)\n            \n            print(f\"\\n✅ 快速实验完成! 结果保存在: {experiment_dir}\")\n            self._print_summary(results)\n            \n        except Exception as e:\n            print(f\"\\n❌ 实验失败: {e}\")\n            import traceback\n            traceback.print_exc()\n            results['error'] = str(e)\n        \n        self.experiment_results[experiment_name] = results\n        return results\n    \n    def _build_dataset(self, symbols: List[str], days: int, task_type: str) -> str:\n        \"\"\"构建数据集\"\"\"\n        # 设置日期范围\n        end_date = datetime.now()\n        start_date = end_date - timedelta(days=days)\n        \n        # 基础因子配置\n        factor_configs = {\n            'rsi_14': {'period': 14},\n            'rsi_7': {'period': 7},\n            'sma_20': {'period': 20},\n            'sma_50': {'period': 50},\n            'ema_12': {'period': 12},\n            'ema_26': {'period': 26}\n        }\n        \n        # 标签配置\n        if task_type == 'classification':\n            label_types = [LabelType.BINARY_RETURN]\n            target_column = 'label_binary_1d'\n        elif task_type == 'regression':\n            label_types = [LabelType.REGRESSION]\n            target_column = 'return_1d'\n        else:\n            label_types = [LabelType.MULTI_CLASS]\n            target_column = 'label_multi_1d'\n        \n        # 构建配置\n        config = {\n            'symbols': symbols,\n            'start_date': start_date.strftime('%Y-%m-%d'),\n            'end_date': end_date.strftime('%Y-%m-%d'),\n            'factor_configs': factor_configs,\n            'label_config': {\n                'forward_periods': [1, 3, 5],\n                'label_types': label_types,\n                'target_column': target_column\n            },\n            'preprocessing_config': {\n                'steps': ['missing', 'outliers', 'features', 'normalize'],\n                'feature_selection': True,\n                'k_features': 30,\n                'train_ratio': 0.7,\n                'val_ratio': 0.15\n            }\n        }\n        \n        # 构建数据集\n        dataset_name = f\"quickstart_{task_type}_{days}d\"\n        result = self.dataset_builder.build_dataset(config, dataset_name)\n        \n        return result['dataset_name']\n    \n    def _generate_report(self, results: Dict[str, Any], output_dir: Path) -> str:\n        \"\"\"生成实验报告\"\"\"\n        report_path = output_dir / \"experiment_report.md\"\n        \n        with open(report_path, 'w', encoding='utf-8') as f:\n            f.write(f\"# ML量化实验报告\\n\\n\")\n            f.write(f\"实验名称: {results['experiment_name']}\\n\")\n            f.write(f\"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\\n\\n\")\n            \n            # 数据信息\n            f.write(\"## 数据信息\\n\\n\")\n            data_info = results.get('data_info', {})\n            f.write(f\"- 目标列: {data_info.get('target_column', 'N/A')}\\n\")\n            f.write(f\"- 特征数量: {data_info.get('feature_count', 'N/A')}\\n\")\n            f.write(f\"- 训练样本: {data_info.get('train_samples', 'N/A')}\\n\")\n            f.write(f\"- 验证样本: {data_info.get('val_samples', 'N/A')}\\n\")\n            f.write(f\"- 测试样本: {data_info.get('test_samples', 'N/A')}\\n\\n\")\n            \n            # 优化结果\n            if 'optimization' in results:\n                f.write(\"## 超参数优化\\n\\n\")\n                opt = results['optimization']\n                if 'best_score' in opt:\n                    f.write(f\"- 最佳分数: {opt['best_score']:.4f}\\n\")\n                f.write(f\"- 最佳参数:\\n\")\n                for param, value in opt.get('best_params', {}).items():\n                    f.write(f\"  - {param}: {value}\\n\")\n                f.write(\"\\n\")\n            \n            # 评估结果\n            if 'evaluation' in results:\n                f.write(\"## 模型评估\\n\\n\")\n                eval_results = results['evaluation']\n                \n                if eval_results.get('task_type') == 'classification':\n                    f.write(f\"- 准确率: {eval_results.get('accuracy', 0):.4f}\\n\")\n                    f.write(f\"- F1分数: {eval_results.get('f1', 0):.4f}\\n\")\n                    f.write(f\"- AUC: {eval_results.get('roc_auc', 0):.4f}\\n\")\n                else:\n                    f.write(f\"- R²: {eval_results.get('r2', 0):.4f}\\n\")\n                    f.write(f\"- RMSE: {eval_results.get('rmse', 0):.4f}\\n\")\n                    f.write(f\"- 方向准确率: {eval_results.get('direction_accuracy', 0):.4f}\\n\")\n                \n                # 交易性能\n                trading = eval_results.get('trading_performance', {})\n                if trading:\n                    f.write(f\"\\n### 交易性能\\n\\n\")\n                    f.write(f\"- 总收益率: {trading.get('total_return', 0)*100:.2f}%\\n\")\n                    f.write(f\"- 夏普比率: {trading.get('sharpe_ratio', 0):.4f}\\n\")\n                    f.write(f\"- 最大回撤: {trading.get('max_drawdown', 0)*100:.2f}%\\n\")\n                    f.write(f\"- 胜率: {trading.get('win_rate', 0)*100:.2f}%\\n\")\n            \n            # 文件路径\n            f.write(\"\\n## 文件路径\\n\\n\")\n            f.write(f\"- 模型文件: {results.get('model_path', 'N/A')}\\n\")\n            f.write(f\"- 数据集: {results.get('dataset_name', 'N/A')}\\n\")\n            f.write(f\"- 结果文件: {results.get('results_path', 'N/A')}\\n\")\n        \n        return str(report_path)\n    \n    def _print_summary(self, results: Dict[str, Any]) -> None:\n        \"\"\"打印结果摘要\"\"\"\n        print(\"\\n\" + \"=\"*50)\n        print(\"🎯 实验结果摘要\")\n        print(\"=\"*50)\n        \n        # 数据信息\n        data_info = results.get('data_info', {})\n        print(f\"📊 数据: {data_info.get('train_samples', 0)} 训练 + {data_info.get('test_samples', 0)} 测试\")\n        print(f\"🔧 特征: {data_info.get('feature_count', 0)} 个\")\n        \n        # 模型性能\n        eval_results = results.get('evaluation', {})\n        if eval_results.get('task_type') == 'classification':\n            acc = eval_results.get('accuracy', 0)\n            auc = eval_results.get('roc_auc', 0)\n            print(f\"🎯 准确率: {acc:.1%}\")\n            print(f\"📈 AUC: {auc:.3f}\")\n        else:\n            r2 = eval_results.get('r2', 0)\n            dir_acc = eval_results.get('direction_accuracy', 0)\n            print(f\"📊 R²: {r2:.3f}\")\n            print(f\"🎯 方向准确率: {dir_acc:.1%}\")\n        \n        # 交易性能\n        trading = eval_results.get('trading_performance', {})\n        if trading:\n            total_return = trading.get('total_return', 0) * 100\n            sharpe = trading.get('sharpe_ratio', 0)\n            max_dd = trading.get('max_drawdown', 0) * 100\n            print(f\"💰 总收益: {total_return:+.1f}%\")\n            print(f\"📊 夏普比率: {sharpe:.2f}\")\n            print(f\"📉 最大回撤: {max_dd:.1f}%\")\n        \n        print(\"=\"*50)\n    \n    def run_comparison_experiment(self, \n                                 task_types: List[str] = ['classification', 'regression'],\n                                 symbols: List[str] = ['BTCUSDT'],\n                                 days: int = 90) -> Dict[str, Any]:\n        \"\"\"运行对比实验\"\"\"\n        print(f\"🔄 开始对比实验: {task_types}\")\n        \n        comparison_results = {}\n        \n        for task_type in task_types:\n            print(f\"\\n🧪 运行 {task_type} 实验...\")\n            result = self.run_quick_experiment(\n                symbols=symbols, \n                days=days, \n                task_type=task_type,\n                optimize=True,\n                max_evals=30\n            )\n            comparison_results[task_type] = result\n        \n        # 生成对比报告\n        self._generate_comparison_report(comparison_results)\n        \n        return comparison_results\n    \n    def _generate_comparison_report(self, comparison_results: Dict[str, Any]) -> None:\n        \"\"\"生成对比报告\"\"\"\n        print(\"\\n\" + \"=\"*60)\n        print(\"📊 模型对比结果\")\n        print(\"=\"*60)\n        \n        for task_type, result in comparison_results.items():\n            print(f\"\\n🤖 {task_type.upper()} 模型:\")\n            \n            eval_results = result.get('evaluation', {})\n            trading = eval_results.get('trading_performance', {})\n            \n            if task_type == 'classification':\n                acc = eval_results.get('accuracy', 0)\n                auc = eval_results.get('roc_auc', 0)\n                print(f\"   准确率: {acc:.1%}\")\n                print(f\"   AUC: {auc:.3f}\")\n            else:\n                r2 = eval_results.get('r2', 0)\n                dir_acc = eval_results.get('direction_accuracy', 0)\n                print(f\"   R²: {r2:.3f}\")\n                print(f\"   方向准确率: {dir_acc:.1%}\")\n            \n            if trading:\n                total_return = trading.get('total_return', 0) * 100\n                sharpe = trading.get('sharpe_ratio', 0)\n                print(f\"   总收益: {total_return:+.1f}%\")\n                print(f\"   夏普比率: {sharpe:.2f}\")\n        \n        print(\"\\n\" + \"=\"*60)\n    \n    def list_experiments(self) -> List[str]:\n        \"\"\"列出所有实验\"\"\"\n        return list(self.experiment_results.keys())\n    \n    def get_experiment_result(self, experiment_name: str) -> Optional[Dict[str, Any]]:\n        \"\"\"获取实验结果\"\"\"\n        return self.experiment_results.get(experiment_name)\n\n\ndef main():\n    \"\"\"主函数 - 演示用法\"\"\"\n    print(\"🚀 LightGBM机器学习量化交易 - 快速开始\")\n    print(\"=\"*50)\n    \n    # 创建快速开始实例\n    quick_start = QuickStart()\n    \n    # 运行快速实验\n    result = quick_start.run_quick_experiment(\n        symbols=['BTCUSDT'],\n        days=60,\n        task_type='classification',\n        optimize=True,\n        max_evals=20\n    )\n    \n    # 显示结果\n    if 'error' not in result:\n        print(\"\\n🎉 实验成功完成!\")\n        print(f\"📂 结果保存在: {result['experiment_dir']}\")\n        print(f\"📋 报告路径: {result['report_path']}\")\n    else:\n        print(f\"\\n❌ 实验失败: {result['error']}\")\n\n\nif __name__ == \"__main__\":\n    main()
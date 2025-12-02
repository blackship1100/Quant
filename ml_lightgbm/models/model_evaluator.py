#!/usr/bin/env python3
"""
模型评估器

功能：
1. 全面的模型性能评估
2. 可视化评估结果
3. 模型对比分析
4. 回测性能评估
"""

import numpy as np
import polars as pl
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Optional, Tuple, Any, Union
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report, roc_curve, auc,
    mean_squared_error, mean_absolute_error, r2_score
)
from sklearn.calibration import calibration_curve
import warnings
from pathlib import Path

warnings.filterwarnings('ignore')
plt.rcParams['font.sans-serif'] = ['SimHei']  # 支持中文
plt.rcParams['axes.unicode_minus'] = False


class ModelEvaluator:
    """
    模型评估器
    
    提供全面的模型评估功能
    """
    
    def __init__(self):
        self.evaluation_results = {}
        self.plots_dir = Path("/home/jovyan/work/lxk/quant/ml_lightgbm/results/plots")
        self.plots_dir.mkdir(parents=True, exist_ok=True)
    
    def evaluate_classification(self, 
                               y_true: np.ndarray,
                               y_pred: np.ndarray,
                               y_prob: Optional[np.ndarray] = None,
                               labels: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        分类模型评估
        
        Args:
            y_true: 真实标签
            y_pred: 预测标签
            y_prob: 预测概率
            labels: 类别标签
            
        Returns:
            评估结果
        """
        results = {}
        
        # 基础指标
        results['accuracy'] = accuracy_score(y_true, y_pred)
        results['precision'] = precision_score(y_true, y_pred, average='weighted', zero_division=0)
        results['recall'] = recall_score(y_true, y_pred, average='weighted', zero_division=0)
        results['f1'] = f1_score(y_true, y_pred, average='weighted', zero_division=0)
        
        # 混淆矩阵
        results['confusion_matrix'] = confusion_matrix(y_true, y_pred)
        
        # 分类报告
        if labels is None:
            labels = [f'Class_{i}' for i in range(len(np.unique(y_true)))]
        
        results['classification_report'] = classification_report(
            y_true, y_pred, target_names=labels, output_dict=True, zero_division=0
        )
        
        # ROC和AUC（仅对二分类和概率预测）
        if y_prob is not None and len(np.unique(y_true)) == 2:
            fpr, tpr, _ = roc_curve(y_true, y_prob)
            results['roc_auc'] = auc(fpr, tpr)
            results['roc_curve'] = {'fpr': fpr, 'tpr': tpr}
            
            # 校准曲线
            fraction_pos, mean_pred_value = calibration_curve(y_true, y_prob, n_bins=10)
            results['calibration_curve'] = {
                'fraction_pos': fraction_pos,
                'mean_pred_value': mean_pred_value
            }
        
        return results
    
    def evaluate_regression(self, 
                           y_true: np.ndarray,
                           y_pred: np.ndarray) -> Dict[str, Any]:
        """
        回归模型评估
        
        Args:
            y_true: 真实值
            y_pred: 预测值
            
        Returns:
            评估结果
        """
        results = {}
        
        # 基础指标
        results['rmse'] = np.sqrt(mean_squared_error(y_true, y_pred))
        results['mae'] = mean_absolute_error(y_true, y_pred)
        results['r2'] = r2_score(y_true, y_pred)
        
        # 方向准确率（对于收益率预测很重要）
        y_true_diff = np.diff(y_true)
        y_pred_diff = np.diff(y_pred)
        direction_accuracy = np.mean(np.sign(y_true_diff) == np.sign(y_pred_diff))
        results['direction_accuracy'] = direction_accuracy
        
        # 残差统计
        residuals = y_true - y_pred
        results['residuals_mean'] = np.mean(residuals)
        results['residuals_std'] = np.std(residuals)
        results['residuals'] = residuals
        
        # 预测误差分布
        abs_errors = np.abs(residuals)
        results['mean_abs_error'] = np.mean(abs_errors)
        results['median_abs_error'] = np.median(abs_errors)
        results['error_percentiles'] = {
            '25%': np.percentile(abs_errors, 25),
            '50%': np.percentile(abs_errors, 50),
            '75%': np.percentile(abs_errors, 75),
            '90%': np.percentile(abs_errors, 90)
        }
        
        return results
    
    def evaluate_trading_performance(self, 
                                   df: pl.DataFrame,
                                   predictions: np.ndarray,
                                   price_col: str = 'close',
                                   return_col: Optional[str] = None,
                                   threshold: float = 0.5) -> Dict[str, Any]:
        """
        交易性能评估
        
        Args:
            df: 包含价格数据的DataFrame
            predictions: 模型预测结果
            price_col: 价格列名
            return_col: 收益率列名
            threshold: 交易阈值
            
        Returns:
            交易性能指标
        """
        results = {}
        
        # 生成交易信号
        if len(predictions.shape) == 1:
            # 分类预测或回归预测
            if np.all((predictions >= 0) & (predictions <= 1)):
                # 分类概率
                signals = (predictions > threshold).astype(int)
            else:
                # 回归预测，转为信号
                signals = (predictions > 0).astype(int)
        else:
            signals = predictions
        
        # 确保长度匹配
        min_len = min(len(df), len(signals))
        df_subset = df[:min_len]
        signals = signals[:min_len]
        
        # 计算收益率
        if return_col and return_col in df_subset.columns:
            returns = df_subset[return_col].to_numpy()
        else:
            prices = df_subset[price_col].to_numpy()
            returns = np.diff(prices) / prices[:-1]
            signals = signals[1:]  # 调整信号长度
        
        # 计算策略收益
        strategy_returns = signals * returns
        
        # 累计收益
        cumulative_returns = np.cumprod(1 + strategy_returns) - 1
        benchmark_returns = np.cumprod(1 + returns) - 1
        
        results['total_return'] = cumulative_returns[-1] if len(cumulative_returns) > 0 else 0
        results['benchmark_return'] = benchmark_returns[-1] if len(benchmark_returns) > 0 else 0
        results['excess_return'] = results['total_return'] - results['benchmark_return']
        
        # 夏普比率
        if len(strategy_returns) > 0:
            results['sharpe_ratio'] = np.mean(strategy_returns) / np.std(strategy_returns) * np.sqrt(252) if np.std(strategy_returns) > 0 else 0
            
            # 最大回撤
            running_max = np.maximum.accumulate(1 + cumulative_returns)
            drawdown = (1 + cumulative_returns) / running_max - 1
            results['max_drawdown'] = np.min(drawdown)
            
            # 胜率
            results['win_rate'] = np.mean(strategy_returns > 0)
            
            # 交易次数
            position_changes = np.diff(np.concatenate([[0], signals]))
            results['num_trades'] = np.sum(np.abs(position_changes)) // 2
        else:
            results['sharpe_ratio'] = 0
            results['max_drawdown'] = 0
            results['win_rate'] = 0
            results['num_trades'] = 0
        
        # 保存详细数据用于绘图
        results['cumulative_returns'] = cumulative_returns
        results['benchmark_returns'] = benchmark_returns
        results['signals'] = signals
        results['strategy_returns'] = strategy_returns
        
        return results
    
    def plot_classification_results(self, 
                                  eval_results: Dict[str, Any],
                                  title: str = "分类模型评估结果",
                                  save_path: Optional[str] = None) -> None:
        """
        绘制分类评估结果
        
        Args:
            eval_results: 评估结果
            title: 图表标题
            save_path: 保存路径
        """
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle(title, fontsize=16)
        
        # 1. 混淆矩阵
        cm = eval_results['confusion_matrix']
        sns.heatmap(cm, annot=True, fmt='d', ax=axes[0, 0], cmap='Blues')
        axes[0, 0].set_title('混淆矩阵')
        axes[0, 0].set_xlabel('预测标签')
        axes[0, 0].set_ylabel('真实标签')
        
        # 2. 性能指标柱状图
        metrics = ['accuracy', 'precision', 'recall', 'f1']
        values = [eval_results.get(metric, 0) for metric in metrics]
        axes[0, 1].bar(metrics, values)
        axes[0, 1].set_title('性能指标')
        axes[0, 1].set_ylim(0, 1)
        axes[0, 1].tick_params(axis='x', rotation=45)
        
        # 3. ROC曲线（如果有）
        if 'roc_curve' in eval_results:
            fpr = eval_results['roc_curve']['fpr']
            tpr = eval_results['roc_curve']['tpr']
            auc_score = eval_results['roc_auc']\n            \n            axes[1, 0].plot(fpr, tpr, label=f'ROC Curve (AUC = {auc_score:.3f})')\n            axes[1, 0].plot([0, 1], [0, 1], 'k--', label='Random')\n            axes[1, 0].set_xlabel('False Positive Rate')\n            axes[1, 0].set_ylabel('True Positive Rate')\n            axes[1, 0].set_title('ROC曲线')\n            axes[1, 0].legend()\n        else:\n            axes[1, 0].text(0.5, 0.5, '无ROC数据', ha='center', va='center')\n            axes[1, 0].set_title('ROC曲线')\n        \n        # 4. 校准曲线（如果有）\n        if 'calibration_curve' in eval_results:\n            fraction_pos = eval_results['calibration_curve']['fraction_pos']\n            mean_pred_value = eval_results['calibration_curve']['mean_pred_value']\n            \n            axes[1, 1].plot(mean_pred_value, fraction_pos, 's-', label='模型')\n            axes[1, 1].plot([0, 1], [0, 1], 'k--', label='完美校准')\n            axes[1, 1].set_xlabel('平均预测概率')\n            axes[1, 1].set_ylabel('正例比例')\n            axes[1, 1].set_title('校准曲线')\n            axes[1, 1].legend()\n        else:\n            axes[1, 1].text(0.5, 0.5, '无校准数据', ha='center', va='center')\n            axes[1, 1].set_title('校准曲线')\n        \n        plt.tight_layout()\n        \n        if save_path:\n            plt.savefig(save_path, dpi=300, bbox_inches='tight')\n            print(f"图表已保存到: {save_path}")\n        \n        plt.show()\n    \n    def plot_regression_results(self, \n                              eval_results: Dict[str, Any],\n                              y_true: np.ndarray,\n                              y_pred: np.ndarray,\n                              title: str = "回归模型评估结果",\n                              save_path: Optional[str] = None) -> None:\n        """\n        绘制回归评估结果\n        \n        Args:\n            eval_results: 评估结果\n            y_true: 真实值\n            y_pred: 预测值\n            title: 图表标题\n            save_path: 保存路径\n        """\n        fig, axes = plt.subplots(2, 2, figsize=(15, 12))\n        fig.suptitle(title, fontsize=16)\n        \n        # 1. 真实值vs预测值散点图\n        axes[0, 0].scatter(y_true, y_pred, alpha=0.6)\n        min_val = min(y_true.min(), y_pred.min())\n        max_val = max(y_true.max(), y_pred.max())\n        axes[0, 0].plot([min_val, max_val], [min_val, max_val], 'r--', label='完美预测')\n        axes[0, 0].set_xlabel('真实值')\n        axes[0, 0].set_ylabel('预测值')\n        axes[0, 0].set_title(f'真实值 vs 预测值 (R² = {eval_results["r2"]:.3f})')\n        axes[0, 0].legend()\n        \n        # 2. 残差图\n        residuals = eval_results['residuals']\n        axes[0, 1].scatter(y_pred, residuals, alpha=0.6)\n        axes[0, 1].axhline(y=0, color='r', linestyle='--')\n        axes[0, 1].set_xlabel('预测值')\n        axes[0, 1].set_ylabel('残差')\n        axes[0, 1].set_title('残差图')\n        \n        # 3. 残差分布\n        axes[1, 0].hist(residuals, bins=30, alpha=0.7, edgecolor='black')\n        axes[1, 0].set_xlabel('残差')\n        axes[1, 0].set_ylabel('频次')\n        axes[1, 0].set_title('残差分布')\n        axes[1, 0].axvline(x=0, color='r', linestyle='--')\n        \n        # 4. 性能指标\n        metrics = ['RMSE', 'MAE', 'R²', '方向准确率']\n        values = [\n            eval_results['rmse'],\n            eval_results['mae'], \n            eval_results['r2'],\n            eval_results['direction_accuracy']\n        ]\n        \n        bars = axes[1, 1].bar(metrics, values)\n        axes[1, 1].set_title('性能指标')\n        axes[1, 1].tick_params(axis='x', rotation=45)\n        \n        # 添加数值标签\n        for bar, value in zip(bars, values):\n            axes[1, 1].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,\n                           f'{value:.3f}', ha='center', va='bottom')\n        \n        plt.tight_layout()\n        \n        if save_path:\n            plt.savefig(save_path, dpi=300, bbox_inches='tight')\n            print(f"图表已保存到: {save_path}")\n        \n        plt.show()\n    \n    def plot_trading_performance(self, \n                               eval_results: Dict[str, Any],\n                               title: str = "交易性能评估",\n                               save_path: Optional[str] = None) -> None:\n        """\n        绘制交易性能结果\n        \n        Args:\n            eval_results: 评估结果\n            title: 图表标题\n            save_path: 保存路径\n        """\n        fig, axes = plt.subplots(2, 2, figsize=(15, 12))\n        fig.suptitle(title, fontsize=16)\n        \n        # 1. 累计收益曲线\n        if 'cumulative_returns' in eval_results:\n            cumulative_returns = eval_results['cumulative_returns']\n            benchmark_returns = eval_results['benchmark_returns']\n            \n            axes[0, 0].plot(cumulative_returns, label='策略', linewidth=2)\n            axes[0, 0].plot(benchmark_returns, label='基准', linewidth=2)\n            axes[0, 0].set_title('累计收益曲线')\n            axes[0, 0].set_xlabel('时间')\n            axes[0, 0].set_ylabel('累计收益率')\n            axes[0, 0].legend()\n            axes[0, 0].grid(True, alpha=0.3)\n        \n        # 2. 交易信号\n        if 'signals' in eval_results:\n            signals = eval_results['signals']\n            axes[0, 1].plot(signals, label='交易信号', alpha=0.7)\n            axes[0, 1].set_title('交易信号')\n            axes[0, 1].set_xlabel('时间')\n            axes[0, 1].set_ylabel('信号值')\n            axes[0, 1].legend()\n        \n        # 3. 性能指标\n        metrics = ['总收益率', '基准收益率', '超额收益', '夏普比率', '最大回撤', '胜率']\n        values = [\n            eval_results.get('total_return', 0) * 100,\n            eval_results.get('benchmark_return', 0) * 100,\n            eval_results.get('excess_return', 0) * 100,\n            eval_results.get('sharpe_ratio', 0),\n            eval_results.get('max_drawdown', 0) * 100,\n            eval_results.get('win_rate', 0) * 100\n        ]\n        \n        colors = ['green' if v >= 0 else 'red' for v in values]\n        bars = axes[1, 0].bar(metrics, values, color=colors, alpha=0.7)\n        axes[1, 0].set_title('性能指标')\n        axes[1, 0].tick_params(axis='x', rotation=45)\n        \n        # 添加数值标签\n        for bar, value in zip(bars, values):\n            axes[1, 0].text(bar.get_x() + bar.get_width()/2, \n                           bar.get_height() + (0.01 if value >= 0 else -0.02),\n                           f'{value:.2f}%' if abs(value) > 1 else f'{value:.3f}',\n                           ha='center', va='bottom' if value >= 0 else 'top')\n        \n        # 4. 策略收益分布\n        if 'strategy_returns' in eval_results:\n            strategy_returns = eval_results['strategy_returns']\n            axes[1, 1].hist(strategy_returns * 100, bins=30, alpha=0.7, edgecolor='black')\n            axes[1, 1].set_xlabel('单期收益率 (%)')\n            axes[1, 1].set_ylabel('频次')\n            axes[1, 1].set_title('策略收益分布')\n            axes[1, 1].axvline(x=0, color='r', linestyle='--')\n        \n        plt.tight_layout()\n        \n        if save_path:\n            plt.savefig(save_path, dpi=300, bbox_inches='tight')\n            print(f"图表已保存到: {save_path}")\n        \n        plt.show()\n    \n    def comprehensive_evaluate(self, \n                             model,\n                             test_df: pl.DataFrame,\n                             target_column: str,\n                             feature_columns: List[str],\n                             task_type: str = 'classification',\n                             model_name: str = 'Model') -> Dict[str, Any]:\n        """\n        综合评估\n        \n        Args:\n            model: 训练好的模型\n            test_df: 测试数据\n            target_column: 目标列名\n            feature_columns: 特征列名\n            task_type: 任务类型\n            model_name: 模型名称\n            \n        Returns:\n            综合评估结果\n        """\n        print(f"🔍 开始综合评估模型: {model_name}")\n        \n        # 准备数据\n        X_test = test_df.select(feature_columns).to_numpy()\n        y_test = test_df[target_column].to_numpy()\n        \n        X_test = np.nan_to_num(X_test, nan=0.0)\n        y_test = np.nan_to_num(y_test, nan=0.0)\n        \n        # 模型预测\n        predictions = model.predict(X_test)\n        \n        results = {'model_name': model_name, 'task_type': task_type}\n        \n        if task_type == 'classification':\n            # 分类评估\n            y_pred = (predictions > 0.5).astype(int)\n            y_prob = predictions\n            \n            eval_results = self.evaluate_classification(y_test, y_pred, y_prob)\n            results.update(eval_results)\n            \n            # 绘制分类结果\n            plot_path = self.plots_dir / f"{model_name}_classification.png"\n            self.plot_classification_results(eval_results, f"{model_name} 分类评估", str(plot_path))\n            \n        else:\n            # 回归评估\n            eval_results = self.evaluate_regression(y_test, predictions)\n            results.update(eval_results)\n            \n            # 绘制回归结果\n            plot_path = self.plots_dir / f"{model_name}_regression.png"\n            self.plot_regression_results(eval_results, y_test, predictions, f"{model_name} 回归评估", str(plot_path))\n        \n        # 交易性能评估\n        trading_results = self.evaluate_trading_performance(test_df, predictions)\n        results['trading_performance'] = trading_results\n        \n        # 绘制交易性能\n        trading_plot_path = self.plots_dir / f"{model_name}_trading.png"\n        self.plot_trading_performance(trading_results, f"{model_name} 交易性能", str(trading_plot_path))\n        \n        # 保存评估结果\n        self.evaluation_results[model_name] = results\n        \n        print(f"✅ {model_name} 评估完成")\n        return results\n    \n    def compare_models(self, model_results: Dict[str, Dict]) -> None:\n        """\n        比较多个模型\n        \n        Args:\n            model_results: 模型评估结果字典\n        """\n        if len(model_results) < 2:\n            print("⚠️ 需要至少2个模型进行比较")\n            return\n        \n        print("📊 开始模型比较...")\n        \n        # 提取关键指标\n        comparison_data = []\n        \n        for model_name, results in model_results.items():\n            row = {'模型': model_name}\n            \n            if results['task_type'] == 'classification':\n                row.update({\n                    '准确率': results.get('accuracy', 0),\n                    'F1分数': results.get('f1', 0),\n                    'AUC': results.get('roc_auc', 0)\n                })\n            else:\n                row.update({\n                    'R²': results.get('r2', 0),\n                    'RMSE': results.get('rmse', 0),\n                    '方向准确率': results.get('direction_accuracy', 0)\n                })\n            \n            # 交易性能\n            trading = results.get('trading_performance', {})\n            row.update({\n                '总收益率': trading.get('total_return', 0),\n                '夏普比率': trading.get('sharpe_ratio', 0),\n                '最大回撤': trading.get('max_drawdown', 0)\n            })\n            \n            comparison_data.append(row)\n        \n        # 创建比较表格\n        comparison_df = pd.DataFrame(comparison_data)\n        print("\\n模型比较结果:")\n        print(comparison_df.to_string(index=False))\n        \n        # 绘制比较图\n        self._plot_model_comparison(comparison_df)\n    \n    def _plot_model_comparison(self, comparison_df: pd.DataFrame) -> None:\n        """\n        绘制模型比较图\n        """\n        # 选择数值列\n        numeric_cols = comparison_df.select_dtypes(include=[np.number]).columns\n        \n        if len(numeric_cols) == 0:\n            return\n        \n        fig, axes = plt.subplots(2, 2, figsize=(15, 10))\n        fig.suptitle('模型性能比较', fontsize=16)\n        \n        # 选择4个最重要的指标进行可视化\n        important_metrics = ['准确率', 'F1分数', 'R²', '总收益率', '夏普比率']\n        available_metrics = [col for col in important_metrics if col in numeric_cols]\n        \n        for i, metric in enumerate(available_metrics[:4]):\n            row, col = i // 2, i % 2\n            \n            bars = axes[row, col].bar(comparison_df['模型'], comparison_df[metric], alpha=0.7)\n            axes[row, col].set_title(metric)\n            axes[row, col].tick_params(axis='x', rotation=45)\n            \n            # 添加数值标签\n            for bar, value in zip(bars, comparison_df[metric]):\n                axes[row, col].text(bar.get_x() + bar.get_width()/2,\n                                   bar.get_height() + 0.001,\n                                   f'{value:.3f}',\n                                   ha='center', va='bottom')\n        \n        # 如果指标少于4个，隐藏多余的子图\n        for i in range(len(available_metrics), 4):\n            row, col = i // 2, i % 2\n            axes[row, col].set_visible(False)\n        \n        plt.tight_layout()\n        \n        # 保存比较图\n        comparison_plot_path = self.plots_dir / "model_comparison.png"\n        plt.savefig(comparison_plot_path, dpi=300, bbox_inches='tight')\n        print(f"模型比较图已保存到: {comparison_plot_path}")\n        \n        plt.show()\n\n\nif __name__ == "__main__":\n    # 测试代码\n    evaluator = ModelEvaluator()\n    \n    # 创建测试数据\n    np.random.seed(42)\n    n_samples = 1000\n    \n    # 分类测试数据\n    y_true_cls = np.random.randint(0, 2, n_samples)\n    y_prob_cls = np.random.random(n_samples)\n    y_pred_cls = (y_prob_cls > 0.5).astype(int)\n    \n    # 回归测试数据\n    y_true_reg = np.random.normal(0, 1, n_samples)\n    y_pred_reg = y_true_reg + np.random.normal(0, 0.3, n_samples)\n    \n    print("🧪 测试模型评估器...")\n    \n    # 测试分类评估\n    cls_results = evaluator.evaluate_classification(y_true_cls, y_pred_cls, y_prob_cls)\n    print(f"分类评估完成，准确率: {cls_results['accuracy']:.3f}")\n    \n    # 测试回归评估\n    reg_results = evaluator.evaluate_regression(y_true_reg, y_pred_reg)\n    print(f"回归评估完成，R²: {reg_results['r2']:.3f}")\n    \n    print("✅ 模型评估器测试完成")
#!/usr/bin/env python3
"""
超参数优化器

功能：
1. 基于Hyperopt的贝叶斯优化
2. 网格搜索
3. 随机搜索
4. 参数空间定义
"""

import numpy as np
import polars as pl
from typing import Dict, List, Optional, Tuple, Any, Callable
from hyperopt import fmin, tpe, hp, Trials, STATUS_OK
from sklearn.model_selection import cross_val_score, TimeSeriesSplit
import lightgbm as lgb
import time
import joblib
from pathlib import Path

from .lgb_trainer import LGBTrainer


class HyperoptOptimizer:
    """
    超参数优化器
    
    使用不同的优化策略寻找最优超参数
    """
    
    def __init__(self, task_type: str = 'classification'):
        """
        初始化优化器
        
        Args:
            task_type: 任务类型 ('classification', 'regression')
        """
        self.task_type = task_type
        self.trainer = LGBTrainer(task_type)
        self.best_params = None
        self.best_score = None
        self.optimization_history = []
        
    def get_parameter_space(self, space_type: str = 'default') -> Dict[str, Any]:
        """
        获取参数搜索空间
        
        Args:
            space_type: 空间类型 ('default', 'large', 'small')
            
        Returns:
            参数空间定义
        """
        if space_type == 'small':
            # 小搜索空间，快速测试
            space = {
                'num_leaves': hp.choice('num_leaves', [15, 31, 63]),
                'learning_rate': hp.choice('learning_rate', [0.01, 0.05, 0.1]),
                'feature_fraction': hp.choice('feature_fraction', [0.8, 0.9]),
                'bagging_fraction': hp.choice('bagging_fraction', [0.8, 0.9]),
                'max_depth': hp.choice('max_depth', [-1, 6, 8])
            }
            
        elif space_type == 'large':
            # 大搜索空间，详细优化
            space = {
                'num_leaves': hp.choice('num_leaves', [15, 31, 63, 127, 255]),
                'learning_rate': hp.loguniform('learning_rate', np.log(0.005), np.log(0.2)),
                'feature_fraction': hp.uniform('feature_fraction', 0.6, 1.0),
                'bagging_fraction': hp.uniform('bagging_fraction', 0.6, 1.0),
                'bagging_freq': hp.choice('bagging_freq', [0, 1, 5, 10]),
                'max_depth': hp.choice('max_depth', [-1, 3, 5, 7, 9, 12]),
                'min_data_in_leaf': hp.choice('min_data_in_leaf', [10, 20, 50, 100]),
                'lambda_l1': hp.uniform('lambda_l1', 0, 10),
                'lambda_l2': hp.uniform('lambda_l2', 0, 10),
                'min_gain_to_split': hp.uniform('min_gain_to_split', 0, 5)
            }
            
        else:  # default
            # 默认搜索空间，平衡效果和速度
            space = {
                'num_leaves': hp.choice('num_leaves', [15, 31, 63, 127]),
                'learning_rate': hp.choice('learning_rate', [0.01, 0.03, 0.05, 0.1]),
                'feature_fraction': hp.uniform('feature_fraction', 0.7, 1.0),
                'bagging_fraction': hp.uniform('bagging_fraction', 0.7, 1.0),
                'bagging_freq': hp.choice('bagging_freq', [1, 5, 10]),
                'max_depth': hp.choice('max_depth', [-1, 6, 8, 10]),
                'min_data_in_leaf': hp.choice('min_data_in_leaf', [20, 50, 100])
            }
        
        return space
    
    def objective_function(self, 
                          params: Dict[str, Any],
                          train_df: pl.DataFrame,
                          val_df: Optional[pl.DataFrame],
                          target_column: str,
                          feature_columns: List[str],
                          cv_folds: int = 3) -> Dict[str, Any]:
        """
        目标函数（用于优化）
        
        Args:
            params: 待评估的参数
            train_df: 训练数据
            val_df: 验证数据
            target_column: 目标列名
            feature_columns: 特征列名
            cv_folds: 交叉验证折数
            
        Returns:
            优化结果
        """
        try:
            # 添加固定参数
            full_params = self.trainer.default_params.copy()
            full_params.update(params)
            
            # 确保整数参数是整数类型
            int_params = ['num_leaves', 'max_depth', 'min_data_in_leaf', 'bagging_freq']
            for param in int_params:
                if param in full_params:
                    full_params[param] = int(full_params[param])
            
            if val_df is not None and not val_df.is_empty():
                # 使用单次训练验证
                self.trainer.train(
                    train_df, val_df, target_column, feature_columns, 
                    full_params, num_boost_round=500, early_stopping_rounds=50
                )
                
                # 评估验证集
                eval_results = self.trainer.evaluate(val_df, target_column, feature_columns)
                
                if self.task_type == 'classification':
                    score = eval_results.get('auc', eval_results.get('accuracy', 0))
                    loss = 1 - score  # 最小化损失
                else:
                    score = eval_results.get('r2', 0)
                    loss = 1 - score if score > 0 else abs(score) + 1
                
            else:
                # 使用交叉验证
                cv_results = self.trainer.cross_validate(
                    train_df, target_column, feature_columns, 
                    cv_folds, full_params, time_series_split=True
                )
                
                score = cv_results['mean_val_score']
                loss = 1 - score if score > 0 else abs(score) + 1
            
            # 记录历史
            self.optimization_history.append({
                'params': params.copy(),
                'score': score,
                'loss': loss,
                'timestamp': time.time()
            })
            
            return {'loss': loss, 'status': STATUS_OK, 'score': score}
            
        except Exception as e:
            print(f"❌ 参数评估失败: {e}")
            return {'loss': 999, 'status': STATUS_OK, 'score': 0}
    
    def optimize_hyperopt(self, 
                         train_df: pl.DataFrame,
                         target_column: str,
                         feature_columns: List[str],
                         val_df: Optional[pl.DataFrame] = None,
                         max_evals: int = 100,
                         space_type: str = 'default',
                         cv_folds: int = 3) -> Dict[str, Any]:
        """
        使用Hyperopt进行贝叶斯优化
        
        Args:
            train_df: 训练数据
            target_column: 目标列名
            feature_columns: 特征列名
            val_df: 验证数据
            max_evals: 最大评估次数
            space_type: 参数空间类型
            cv_folds: 交叉验证折数
            
        Returns:
            最优参数和结果
        """
        print(f"🚀 开始Hyperopt优化，最大评估次数: {max_evals}")
        
        # 获取参数空间
        space = self.get_parameter_space(space_type)
        
        # 创建优化目标函数
        def objective(params):
            return self.objective_function(
                params, train_df, val_df, target_column, feature_columns, cv_folds
            )
        
        # 运行优化
        trials = Trials()
        
        best_params = fmin(
            fn=objective,
            space=space,
            algo=tpe.suggest,
            max_evals=max_evals,
            trials=trials,
            verbose=True
        )
        
        # 获取最佳结果
        best_trial = trials.best_trial
        best_score = 1 - best_trial['result']['loss']
        
        self.best_params = best_params
        self.best_score = best_score
        
        print(f"✅ 优化完成，最佳分数: {best_score:.4f}")
        print(f"最佳参数: {best_params}")
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'trials': trials,
            'optimization_history': self.optimization_history
        }
    
    def grid_search(self, 
                   train_df: pl.DataFrame,
                   target_column: str,
                   feature_columns: List[str],
                   param_grid: Dict[str, List],
                   val_df: Optional[pl.DataFrame] = None,
                   cv_folds: int = 3) -> Dict[str, Any]:
        """
        网格搜索
        
        Args:
            train_df: 训练数据
            target_column: 目标列名
            feature_columns: 特征列名
            param_grid: 参数网格
            val_df: 验证数据
            cv_folds: 交叉验证折数
            
        Returns:
            最优参数和结果
        """
        from itertools import product
        
        print(f"🚀 开始网格搜索...")
        
        # 生成所有参数组合
        param_names = list(param_grid.keys())
        param_values = list(param_grid.values())
        param_combinations = list(product(*param_values))
        
        print(f"总共 {len(param_combinations)} 种参数组合")
        
        best_score = float('-inf')
        best_params = None
        all_results = []
        
        for i, param_combo in enumerate(param_combinations):
            print(f"测试参数组合 {i+1}/{len(param_combinations)}")
            
            # 构建参数字典
            params = dict(zip(param_names, param_combo))
            
            # 评估参数
            result = self.objective_function(
                params, train_df, val_df, target_column, feature_columns, cv_folds
            )
            
            score = result['score']
            all_results.append({
                'params': params.copy(),
                'score': score,
                'loss': result['loss']
            })
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  🎯 新的最佳分数: {best_score:.4f}")
        
        self.best_params = best_params
        self.best_score = best_score
        
        print(f"✅ 网格搜索完成，最佳分数: {best_score:.4f}")
        print(f"最佳参数: {best_params}")
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'all_results': all_results
        }
    
    def random_search(self, 
                     train_df: pl.DataFrame,
                     target_column: str,
                     feature_columns: List[str],
                     param_distributions: Dict[str, Any],
                     n_iter: int = 50,
                     val_df: Optional[pl.DataFrame] = None,
                     cv_folds: int = 3) -> Dict[str, Any]:
        """
        随机搜索
        
        Args:
            train_df: 训练数据
            target_column: 目标列名
            feature_columns: 特征列名
            param_distributions: 参数分布
            n_iter: 迭代次数
            val_df: 验证数据
            cv_folds: 交叉验证折数
            
        Returns:
            最优参数和结果
        """
        import random
        
        print(f"🚀 开始随机搜索，迭代次数: {n_iter}")
        
        best_score = float('-inf')
        best_params = None
        all_results = []
        
        for i in range(n_iter):
            print(f"测试参数组合 {i+1}/{n_iter}")
            
            # 随机采样参数
            params = {}
            for param_name, distribution in param_distributions.items():
                if isinstance(distribution, list):
                    params[param_name] = random.choice(distribution)
                elif hasattr(distribution, 'rvs'):  # scipy分布
                    params[param_name] = distribution.rvs()
                elif callable(distribution):  # 自定义函数
                    params[param_name] = distribution()
            
            # 评估参数
            result = self.objective_function(
                params, train_df, val_df, target_column, feature_columns, cv_folds
            )
            
            score = result['score']
            all_results.append({
                'params': params.copy(),
                'score': score,
                'loss': result['loss']
            })
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  🎯 新的最佳分数: {best_score:.4f}")
        
        self.best_params = best_params
        self.best_score = best_score
        
        print(f"✅ 随机搜索完成，最佳分数: {best_score:.4f}")
        print(f"最佳参数: {best_params}")
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'all_results': all_results
        }
    
    def quick_optimize(self, 
                      train_df: pl.DataFrame,
                      target_column: str,
                      feature_columns: List[str],
                      val_df: Optional[pl.DataFrame] = None) -> Dict[str, Any]:
        """
        快速优化（预设的一些好参数组合）
        
        Args:
            train_df: 训练数据
            target_column: 目标列名
            feature_columns: 特征列名
            val_df: 验证数据
            
        Returns:
            最优参数和结果
        """
        print("🚀 开始快速优化...")
        
        # 预设的一些好参数组合
        preset_params = [
            # 保守参数
            {
                'num_leaves': 31,
                'learning_rate': 0.05,
                'feature_fraction': 0.9,
                'bagging_fraction': 0.8,
                'max_depth': -1
            },
            # 高学习率
            {
                'num_leaves': 63,
                'learning_rate': 0.1,
                'feature_fraction': 0.8,
                'bagging_fraction': 0.9,
                'max_depth': 6
            },
            # 深树
            {
                'num_leaves': 127,
                'learning_rate': 0.03,
                'feature_fraction': 0.9,
                'bagging_fraction': 0.8,
                'max_depth': 8
            },
            # 正则化强
            {
                'num_leaves': 31,
                'learning_rate': 0.05,
                'feature_fraction': 0.7,
                'bagging_fraction': 0.7,
                'max_depth': 5,
                'lambda_l1': 5,
                'lambda_l2': 5
            }
        ]
        
        best_score = float('-inf')
        best_params = None
        all_results = []
        
        for i, params in enumerate(preset_params):
            print(f"测试预设参数 {i+1}/{len(preset_params)}")
            
            # 评估参数
            result = self.objective_function(
                params, train_df, val_df, target_column, feature_columns, cv_folds=3
            )
            
            score = result['score']
            all_results.append({
                'params': params.copy(),
                'score': score,
                'loss': result['loss']
            })
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
                print(f"  🎯 新的最佳分数: {best_score:.4f}")
        
        self.best_params = best_params
        self.best_score = best_score
        
        print(f"✅ 快速优化完成，最佳分数: {best_score:.4f}")
        print(f"最佳参数: {best_params}")
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'all_results': all_results
        }
    
    def save_optimization_results(self, results: Dict[str, Any], output_path: str):
        """
        保存优化结果
        
        Args:
            results: 优化结果
            output_path: 输出路径
        """
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存结果
        joblib.dump(results, output_path)
        
        # 保存人类可读的报告
        report_path = str(output_path).replace('.pkl', '_report.txt')
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("LightGBM超参数优化报告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"任务类型: {self.task_type}\n")
            f.write(f"最佳分数: {results['best_score']:.4f}\n")
            f.write(f"最佳参数:\n")
            for param, value in results['best_params'].items():
                f.write(f"  {param}: {value}\n")
            f.write(f"\n优化历史记录数: {len(self.optimization_history)}\n")
        
        print(f"✅ 优化结果已保存到: {output_path}")


if __name__ == "__main__":
    # 测试代码
    import random
    from datetime import datetime, timedelta
    
    # 创建测试数据
    n_rows = 500
    start_date = datetime(2024, 1, 1)
    
    test_data = {
        'timestamp': [start_date + timedelta(hours=i) for i in range(n_rows)],
        'feature1': [random.random() * 100 for _ in range(n_rows)],
        'feature2': [random.random() * 50 for _ in range(n_rows)],
        'feature3': [random.random() * 10 for _ in range(n_rows)],
        'target': [random.randint(0, 1) for _ in range(n_rows)]
    }
    
    df = pl.DataFrame(test_data)
    
    # 分割数据
    train_size = int(0.8 * len(df))
    train_df = df[:train_size]
    val_df = df[train_size:]
    
    feature_columns = ['feature1', 'feature2', 'feature3']
    
    # 测试优化器
    print("🧪 测试超参数优化器...")
    
    optimizer = HyperoptOptimizer(task_type='classification')
    
    # 快速优化测试
    results = optimizer.quick_optimize(
        train_df, 'target', feature_columns, val_df
    )
    
    print("✅ 优化器测试完成")
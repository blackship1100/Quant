#!/usr/bin/env python3
"""
LightGBM训练器

功能：
1. LightGBM模型训练
2. 交叉验证
3. 早停机制
4. 模型预测
"""

import lightgbm as lgb
import numpy as np
import polars as pl
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any, Union
from sklearn.model_selection import KFold, TimeSeriesSplit
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib
import warnings
from pathlib import Path

warnings.filterwarnings('ignore')


class LGBTrainer:
    """
    LightGBM训练器
    
    支持分类和回归任务的LightGBM模型训练
    """
    
    def __init__(self, task_type: str = 'classification'):
        """
        初始化训练器
        
        Args:
            task_type: 任务类型 ('classification', 'regression')
        """
        self.task_type = task_type
        self.model = None
        self.feature_importance = None
        self.cv_results = None
        self.best_params = None
        
        # 默认参数
        self.default_params = self._get_default_params()
    
    def _get_default_params(self) -> Dict[str, Any]:
        """获取默认参数"""
        base_params = {
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.9,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'random_state': 42,
            'n_jobs': -1
        }
        
        if self.task_type == 'classification':
            base_params.update({
                'objective': 'binary',
                'metric': 'binary_logloss',
                'is_unbalance': True
            })
        else:  # regression
            base_params.update({
                'objective': 'regression',
                'metric': 'rmse'
            })
        
        return base_params
    
    def prepare_data(self, 
                     df: pl.DataFrame,
                     target_column: str,
                     feature_columns: Optional[List[str]] = None) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        准备训练数据
        
        Args:
            df: 输入DataFrame
            target_column: 目标列名
            feature_columns: 特征列名列表
            
        Returns:
            (特征矩阵, 目标向量, 特征名列表)
        """
        if feature_columns is None:
            # 自动选择数值型特征列
            feature_columns = [col for col in df.columns 
                             if col != target_column and 
                             not col.startswith('timestamp') and
                             col != 'symbol' and
                             df[col].dtype in [pl.Float64, pl.Float32, pl.Int64, pl.Int32]]
        
        # 过滤实际存在的列
        available_features = [col for col in feature_columns if col in df.columns]
        
        if not available_features:
            raise ValueError("没有可用的特征列")
        
        # 提取特征和目标
        X = df.select(available_features).to_numpy()
        y = df[target_column].to_numpy()
        
        # 处理缺失值
        X = np.nan_to_num(X, nan=0.0)
        y = np.nan_to_num(y, nan=0.0)
        
        print(f"✅ 数据准备完成，特征数: {len(available_features)}, 样本数: {len(X)}")
        
        return X, y, available_features
    
    def train(self, 
              train_df: pl.DataFrame,
              val_df: Optional[pl.DataFrame],
              target_column: str,
              feature_columns: Optional[List[str]] = None,
              params: Optional[Dict[str, Any]] = None,
              num_boost_round: int = 1000,
              early_stopping_rounds: int = 100) -> lgb.Booster:
        """
        训练LightGBM模型
        
        Args:
            train_df: 训练数据
            val_df: 验证数据
            target_column: 目标列名
            feature_columns: 特征列名
            params: 训练参数
            num_boost_round: 最大训练轮数
            early_stopping_rounds: 早停轮数
            
        Returns:
            训练好的模型
        """
        # 使用默认参数并更新
        train_params = self.default_params.copy()
        if params:
            train_params.update(params)
        
        # 准备训练数据
        X_train, y_train, feature_names = self.prepare_data(
            train_df, target_column, feature_columns
        )
        
        train_data = lgb.Dataset(X_train, label=y_train, feature_name=feature_names)
        
        # 准备验证数据
        valid_sets = [train_data]
        valid_names = ['train']
        
        if val_df is not None and not val_df.is_empty():
            X_val, y_val, _ = self.prepare_data(val_df, target_column, feature_names)
            val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
            valid_sets.append(val_data)
            valid_names.append('val')
        
        print(f"🚀 开始训练LightGBM模型 ({self.task_type})...")
        print(f"训练参数: {train_params}")
        
        # 训练模型
        callbacks = []
        if val_df is not None:
            callbacks.append(lgb.early_stopping(early_stopping_rounds))
            callbacks.append(lgb.log_evaluation(100))
        
        self.model = lgb.train(
            train_params,
            train_data,
            num_boost_round=num_boost_round,
            valid_sets=valid_sets,
            valid_names=valid_names,
            callbacks=callbacks
        )
        
        # 保存特征重要性
        self.feature_importance = {
            feature_names[i]: importance 
            for i, importance in enumerate(self.model.feature_importance())
        }
        
        print("✅ 模型训练完成")
        return self.model
    
    def cross_validate(self, 
                       df: pl.DataFrame,
                       target_column: str,
                       feature_columns: Optional[List[str]] = None,
                       cv_folds: int = 5,
                       params: Optional[Dict[str, Any]] = None,
                       time_series_split: bool = True) -> Dict[str, List[float]]:
        """
        交叉验证
        
        Args:
            df: 输入数据
            target_column: 目标列名
            feature_columns: 特征列名
            cv_folds: 交叉验证折数
            params: 训练参数
            time_series_split: 是否使用时间序列分割
            
        Returns:
            交叉验证结果
        """
        # 准备数据
        X, y, feature_names = self.prepare_data(df, target_column, feature_columns)
        
        # 使用参数
        train_params = self.default_params.copy()
        if params:
            train_params.update(params)
        
        # 选择交叉验证策略
        if time_series_split:
            cv = TimeSeriesSplit(n_splits=cv_folds)
        else:
            cv = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
        
        print(f"🔄 开始{cv_folds}折交叉验证...")
        
        # 存储结果
        cv_results = {
            'train_scores': [],
            'val_scores': [],
            'feature_importance': []
        }
        
        for fold, (train_idx, val_idx) in enumerate(cv.split(X)):
            print(f"处理第 {fold + 1} 折...")
            
            X_train_fold, X_val_fold = X[train_idx], X[val_idx]
            y_train_fold, y_val_fold = y[train_idx], y[val_idx]
            
            # 创建数据集
            train_data = lgb.Dataset(X_train_fold, label=y_train_fold)
            val_data = lgb.Dataset(X_val_fold, label=y_val_fold, reference=train_data)
            
            # 训练模型
            model = lgb.train(
                train_params,
                train_data,
                num_boost_round=500,
                valid_sets=[val_data],
                callbacks=[lgb.early_stopping(50), lgb.log_evaluation(0)]
            )
            
            # 预测和评估
            train_pred = model.predict(X_train_fold)
            val_pred = model.predict(X_val_fold)
            
            # 计算分数
            if self.task_type == 'classification':
                train_pred_binary = (train_pred > 0.5).astype(int)
                val_pred_binary = (val_pred > 0.5).astype(int)
                
                train_score = accuracy_score(y_train_fold, train_pred_binary)
                val_score = accuracy_score(y_val_fold, val_pred_binary)
            else:  # regression
                train_score = r2_score(y_train_fold, train_pred)
                val_score = r2_score(y_val_fold, val_pred)
            
            cv_results['train_scores'].append(train_score)
            cv_results['val_scores'].append(val_score)
            cv_results['feature_importance'].append(model.feature_importance())
            
            print(f"  训练分数: {train_score:.4f}, 验证分数: {val_score:.4f}")
        
        # 计算平均结果
        cv_results['mean_train_score'] = np.mean(cv_results['train_scores'])
        cv_results['mean_val_score'] = np.mean(cv_results['val_scores'])
        cv_results['std_val_score'] = np.std(cv_results['val_scores'])
        
        # 平均特征重要性
        mean_importance = np.mean(cv_results['feature_importance'], axis=0)
        cv_results['mean_feature_importance'] = {
            feature_names[i]: importance 
            for i, importance in enumerate(mean_importance)
        }
        
        self.cv_results = cv_results
        
        print(f"✅ 交叉验证完成")
        print(f"平均验证分数: {cv_results['mean_val_score']:.4f} ± {cv_results['std_val_score']:.4f}")
        
        return cv_results
    
    def predict(self, 
                df: pl.DataFrame,
                feature_columns: Optional[List[str]] = None) -> np.ndarray:
        """
        模型预测
        
        Args:
            df: 输入数据
            feature_columns: 特征列名
            
        Returns:
            预测结果
        """
        if self.model is None:
            raise ValueError("模型未训练，请先调用train方法")
        
        # 准备预测数据
        if feature_columns is None:
            # 使用训练时的特征
            if hasattr(self.model, 'feature_name'):
                feature_columns = self.model.feature_name()
            else:
                raise ValueError("无法确定特征列，请提供feature_columns参数")
        
        # 检查特征列是否存在
        available_features = [col for col in feature_columns if col in df.columns]
        if len(available_features) != len(feature_columns):
            missing_features = set(feature_columns) - set(available_features)
            print(f"⚠️ 缺少特征列: {missing_features}")
        
        X = df.select(available_features).to_numpy()
        X = np.nan_to_num(X, nan=0.0)
        
        # 预测
        predictions = self.model.predict(X)
        
        return predictions
    
    def evaluate(self, 
                 df: pl.DataFrame,
                 target_column: str,
                 feature_columns: Optional[List[str]] = None) -> Dict[str, float]:
        """
        模型评估
        
        Args:
            df: 测试数据
            target_column: 目标列名
            feature_columns: 特征列名
            
        Returns:
            评估指标
        """
        if self.model is None:
            raise ValueError("模型未训练，请先调用train方法")
        
        # 获取预测和真实值
        predictions = self.predict(df, feature_columns)
        y_true = df[target_column].to_numpy()
        y_true = np.nan_to_num(y_true, nan=0.0)
        
        metrics = {}
        
        if self.task_type == 'classification':
            # 分类指标
            y_pred_binary = (predictions > 0.5).astype(int)
            
            metrics['accuracy'] = accuracy_score(y_true, y_pred_binary)
            metrics['precision'] = precision_score(y_true, y_pred_binary, average='weighted', zero_division=0)
            metrics['recall'] = recall_score(y_true, y_pred_binary, average='weighted', zero_division=0)
            metrics['f1'] = f1_score(y_true, y_pred_binary, average='weighted', zero_division=0)
            
            # 计算AUC（如果是二分类）
            try:
                from sklearn.metrics import roc_auc_score
                metrics['auc'] = roc_auc_score(y_true, predictions)
            except:
                metrics['auc'] = 0.0
                
        else:  # regression
            # 回归指标
            metrics['rmse'] = np.sqrt(mean_squared_error(y_true, predictions))
            metrics['mae'] = mean_absolute_error(y_true, predictions)
            metrics['r2'] = r2_score(y_true, predictions)
            
            # 计算方向准确率
            y_true_diff = np.diff(y_true)
            pred_diff = np.diff(predictions)
            direction_accuracy = np.mean(np.sign(y_true_diff) == np.sign(pred_diff))
            metrics['direction_accuracy'] = direction_accuracy
        
        return metrics
    
    def get_feature_importance(self, top_k: int = 20) -> Dict[str, float]:
        """
        获取特征重要性
        
        Args:
            top_k: 返回前k个重要特征
            
        Returns:
            特征重要性字典
        """
        if self.feature_importance is None:
            return {}
        
        # 按重要性排序
        sorted_importance = sorted(
            self.feature_importance.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        
        return dict(sorted_importance[:top_k])
    
    def save_model(self, model_path: str):
        """
        保存模型
        
        Args:
            model_path: 模型保存路径
        """
        if self.model is None:
            raise ValueError("模型未训练，无法保存")
        
        model_dir = Path(model_path).parent
        model_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存LightGBM模型
        self.model.save_model(model_path)
        
        # 保存额外信息
        model_info = {
            'task_type': self.task_type,
            'feature_importance': self.feature_importance,
            'cv_results': self.cv_results,
            'best_params': self.best_params
        }
        
        info_path = str(model_path).replace('.txt', '_info.pkl')
        joblib.dump(model_info, info_path)
        
        print(f"✅ 模型已保存到: {model_path}")
    
    def load_model(self, model_path: str):
        """
        加载模型
        
        Args:
            model_path: 模型路径
        """
        # 加载LightGBM模型
        self.model = lgb.Booster(model_file=model_path)
        
        # 加载额外信息
        info_path = str(model_path).replace('.txt', '_info.pkl')
        if Path(info_path).exists():
            model_info = joblib.load(info_path)
            self.task_type = model_info.get('task_type', 'classification')
            self.feature_importance = model_info.get('feature_importance', {})
            self.cv_results = model_info.get('cv_results', None)
            self.best_params = model_info.get('best_params', None)
        
        print(f"✅ 模型已加载: {model_path}")


if __name__ == "__main__":
    # 测试代码
    import random
    from datetime import datetime, timedelta
    
    # 创建测试数据
    n_rows = 1000
    start_date = datetime(2024, 1, 1)
    
    test_data = {
        'timestamp': [start_date + timedelta(hours=i) for i in range(n_rows)],
        'feature1': [random.random() * 100 for _ in range(n_rows)],
        'feature2': [random.random() * 50 for _ in range(n_rows)],
        'feature3': [random.random() * 10 for _ in range(n_rows)],
        'target_binary': [random.randint(0, 1) for _ in range(n_rows)],
        'target_regression': [random.random() * 10 - 5 for _ in range(n_rows)]
    }
    
    df = pl.DataFrame(test_data)
    
    # 分割数据
    train_size = int(0.7 * len(df))
    val_size = int(0.15 * len(df))
    
    train_df = df[:train_size]
    val_df = df[train_size:train_size + val_size]
    test_df = df[train_size + val_size:]
    
    feature_columns = ['feature1', 'feature2', 'feature3']
    
    # 测试分类任务
    print("🧪 测试分类任务...")
    classifier = LGBTrainer(task_type='classification')
    
    # 训练模型
    classifier.train(
        train_df, val_df, 
        target_column='target_binary',
        feature_columns=feature_columns
    )
    
    # 评估模型
    eval_results = classifier.evaluate(test_df, 'target_binary', feature_columns)
    print(f"分类评估结果: {eval_results}")
    
    # 特征重要性
    importance = classifier.get_feature_importance()
    print(f"特征重要性: {importance}")
    
    # 测试回归任务
    print("\n🧪 测试回归任务...")
    regressor = LGBTrainer(task_type='regression')
    
    # 交叉验证
    cv_results = regressor.cross_validate(
        train_df, 
        target_column='target_regression',
        feature_columns=feature_columns,
        cv_folds=3
    )
    print(f"交叉验证结果: {cv_results['mean_val_score']:.4f}")
    
    print("✅ LightGBM训练器测试完成")
#!/usr/bin/env python3
"""
数据集构建器

功能：
1. 整合因子收集、标签生成、数据预处理
2. 构建ML训练数据集
3. 数据集版本管理
4. 并行处理多个交易对
"""

import os
import polars as pl
import joblib
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
from pathlib import Path

from .factor_collector import FactorCollector
from .label_generator import LabelGenerator, LabelType
from .data_preprocessor import DataPreprocessor


class DatasetBuilder:
    """
    数据集构建器
    
    统一管理从数据收集到ML数据集构建的整个流程
    """
    
    def __init__(self, data_path: str = "/home/jovyan/work/lxk/quant/crypto_download"):
        self.data_path = data_path
        self.factor_collector = FactorCollector(data_path)
        self.label_generator = LabelGenerator()
        self.preprocessor = DataPreprocessor()
        
        # 创建输出目录
        self.output_dir = Path("/home/jovyan/work/lxk/quant/ml_lightgbm/results/datasets")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def build_dataset(self, 
                      config: Dict[str, Any],
                      dataset_name: Optional[str] = None) -> Dict[str, Any]:
        """
        构建ML数据集
        
        Args:
            config: 构建配置
            dataset_name: 数据集名称
            
        Returns:
            构建结果信息
        """
        if dataset_name is None:
            dataset_name = f"dataset_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        print(f"🚀 开始构建数据集: {dataset_name}")
        
        # 1. 提取配置参数
        symbols = config.get('symbols', ['BTCUSDT'])
        start_date = config.get('start_date', '2024-01-01')
        end_date = config.get('end_date', '2024-12-31')
        factor_configs = config.get('factor_configs', {})
        label_config = config.get('label_config', {})
        preprocessing_config = config.get('preprocessing_config', {})
        
        print(f"交易对: {symbols}")
        print(f"时间范围: {start_date} 到 {end_date}")
        print(f"因子数量: {len(factor_configs)}")
        
        # 2. 收集因子数据
        print("\n📊 收集因子数据...")
        factor_matrix = self.factor_collector.collect_factor_matrix(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            factor_configs=factor_configs
        )
        
        if not factor_matrix:
            raise ValueError("没有收集到任何因子数据")
        
        # 3. 生成标签
        print("\n🎯 生成标签...")
        labeled_data = {}
        
        for symbol, df in factor_matrix.items():
            # 生成标签
            labeled_df = self.label_generator.generate_all_labels(
                df,
                price_col='close',
                forward_periods=label_config.get('forward_periods', [1, 3, 5]),
                label_types=label_config.get('label_types', [LabelType.BINARY_RETURN, LabelType.REGRESSION])
            )
            
            # 清理标签
            labeled_df = self.label_generator.clean_labels(labeled_df)
            labeled_data[symbol] = labeled_df
        
        # 4. 合并所有交易对数据
        print("\n🔗 合并数据...")
        all_data = []
        for symbol, df in labeled_data.items():
            df_with_symbol = df.with_columns(pl.lit(symbol).alias('symbol'))
            all_data.append(df_with_symbol)
        
        combined_df = pl.concat(all_data) if all_data else pl.DataFrame()
        
        if combined_df.is_empty():
            raise ValueError("合并后的数据为空")
        
        print(f"合并后数据形状: {combined_df.shape}")
        
        # 5. 数据预处理
        print("\n🛠️ 数据预处理...")
        target_column = label_config.get('target_column', 'label_binary_1d')
        
        if target_column not in combined_df.columns:
            available_labels = [col for col in combined_df.columns if col.startswith('label_')]
            if available_labels:
                target_column = available_labels[0]
                print(f"⚠️ 目标列不存在，使用: {target_column}")
            else:
                raise ValueError("没有找到可用的标签列")
        
        # 预处理步骤
        preprocessing_steps = preprocessing_config.get('steps', ['missing', 'outliers', 'normalize'])
        processed_df = self.preprocessor.preprocess_pipeline(
            combined_df,
            target_column=target_column,
            steps=preprocessing_steps
        )
        
        # 6. 特征选择
        if preprocessing_config.get('feature_selection', True):
            print("\n🎯 特征选择...")
            k_features = preprocessing_config.get('k_features', 50)
            task_type = 'classification' if 'binary' in target_column or 'multi' in target_column else 'regression'
            
            processed_df, selected_features = self.preprocessor.select_features(
                processed_df,
                target_column=target_column,
                k=k_features,
                task_type=task_type
            )
        else:
            feature_columns = [col for col in processed_df.columns 
                             if col != target_column and not col.startswith('timestamp') and col != 'symbol']
            selected_features = feature_columns
        
        # 7. 数据分割
        print("\n📈 数据分割...")
        train_ratio = preprocessing_config.get('train_ratio', 0.7)
        val_ratio = preprocessing_config.get('val_ratio', 0.15)
        
        train_df, val_df, test_df = self.label_generator.split_by_time(
            processed_df, train_ratio, val_ratio
        )
        
        # 8. 保存数据集
        print("\n💾 保存数据集...")
        dataset_dir = self.output_dir / dataset_name
        dataset_dir.mkdir(exist_ok=True)
        
        # 保存数据
        train_df.write_csv(dataset_dir / "train.csv")
        val_df.write_csv(dataset_dir / "val.csv") 
        test_df.write_csv(dataset_dir / "test.csv")
        processed_df.write_csv(dataset_dir / "full_data.csv")
        
        # 保存元数据
        metadata = {
            'dataset_name': dataset_name,
            'build_time': datetime.now().isoformat(),
            'config': config,
            'symbols': symbols,
            'date_range': [start_date, end_date],
            'target_column': target_column,
            'selected_features': selected_features,
            'data_shapes': {
                'train': train_df.shape,
                'val': val_df.shape,
                'test': test_df.shape,
                'full': processed_df.shape
            },
            'preprocessing_stats': self.preprocessor.preprocessing_stats
        }
        
        # 保存配置和元数据
        joblib.dump(metadata, dataset_dir / "metadata.pkl")
        joblib.dump(config, dataset_dir / "config.pkl")
        
        # 保存预处理器（用于后续预测）
        joblib.dump(self.preprocessor, dataset_dir / "preprocessor.pkl")
        
        print(f"✅ 数据集构建完成，保存在: {dataset_dir}")
        
        return {
            'dataset_name': dataset_name,
            'dataset_dir': str(dataset_dir),
            'metadata': metadata,
            'train_shape': train_df.shape,
            'val_shape': val_df.shape,
            'test_shape': test_df.shape
        }
    
    def load_dataset(self, dataset_name: str) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, Dict]:
        """
        加载已构建的数据集
        
        Args:
            dataset_name: 数据集名称
            
        Returns:
            (训练集, 验证集, 测试集, 元数据)
        """
        dataset_dir = self.output_dir / dataset_name
        
        if not dataset_dir.exists():
            raise ValueError(f"数据集不存在: {dataset_name}")
        
        # 加载数据
        train_df = pl.read_csv(dataset_dir / "train.csv")
        val_df = pl.read_csv(dataset_dir / "val.csv")
        test_df = pl.read_csv(dataset_dir / "test.csv")
        
        # 加载元数据
        metadata = joblib.load(dataset_dir / "metadata.pkl")
        
        print(f"✅ 数据集加载完成: {dataset_name}")
        print(f"训练集: {train_df.shape}")
        print(f"验证集: {val_df.shape}")
        print(f"测试集: {test_df.shape}")
        
        return train_df, val_df, test_df, metadata
    
    def list_datasets(self) -> List[str]:
        """
        列出所有可用的数据集
        
        Returns:
            数据集名称列表
        """
        datasets = []
        
        if self.output_dir.exists():
            for item in self.output_dir.iterdir():
                if item.is_dir() and (item / "metadata.pkl").exists():
                    datasets.append(item.name)
        
        return sorted(datasets)
    
    def get_dataset_info(self, dataset_name: str) -> Dict:
        """
        获取数据集信息
        
        Args:
            dataset_name: 数据集名称
            
        Returns:
            数据集信息
        """
        dataset_dir = self.output_dir / dataset_name
        
        if not dataset_dir.exists():
            raise ValueError(f"数据集不存在: {dataset_name}")
        
        metadata = joblib.load(dataset_dir / "metadata.pkl")
        return metadata
    
    def create_quick_dataset(self, 
                            symbols: List[str] = ['BTCUSDT'],
                            days: int = 90,
                            label_type: str = 'binary') -> str:
        """
        快速创建小型测试数据集
        
        Args:
            symbols: 交易对列表
            days: 数据天数
            label_type: 标签类型
            
        Returns:
            数据集名称
        """
        from datetime import datetime, timedelta
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 基础因子配置
        factor_configs = {
            'rsi': {'period': 14},
            'sma': {'period': 20},
            'rsi_short': {'period': 7},
            'sma_long': {'period': 50}
        }
        
        # 标签配置
        if label_type == 'binary':
            label_types = [LabelType.BINARY_RETURN]
            target_column = 'label_binary_1d'
        elif label_type == 'regression':
            label_types = [LabelType.REGRESSION]
            target_column = 'return_1d'
        else:
            label_types = [LabelType.MULTI_CLASS]
            target_column = 'label_multi_1d'
        
        config = {
            'symbols': symbols,
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d'),
            'factor_configs': factor_configs,
            'label_config': {
                'forward_periods': [1, 3],
                'label_types': label_types,
                'target_column': target_column
            },
            'preprocessing_config': {
                'steps': ['missing', 'normalize'],
                'feature_selection': True,
                'k_features': 20,
                'train_ratio': 0.7,
                'val_ratio': 0.15
            }
        }
        
        dataset_name = f"quick_{label_type}_{days}d"
        result = self.build_dataset(config, dataset_name)
        
        return result['dataset_name']


if __name__ == "__main__":
    # 测试代码
    builder = DatasetBuilder()
    
    print("🧪 测试数据集构建器...")
    
    # 1. 快速创建测试数据集
    try:
        dataset_name = builder.create_quick_dataset(
            symbols=['BTCUSDT'],
            days=30,
            label_type='binary'
        )
        print(f"✅ 快速数据集创建成功: {dataset_name}")
        
        # 2. 列出数据集
        datasets = builder.list_datasets()
        print(f"📋 可用数据集: {datasets}")
        
        # 3. 获取数据集信息
        if datasets:
            info = builder.get_dataset_info(datasets[0])
            print(f"📊 数据集信息: {info['data_shapes']}")
        
        # 4. 加载数据集测试
        if dataset_name in datasets:
            train_df, val_df, test_df, metadata = builder.load_dataset(dataset_name)
            print("✅ 数据集加载测试成功")
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
#!/usr/bin/env python3
"""
因子库适配器

专门用于集成converted_factors_v3因子库的所有因子
"""

import os
import sys
import importlib.util
import inspect
from pathlib import Path
import polars as pl
import numpy as np
from typing import Dict, List, Optional, Any, Tuple, Type
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent.parent))

from market.factors.base import BaseFactor
from events import KlineEvent


class FactorLibraryAdapter:
    """
    因子库适配器
    
    自动发现和加载converted_factors_v3中的所有因子
    """
    
    def __init__(self, factor_library_path: str = "/home/jovyan/work/lxk/quant/market/factors/library/converted_factors_v3"):
        self.factor_library_path = Path(factor_library_path)
        self.available_factors = {}  # {factor_name: factor_class}
        self.factor_instances = {}   # {instance_name: factor_instance}
        self.factor_metadata = {}    # {factor_name: metadata}
        
        # 自动发现所有因子
        self._discover_factors()
    
    def _discover_factors(self) -> None:
        """自动发现因子库中的所有因子"""
        if not self.factor_library_path.exists():
            print(f"❌ 因子库路径不存在: {self.factor_library_path}")
            return
        
        print(f"🔍 开始扫描因子库: {self.factor_library_path}")
        
        # 扫描所有Python文件
        factor_files = list(self.factor_library_path.glob("*.py"))
        
        # 过滤掉特殊文件
        excluded_files = {
            '__init__.py', 'factor_converter.py', 'legacy_adapter.py',
            '因子有效性评估.py', '快速开始示例.py', '批量转换所有因子.py',
            '智能转换器.py', '评估最有效因子.py'
        }
        
        factor_files = [f for f in factor_files if f.name not in excluded_files]
        
        loaded_count = 0
        
        for factor_file in factor_files:
            try:
                factor_classes = self._load_factor_from_file(factor_file)
                if factor_classes:
                    loaded_count += len(factor_classes)
                    for factor_name, factor_class in factor_classes.items():
                        self.available_factors[factor_name] = factor_class
                        
                        # 提取因子元数据
                        self.factor_metadata[factor_name] = self._extract_metadata(factor_class)
                        
            except Exception as e:
                print(f"⚠️ 加载因子文件失败 {factor_file.name}: {e}")
                continue
        
        print(f"✅ 因子库扫描完成，发现 {loaded_count} 个因子")
        print(f"   成功加载: {len(self.available_factors)} 个因子类")
        
        # 显示按类别分组的因子
        self._categorize_factors()
    
    def _load_factor_from_file(self, factor_file: Path) -> Dict[str, Type[BaseFactor]]:
        """从文件中加载因子类"""
        factor_classes = {}
        
        try:
            # 动态导入模块
            spec = importlib.util.spec_from_file_location(factor_file.stem, factor_file)
            if spec is None or spec.loader is None:
                return factor_classes
                
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # 查找因子类
            for name, obj in inspect.getmembers(module, inspect.isclass):
                # 检查是否是BaseFactor的子类且不是BaseFactor本身
                if (issubclass(obj, BaseFactor) and 
                    obj != BaseFactor and 
                    hasattr(obj, '_calculate')):
                    
                    factor_classes[name] = obj
                    
        except Exception as e:
            raise Exception(f"模块导入失败: {e}")
        
        return factor_classes
    
    def _extract_metadata(self, factor_class: Type[BaseFactor]) -> Dict[str, Any]:
        """提取因子元数据"""
        metadata = {
            'class_name': factor_class.__name__,
            'module_name': factor_class.__module__,
            'doc_string': factor_class.__doc__ or "",
            'init_params': [],
            'category': 'unknown'
        }
        
        # 分析__init__方法参数
        try:
            init_signature = inspect.signature(factor_class.__init__)
            for param_name, param in init_signature.parameters.items():
                if param_name not in ['self', 'name']:
                    param_info = {
                        'name': param_name,
                        'default': param.default if param.default != inspect.Parameter.empty else None,
                        'annotation': str(param.annotation) if param.annotation != inspect.Parameter.empty else None
                    }
                    metadata['init_params'].append(param_info)
        except Exception:
            pass
        
        # 根据类名推断因子类别
        class_name = factor_class.__name__.lower()
        if any(keyword in class_name for keyword in ['rsi', 'momentum', 'mtm']):
            metadata['category'] = 'momentum'
        elif any(keyword in class_name for keyword in ['ma', 'ema', 'sma', 'bollinger', 'bb']):
            metadata['category'] = 'trend'
        elif any(keyword in class_name for keyword in ['volume', 'vol', 'obv']):
            metadata['category'] = 'volume'
        elif any(keyword in class_name for keyword in ['price', 'gap', 'high', 'low']):
            metadata['category'] = 'price'
        elif any(keyword in class_name for keyword in ['volatility', 'atr', 'std']):
            metadata['category'] = 'volatility'
        
        return metadata
    
    def _categorize_factors(self) -> None:
        """按类别显示因子"""
        categories = {}
        for factor_name, metadata in self.factor_metadata.items():
            category = metadata['category']
            if category not in categories:
                categories[category] = []
            categories[category].append(factor_name)
        
        print(f"\\n📊 因子分类统计:")
        for category, factors in sorted(categories.items()):
            print(f"   {category}: {len(factors)} 个")
            if len(factors) <= 10:  # 只显示少量因子的详细列表
                print(f"      {', '.join(factors[:5])}{'...' if len(factors) > 5 else ''}")
    
    def get_available_factors(self) -> List[str]:
        """获取所有可用因子名称"""
        return list(self.available_factors.keys())
    
    def get_factors_by_category(self, category: str) -> List[str]:
        """根据类别获取因子"""
        return [
            factor_name for factor_name, metadata in self.factor_metadata.items()
            if metadata['category'] == category
        ]
    
    def get_factor_info(self, factor_name: str) -> Optional[Dict[str, Any]]:
        """获取因子详细信息"""
        if factor_name not in self.factor_metadata:
            return None
        
        metadata = self.factor_metadata[factor_name].copy()
        metadata['available'] = factor_name in self.available_factors
        return metadata
    
    def create_factor_instance(self, 
                              factor_name: str, 
                              instance_name: Optional[str] = None,
                              **params) -> Optional[BaseFactor]:
        """创建因子实例"""
        if factor_name not in self.available_factors:
            print(f"❌ 因子不存在: {factor_name}")
            return None
        
        if instance_name is None:
            instance_name = f"{factor_name}_{hash(str(params)) % 10000}"
        
        try:
            factor_class = self.available_factors[factor_name]
            
            # 构建初始化参数
            init_params = {'name': instance_name}
            init_params.update(params)
            
            # 创建实例
            factor_instance = factor_class(**init_params)
            
            # 缓存实例
            self.factor_instances[instance_name] = factor_instance
            
            return factor_instance
            
        except Exception as e:
            print(f"❌ 创建因子实例失败 {factor_name}: {e}")
            return None
    
    def create_factor_set(self, 
                         factor_configs: Dict[str, Dict[str, Any]]) -> Dict[str, BaseFactor]:
        """批量创建因子实例
        
        Args:
            factor_configs: {instance_name: {'factor_class': 'RsiFactor', 'params': {...}}}
            
        Returns:
            {instance_name: factor_instance}
        """
        factor_set = {}
        
        for instance_name, config in factor_configs.items():
            factor_class_name = config.get('factor_class')
            params = config.get('params', {})
            
            if factor_class_name in self.available_factors:
                factor_instance = self.create_factor_instance(
                    factor_class_name, instance_name, **params
                )
                if factor_instance:
                    factor_set[instance_name] = factor_instance
                    print(f"✅ 创建因子: {instance_name} ({factor_class_name})")
                else:
                    print(f"❌ 创建因子失败: {instance_name}")
            else:
                print(f"⚠️ 因子类不存在: {factor_class_name}")
        
        return factor_set
    
    def get_recommended_factors(self, count: int = 20) -> List[Dict[str, Any]]:
        """获取推荐的因子组合
        
        Args:
            count: 推荐因子数量
            
        Returns:
            推荐的因子配置列表
        """
        recommended = []
        
        # 按类别选择代表性因子
        category_factors = {
            'momentum': ['RsiFactor', 'MtmFactor', 'CmoFactor'],
            'trend': ['MaFactor', 'EmaFactor', 'BollingFactor'],  
            'volume': ['ObvFactor', 'VolumeStdFactor', 'VrFactor'],
            'price': ['GapFactor', 'AvgPriceFactor'],
            'volatility': ['AtrFactor', 'VixBwFactor']
        }
        
        for category, factor_names in category_factors.items():
            for factor_name in factor_names:
                if factor_name in self.available_factors and len(recommended) < count:
                    # 获取因子的推荐参数
                    metadata = self.factor_metadata.get(factor_name, {})
                    init_params = metadata.get('init_params', [])
                    
                    # 构建默认参数
                    default_params = {}
                    for param_info in init_params:
                        param_name = param_info['name']
                        default_value = param_info['default']
                        
                        if param_name == 'period' and default_value is None:
                            default_params[param_name] = 14  # RSI等常用14
                        elif default_value is not None:
                            default_params[param_name] = default_value
                    
                    recommended.append({
                        'factor_class': factor_name,
                        'category': category,
                        'params': default_params,
                        'instance_name': f"{factor_name.replace('Factor', '').lower()}_{default_params.get('period', 'default')}"
                    })
        
        # 填充剩余空间
        remaining_factors = [name for name in self.available_factors.keys() 
                           if not any(name in rec['factor_class'] for rec in recommended)]
        
        for factor_name in remaining_factors[:count - len(recommended)]:
            metadata = self.factor_metadata.get(factor_name, {})
            recommended.append({
                'factor_class': factor_name,
                'category': metadata.get('category', 'unknown'),
                'params': {'period': 14},  # 默认参数
                'instance_name': f"{factor_name.replace('Factor', '').lower()}_14"
            })
        
        return recommended[:count]
    
    def create_comprehensive_factor_set(self, 
                                      categories: Optional[List[str]] = None,
                                      max_factors_per_category: int = 5) -> Dict[str, BaseFactor]:
        """创建全面的因子集合
        
        Args:
            categories: 要包含的因子类别，None表示所有类别
            max_factors_per_category: 每个类别最多选择的因子数
            
        Returns:
            因子实例字典
        """
        if categories is None:
            categories = ['momentum', 'trend', 'volume', 'price', 'volatility', 'unknown']
        
        factor_configs = {}
        
        for category in categories:
            category_factors = self.get_factors_by_category(category)
            selected_factors = category_factors[:max_factors_per_category]
            
            for i, factor_name in enumerate(selected_factors):
                # 为每个因子创建不同参数的版本
                base_params = [
                    {'period': 7},   # 短期
                    {'period': 14},  # 中期  
                    {'period': 21},  # 长期
                ]
                
                for j, params in enumerate(base_params[:2]):  # 限制参数版本数量
                    instance_name = f"{factor_name.replace('Factor', '').lower()}_{params['period']}"
                    
                    if instance_name not in factor_configs:  # 避免重复
                        factor_configs[instance_name] = {
                            'factor_class': factor_name,
                            'params': params
                        }
        
        return self.create_factor_set(factor_configs)
    
    def export_factor_list(self, output_path: str = "/home/jovyan/work/lxk/quant/ml_lightgbm/results/factor_list.csv") -> None:
        """导出因子清单"""
        factor_data = []
        
        for factor_name, metadata in self.factor_metadata.items():
            factor_data.append({
                'factor_name': factor_name,
                'category': metadata['category'],
                'class_name': metadata['class_name'],
                'params_count': len(metadata['init_params']),
                'has_period_param': any(p['name'] == 'period' for p in metadata['init_params']),
                'doc_available': bool(metadata['doc_string'].strip())
            })
        
        # 创建DataFrame并保存
        df = pl.DataFrame(factor_data)
        df.write_csv(output_path)
        
        print(f"✅ 因子清单已导出到: {output_path}")
        print(f"   总计: {len(factor_data)} 个因子")
        
        # 打印统计信息
        category_stats = df.group_by('category').len().sort('len', descending=True)
        print(f"\\n📊 因子类别统计:")
        for row in category_stats.iter_rows(named=True):
            print(f"   {row['category']}: {row['len']} 个")


def main():
    """测试因子库适配器"""
    print("🧪 测试因子库适配器...")
    
    # 创建适配器
    adapter = FactorLibraryAdapter()
    
    # 显示可用因子
    print(f"\\n📋 可用因子数量: {len(adapter.get_available_factors())}")
    
    # 获取推荐因子
    recommended = adapter.get_recommended_factors(10)
    print(f"\\n🎯 推荐因子配置:")
    for rec in recommended[:5]:
        print(f"   {rec['instance_name']}: {rec['factor_class']} {rec['params']}")
    
    # 创建因子实例测试
    print(f"\\n🔧 测试因子实例创建...")
    test_configs = {
        'rsi_14': {'factor_class': 'RsiFactor', 'params': {'period': 14}},
        'ma_20': {'factor_class': 'MaFactor', 'params': {'period': 20}},
    }
    
    factor_set = adapter.create_factor_set(test_configs)
    print(f"✅ 成功创建 {len(factor_set)} 个因子实例")
    
    # 导出因子清单
    adapter.export_factor_list()
    
    print("✅ 因子库适配器测试完成")


if __name__ == "__main__":
    main()
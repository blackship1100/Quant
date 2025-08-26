import os
import importlib
import inspect
from typing import List, Dict, Type
from .base import BaseFactor


class FactorRegistry:
    """因子注册表，用于管理和列出所有可用因子"""
    
    def __init__(self):
        self.factors_dir = os.path.join(os.path.dirname(__file__), 'factors')
        self._factor_classes = {}
        self._load_factors()
    
    def _load_factors(self):
        """动态加载factors目录下的所有因子类"""
        if not os.path.exists(self.factors_dir):
            return
        
        for filename in os.listdir(self.factors_dir):
            if filename.endswith('.py') and filename != '__init__.py':
                module_name = filename[:-3]  # 去掉.py后缀
                try:
                    # 动态导入模块
                    module_path = f'FactorManager.factors.{module_name}'
                    module = importlib.import_module(module_path)
                    
                    # 查找继承自BaseFactor的类
                    for name, obj in inspect.getmembers(module, inspect.isclass):
                        if (issubclass(obj, BaseFactor) and 
                            obj != BaseFactor and 
                            obj.__module__ == module_path):
                            self._factor_classes[name] = obj
                            
                except Exception as e:
                    print(f"加载因子模块 {module_name} 时出错: {e}")
    
    def list_factors(self) -> List[str]:
        """返回所有可用因子的名称列表"""
        return list(self._factor_classes.keys())
    
    def get_factor_info(self) -> Dict[str, Dict]:
        """获取所有因子的详细信息"""
        factor_info = {}
        for name, factor_class in self._factor_classes.items():
            info = {
                'class_name': name,
                'module': factor_class.__module__,
                'doc': factor_class.__doc__ or "无文档说明",
                'default_params': {}
            }
            
            # 尝试获取默认参数
            try:
                temp_instance = factor_class()
                info['default_params'] = temp_instance.params
                info['factor_name'] = temp_instance.name
            except:
                info['factor_name'] = name
                
            factor_info[name] = info
        
        return factor_info
    
    def get_factor_class(self, class_name: str) -> Type[BaseFactor]:
        """根据类名获取因子类"""
        return self._factor_classes.get(class_name)
    
    def create_factor(self, class_name: str, **kwargs) -> BaseFactor:
        """创建因子实例"""
        factor_class = self.get_factor_class(class_name)
        if factor_class is None:
            raise ValueError(f"未找到因子类: {class_name}")
        return factor_class(**kwargs)


def list_all_factors() -> List[str]:
    """便捷函数：列出所有可用因子"""
    registry = FactorRegistry()
    return registry.list_factors()


def get_factor_details() -> Dict[str, Dict]:
    """便捷函数：获取所有因子详情"""
    registry = FactorRegistry()
    return registry.get_factor_info()
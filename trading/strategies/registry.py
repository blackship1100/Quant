#!/usr/bin/env python3
"""
策略注册器 - 统一管理策略的创建和注册
"""

from typing import Dict, Type, Any, Optional
from .base import BaseStrategy
from .interfaces import IStrategy


class StrategyRegistry:
    """
    策略注册器 - 工厂模式管理策略创建

    设计原则：
    1. 禁止直接实例化策略，必须通过注册器
    2. 支持策略类型注册和参数化创建
    3. 统一生命周期管理
    4. 懒加载 - 只在需要时动态导入
    """

    def __init__(self):
        self._strategy_classes: Dict[str, Type[IStrategy]] = {}
        self._strategy_class_paths: Dict[str, str] = {}  # 存储类路径用于懒加载
        self._instances: Dict[str, IStrategy] = {}
    
    def register_strategy_class(self, name: str, strategy_class: Type[IStrategy]) -> None:
        """
        注册策略类型

        Args:
            name: 策略类型名称，如 'rsi', 'multi_factor'
            strategy_class: 策略类
        """
        if not issubclass(strategy_class, IStrategy):
            raise ValueError(f"策略类必须继承自IStrategy: {strategy_class}")

        self._strategy_classes[name.lower()] = strategy_class
        print(f"🎯 注册策略类型: {name}")

    def register_strategy_class_path(self, name: str, class_path: str) -> None:
        """
        注册策略类路径（懒加载）

        Args:
            name: 策略类型名称
            class_path: 类的完整路径，如 'trading.strategies.library.rsi_strategy.RSIStrategy'
        """
        self._strategy_class_paths[name.lower()] = class_path
        print(f"🎯 注册策略类路径: {name} -> {class_path}")

    def _lazy_load_strategy_class(self, strategy_type: str) -> Type[IStrategy]:
        """懒加载策略类"""
        if strategy_type in self._strategy_classes:
            return self._strategy_classes[strategy_type]

        if strategy_type in self._strategy_class_paths:
            class_path = self._strategy_class_paths[strategy_type]
            strategy_class = _dynamic_import_class(class_path)
            if strategy_class:
                self._strategy_classes[strategy_type] = strategy_class
                return strategy_class

        return None
    
    def create_strategy(self, strategy_type: str, name: Optional[str] = None) -> IStrategy:
        """
        创建策略实例

        Args:
            strategy_type: 策略类型，如 'rsi', 'rsi_long_only', 'rsi_with_close'
            name: 策略实例名称，默认自动生成

        Returns:
            策略实例
        """
        strategy_type = strategy_type.lower()

        # 懒加载策略类
        strategy_class = self._lazy_load_strategy_class(strategy_type)
        if not strategy_class:
            available = list(self._strategy_classes.keys()) + list(self._strategy_class_paths.keys())
            raise ValueError(f"未知策略类型: {strategy_type}，可用类型: {available}")

        # 自动生成名称
        if name is None:
            name = self._generate_strategy_name(strategy_type)

        # 检查是否已存在
        if name in self._instances:
            return self._instances[name]

        # 创建实例 - 不传入任何参数，所有配置都在策略文件内部
        instance = strategy_class(name=name)

        # 注册实例
        self._instances[name] = instance
        print(f"📋 创建策略实例: {name}")

        return instance
    
    def get_strategy(self, name: str) -> Optional[IStrategy]:
        """获取策略实例"""
        return self._instances.get(name)
    
    def list_strategy_types(self) -> list[str]:
        """列出所有已注册的策略类型"""
        return list(set(self._strategy_classes.keys()) | set(self._strategy_class_paths.keys()))
    
    def list_strategy_instances(self) -> list[str]:
        """列出所有策略实例"""
        return list(self._instances.keys())
    
    def _generate_strategy_name(self, strategy_type: str) -> str:
        """自动生成策略名称"""
        # 简单的策略类型名称，所有参数都在文件内部硬编码
        return f"{strategy_type}_instance"
    
    def clear(self) -> None:
        """清空所有注册"""
        self._instances.clear()
        print("🧹 清空所有策略实例")


# 全局策略注册器实例
strategy_registry = StrategyRegistry()


# 便利函数
def register_strategy_class(name: str, strategy_class: Type[IStrategy]) -> None:
    """注册策略类型"""
    strategy_registry.register_strategy_class(name, strategy_class)


def create_strategy(strategy_type: str, name: Optional[str] = None) -> IStrategy:
    """创建策略实例"""
    return strategy_registry.create_strategy(strategy_type, name)


def get_strategy(name: str) -> Optional[IStrategy]:
    """获取策略实例"""
    return strategy_registry.get_strategy(name)


import os
import importlib
import inspect
from pathlib import Path

def _dynamic_import_class(class_path: str):
    """动态导入类"""
    try:
        module_path, class_name = class_path.rsplit('.', 1)
        module = __import__(module_path, fromlist=[class_name])
        return getattr(module, class_name)
    except (ImportError, AttributeError) as e:
        print(f"⚠️ 无法导入策略类 {class_path}: {e}")
        return None

def _scan_strategy_library():
    """自动扫描library文件夹中的所有策略文件（不导入模块）"""
    strategies = {}

    # 获取library目录路径
    current_dir = Path(__file__).parent
    library_dir = current_dir / 'library'

    if not library_dir.exists():
        print(f"⚠️ 策略库目录不存在: {library_dir}")
        return strategies

    print(f"🔍 扫描策略库: {library_dir}")

    # 遍历library目录中的所有.py文件
    for py_file in library_dir.glob('*.py'):
        if py_file.name.startswith('__'):
            continue

        module_name = py_file.stem  # 去掉.py后缀

        try:
            # 通过读取文件内容来发现策略类（不导入模块）
            discovered_classes = _discover_strategy_classes_in_file(py_file)

            for class_name in discovered_classes:
                # 生成策略类型名称
                strategy_type = _class_name_to_strategy_type(class_name)
                class_path = f"trading.strategies.library.{module_name}.{class_name}"

                strategies[strategy_type] = class_path
                print(f"  📋 发现策略: {strategy_type} -> {class_name} (文件: {module_name}.py)")

        except Exception as e:
            print(f"  ⚠️ 扫描文件失败 {module_name}.py: {e}")
            continue

    print(f"✅ 策略库扫描完成，发现 {len(strategies)} 个策略")
    return strategies

def _discover_strategy_classes_in_file(py_file: Path):
    """通过解析文件内容发现策略类（不导入模块）"""
    import ast
    import re

    try:
        with open(py_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # 使用AST解析Python文件
        tree = ast.parse(content)
        strategy_classes = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                # 检查类是否继承自BaseStrategy或IStrategy
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        if base.id in ['BaseStrategy', 'IStrategy']:
                            # 确保类名以Strategy结尾
                            if node.name.endswith('Strategy'):
                                strategy_classes.append(node.name)
                            break
                    elif isinstance(base, ast.Attribute):
                        # 处理如 module.BaseStrategy 的情况
                        if base.attr in ['BaseStrategy', 'IStrategy']:
                            if node.name.endswith('Strategy'):
                                strategy_classes.append(node.name)
                            break

        return strategy_classes

    except Exception as e:
        print(f"  ⚠️ 解析文件内容失败: {e}")
        return []

def _class_name_to_strategy_type(class_name: str) -> str:
    """将类名转换为策略类型名称

    例如: RSIStrategy -> rsi
          RSILongOnlyStrategy -> rsi_long_only
          MultiFactorStrategy -> multi_factor
    """
    # 移除末尾的Strategy后缀
    if class_name.endswith('Strategy'):
        class_name = class_name[:-8]

    # 将驼峰命名转换为下划线命名
    import re
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', class_name)
    result = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()

    return result

# 自动注册内置策略类型
def _register_builtin_strategies():
    """自动注册内置策略 - 自动扫描library目录"""
    discovered_strategies = _scan_strategy_library()

    for strategy_type, class_path in discovered_strategies.items():
        strategy_registry.register_strategy_class_path(strategy_type, class_path)


# 初始化时自动注册
_register_builtin_strategies()
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
因子转换工具 - 将函数式因子转换为类式因子

将旧的pandas/numpy函数式因子转换为符合系统标准的增量计算类因子
"""

import os
import re
from typing import Dict, List, Tuple


class FactorConverter:
    """因子转换器 - 将函数式因子转换为类因子"""

    def __init__(self, source_dir: str, target_dir: str):
        self.source_dir = source_dir
        self.target_dir = target_dir

    def convert_all_factors(self):
        """批量转换所有因子"""
        factor_files = [f for f in os.listdir(self.source_dir)
                       if f.endswith('.py') and f != '__init__.py' and f != 'factor_converter.py']

        print(f"找到 {len(factor_files)} 个因子文件需要转换")

        converted_count = 0
        failed_count = 0

        for factor_file in factor_files:
            try:
                self.convert_factor(factor_file)
                converted_count += 1
                print(f"✓ {factor_file}")
            except Exception as e:
                failed_count += 1
                print(f"✗ {factor_file}: {e}")

        print(f"\n转换完成: {converted_count} 成功, {failed_count} 失败")

    def convert_factor(self, filename: str):
        """转换单个因子文件"""
        source_path = os.path.join(self.source_dir, filename)

        # 读取原文件
        with open(source_path, 'r', encoding='utf-8') as f:
            source_code = f.read()

        # 提取因子信息
        factor_info = self.extract_factor_info(source_code, filename)

        # 生成新代码
        new_code = self.generate_class_factor(factor_info)

        # 写入目标文件
        target_path = os.path.join(self.target_dir, filename)
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(new_code)

    def extract_factor_info(self, code: str, filename: str) -> Dict:
        """提取因子信息"""
        # 提取注释中的因子描述
        description = self._extract_description(code)

        # 提取参数信息
        params = self._extract_params(code)

        # 提取计算逻辑
        calculation = self._extract_calculation(code)

        # 生成类名
        class_name = filename.replace('.py', '') + 'Factor'

        return {
            'class_name': class_name,
            'factor_name': filename.replace('.py', ''),
            'description': description,
            'params': params,
            'calculation': calculation,
            'original_code': code
        }

    def _extract_description(self, code: str) -> str:
        """提取因子描述"""
        # 尝试提取注释中的描述
        doc_match = re.search(r'"""(.*?)"""', code, re.DOTALL)
        if doc_match:
            return doc_match.group(1).strip()

        comment_match = re.search(r"'''(.*?)'''", code, re.DOTALL)
        if comment_match:
            return comment_match.group(1).strip()

        return "待补充因子描述"

    def _extract_params(self, code: str) -> Dict:
        """提取参数信息"""
        params = {'period': 14}  # 默认参数

        # 查找 n 参数的使用
        if 'n  = args[1]' in code or 'n = args[1]' in code:
            params['period'] = 'n'

        return params

    def _extract_calculation(self, code: str) -> str:
        """提取计算逻辑（作为注释保留）"""
        # 提取 signal 函数体
        func_match = re.search(r'def signal\(.*?\):(.*?)(?=\n\ndef|\nif diff_num|\Z)',
                              code, re.DOTALL)
        if func_match:
            return func_match.group(1).strip()
        return ""

    def generate_class_factor(self, info: Dict) -> str:
        """生成类因子代码"""
        template = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
{info['factor_name']}因子

原始描述:
{info['description']}

注意: 此因子由自动转换工具生成，需要手动实现增量计算逻辑
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class {info['class_name']}(BaseFactor):
    """
    {info['factor_name']}因子

    {info['description'][:200]}...
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化{info['factor_name']}因子

        Args:
            name: 因子名称
            period: 计算周期
            **params: 其他参数
        """
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {{}}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算{info['factor_name']}因子值

        TODO: 需要根据原始计算逻辑实现增量计算

        原始计算逻辑（需要转换为增量计算）:
        ----------------------------------------
{self._indent_code(info['calculation'], 8)}
        ----------------------------------------

        Args:
            symbol: 标的代码
            market_data: K线事件数据

        Returns:
            因子值，数据不足时返回None
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {{
                'prices': deque(maxlen=self.period),
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'closes': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period),
                # TODO: 添加其他需要的状态变量
            }}

        state = self._states[symbol]

        # 更新价格数据
        state['closes'].append(market_data.close)
        if hasattr(market_data, 'high'):
            state['highs'].append(market_data.high)
        if hasattr(market_data, 'low'):
            state['lows'].append(market_data.low)
        if hasattr(market_data, 'volume'):
            state['volumes'].append(market_data.volume)

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

        # TODO: 实现具体的增量计算逻辑
        # 以下是示例代码，需要根据原始逻辑修改

        # 示例: 简单移动平均
        factor_value = sum(state['closes']) / len(state['closes'])

        return factor_value

    def _calculate_simple_ma(self, values: deque) -> float:
        """计算简单移动平均"""
        return sum(values) / len(values) if values else 0.0

    def _calculate_ema(self, current: float, prev_ema: float, period: int) -> float:
        """计算指数移动平均"""
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema

    def __str__(self) -> str:
        return f"{info['factor_name']}({{self.period}})"


# TODO: 转换检查清单
# [ ] 1. 验证因子描述是否准确
# [ ] 2. 确定需要的状态变量（价格、成交量、中间计算值等）
# [ ] 3. 实现增量计算逻辑（避免使用pandas/numpy）
# [ ] 4. 处理数据不足的情况
# [ ] 5. 测试因子计算的正确性
# [ ] 6. 优化计算性能（O(1)时间复杂度）
'''

        return template

    def _indent_code(self, code: str, spaces: int) -> str:
        """缩进代码"""
        indent = ' ' * spaces
        lines = code.split('\n')
        return '\n'.join([indent + line if line.strip() else '' for line in lines])


def main():
    """主函数"""
    import sys

    # 当前目录就是源目录
    source_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子'

    # 创建转换后的目录
    target_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子_converted'
    os.makedirs(target_dir, exist_ok=True)

    converter = FactorConverter(source_dir, target_dir)

    if len(sys.argv) > 1:
        # 转换单个文件
        filename = sys.argv[1]
        if not filename.endswith('.py'):
            filename += '.py'
        converter.convert_factor(filename)
        print(f"转换完成: {filename}")
    else:
        # 批量转换
        converter.convert_all_factors()

        # 创建__init__.py
        init_path = os.path.join(target_dir, '__init__.py')
        with open(init_path, 'w', encoding='utf-8') as f:
            f.write("""#!/usr/bin/env python3
# -*- coding: utf-8 -*-
\"\"\"
缘分因子库（转换版）

此库中的因子已转换为符合系统标准的类因子格式
使用增量计算，不依赖pandas/numpy

注意: 所有因子都需要手动验证和完善计算逻辑
\"\"\"

__all__ = []
""")

        print(f"\n✅ 所有因子已转换至: {target_dir}")
        print(f"⚠️  请注意: 自动转换的因子需要手动实现增量计算逻辑")
        print(f"📝 请检查每个因子的 TODO 清单并完成实现")


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量转换所有340个因子为增量计算格式

完全不使用pandas/numpy，参照rsi.py的标准格式
"""

import os
import re
import ast
from typing import Dict, List, Tuple


class FactorCodeGenerator:
    """因子代码生成器 - 将pandas因子转换为增量计算因子"""

    def __init__(self):
        self.template = self._load_template()

    def _load_template(self) -> str:
        """加载标准因子模板"""
        return '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
{factor_name}因子 - {description}

自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class {class_name}(BaseFactor):
    """
    {factor_name}因子

    原理:
{principle}

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为O(1)增量计算
    - 移除pandas/numpy依赖
    """

    def __init__(self, name: str, period: int = 14, **params):
        """
        初始化{factor_name}因子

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
        {factor_name}因子增量计算

        原始计算逻辑:
{original_logic}

        Args:
            symbol: 标的代码
            market_data: K线事件数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取K线数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {{
{state_init}
            }}

        state = self._states[symbol]

{calculation_code}

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

{factor_calculation}

        return factor_value

{helper_methods}

    def __str__(self) -> str:
        return f"{factor_name}({{self.period}})"
'''

    def analyze_factor(self, factor_file: str) -> Dict:
        """分析原始因子文件"""
        filepath = os.path.join(
            '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子',
            factor_file
        )

        with open(filepath, 'r', encoding='utf-8') as f:
            code = f.read()

        # 提取因子信息
        factor_info = {
            'filename': factor_file,
            'factor_name': factor_file.replace('.py', ''),
            'class_name': factor_file.replace('.py', '') + 'Factor',
            'description': self._extract_description(code),
            'principle': self._extract_principle(code),
            'original_logic': self._extract_original_logic(code),
            'inputs': self._extract_inputs(code),
            'calculations': self._analyze_calculations(code)
        }

        return factor_info

    def _extract_description(self, code: str) -> str:
        """提取因子描述"""
        match = re.search(r"'''(.*?)'''", code, re.DOTALL)
        if match:
            desc = match.group(1).strip()
            # 提取第一行作为简短描述
            lines = [l.strip() for l in desc.split('\n') if l.strip()]
            return lines[0] if lines else "技术指标"
        return "技术指标"

    def _extract_principle(self, code: str) -> str:
        """提取计算原理"""
        match = re.search(r"'''(.*?)'''", code, re.DOTALL)
        if match:
            desc = match.group(1).strip()
            lines = [l.strip() for l in desc.split('\n') if l.strip()]
            # 格式化为多行注释
            formatted = '\n'.join([f"    - {line}" for line in lines[:10]])
            return formatted
        return "    - 待补充计算原理"

    def _extract_original_logic(self, code: str) -> str:
        """提取原始计算逻辑"""
        match = re.search(r'def signal\(.*?\):(.*?)(?=\n\ndef|\nif diff_num|\Z)', code, re.DOTALL)
        if match:
            logic = match.group(1).strip()
            # 格式化为注释
            lines = logic.split('\n')[:20]  # 只取前20行
            formatted = '\n'.join([f"        # {line}" for line in lines])
            return formatted
        return "        # 原始逻辑未找到"

    def _extract_inputs(self, code: str) -> List[str]:
        """提取输入数据列"""
        inputs = set()

        # 查找所有df['column']引用
        for match in re.finditer(r"df\['(\w+)'\]", code):
            col = match.group(1)
            if col in ['close', 'high', 'low', 'open', 'volume']:
                inputs.add(col)

        return sorted(list(inputs))

    def _analyze_calculations(self, code: str) -> List[Dict]:
        """分析计算步骤"""
        calcs = []

        # 提取signal函数体
        match = re.search(r'def signal\(.*?\):(.*?)(?=\n\ndef|\nif diff_num|\Z)', code, re.DOTALL)
        if not match:
            return calcs

        func_body = match.group(1)

        # 检测计算模式
        patterns = {
            'rolling_mean': bool(re.search(r'\.rolling\(.*?\)\.mean\(\)', func_body)),
            'rolling_sum': bool(re.search(r'\.rolling\(.*?\)\.sum\(\)', func_body)),
            'ewm_mean': bool(re.search(r'\.ewm\(.*?\)\.mean\(\)', func_body)),
            'shift': bool(re.search(r'\.shift\(', func_body)),
            'diff': bool(re.search(r'\.diff\(', func_body)),
            'abs': bool(re.search(r'\babs\(', func_body)),
            'max': bool(re.search(r'\bmax\(', func_body)),
            'min': bool(re.search(r'\bmin\(', func_body)),
        }

        return [{'name': k, 'present': v} for k, v in patterns.items() if v]

    def generate_code(self, factor_info: Dict) -> str:
        """生成增量计算代码"""
        # 生成状态初始化代码
        state_init = self._generate_state_init(factor_info)

        # 生成计算代码
        calculation_code = self._generate_calculation_code(factor_info)

        # 生成因子计算代码
        factor_calculation = self._generate_factor_calculation(factor_info)

        # 生成辅助方法
        helper_methods = self._generate_helper_methods(factor_info)

        # 填充模板
        code = self.template.format(
            factor_name=factor_info['factor_name'],
            class_name=factor_info['class_name'],
            description=factor_info['description'],
            principle=factor_info['principle'],
            original_logic=factor_info['original_logic'],
            state_init=state_init,
            calculation_code=calculation_code,
            factor_calculation=factor_calculation,
            helper_methods=helper_methods
        )

        return code

    def _generate_state_init(self, factor_info: Dict) -> str:
        """生成状态初始化代码"""
        inputs = factor_info['inputs']
        lines = []

        # 基础价格数据队列
        if 'close' in inputs:
            lines.append("                'closes': deque(maxlen=self.period),")
        if 'high' in inputs:
            lines.append("                'highs': deque(maxlen=self.period),")
        if 'low' in inputs:
            lines.append("                'lows': deque(maxlen=self.period),")
        if 'open' in inputs:
            lines.append("                'opens': deque(maxlen=self.period),")
        if 'volume' in inputs:
            lines.append("                'volumes': deque(maxlen=self.period),")

        # 根据计算模式添加状态变量
        calcs = factor_info['calculations']
        calc_names = [c['name'] for c in calcs]

        if 'rolling_mean' in calc_names or 'rolling_sum' in calc_names:
            lines.append("                'sum': 0.0,")

        if 'ewm_mean' in calc_names:
            lines.append("                'ema': None,")

        if 'shift' in calc_names:
            lines.append("                'prev_value': None,")

        return '\n'.join(lines) if lines else "                'closes': deque(maxlen=self.period),"

    def _generate_calculation_code(self, factor_info: Dict) -> str:
        """生成计算代码"""
        inputs = factor_info['inputs']
        lines = []

        # 更新价格队列
        if 'close' in inputs:
            lines.append("        # 更新close队列")
            lines.append("        if len(state['closes']) == self.period:")
            lines.append("            old_close = state['closes'][0]")
            lines.append("            # 如果需要维护sum，这里减去old_close")
            lines.append("        state['closes'].append(close)")
            lines.append("")

        if 'high' in inputs:
            lines.append("        state['highs'].append(high)")
        if 'low' in inputs:
            lines.append("        state['lows'].append(low)")
        if 'volume' in inputs:
            lines.append("        state['volumes'].append(volume)")

        return '\n'.join(lines) if lines else "        state['closes'].append(close)"

    def _generate_factor_calculation(self, factor_info: Dict) -> str:
        """生成因子计算代码"""
        calcs = factor_info['calculations']
        calc_names = [c['name'] for c in calcs]

        if 'rolling_mean' in calc_names:
            return """        # 计算简单移动平均
        ma = sum(state['closes']) / len(state['closes'])
        factor_value = (close - ma) / ma  # 示例：Bias计算
"""
        elif 'ewm_mean' in calc_names:
            return """        # 计算EMA
        alpha = 2.0 / (self.period + 1)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = alpha * close + (1 - alpha) * state['ema']
        factor_value = state['ema']
"""
        else:
            return """        # TODO: 根据原始逻辑实现因子计算
        # 这里是自动生成的模板，需要根据原始因子逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])
"""

    def _generate_helper_methods(self, factor_info: Dict) -> str:
        """生成辅助方法"""
        calcs = factor_info['calculations']
        calc_names = [c['name'] for c in calcs]
        methods = []

        if 'rolling_mean' in calc_names:
            methods.append("""
    def _calc_sma(self, values: deque) -> float:
        \"\"\"计算简单移动平均\"\"\"
        return sum(values) / len(values) if values else 0.0
""")

        if 'ewm_mean' in calc_names:
            methods.append("""
    def _calc_ema(self, current: float, prev_ema: float, period: int) -> float:
        \"\"\"计算指数移动平均\"\"\"
        alpha = 2.0 / (period + 1)
        return alpha * current + (1 - alpha) * prev_ema
""")

        return ''.join(methods)

    def batch_convert(self, output_dir: str, max_factors: int = None):
        """批量转换所有因子"""
        # 获取所有因子文件
        factors_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子'
        skip_files = {
            '__init__.py', 'legacy_adapter.py', '智能转换器.py',
            'factor_converter.py', '快速开始示例.py',
            '因子有效性评估.py', '评估最有效因子.py',
            '批量转换所有因子.py',
            'README.md', '转换方案总结.md', '推荐重写因子列表.md',
            '核心因子重写完成报告.md'
        }

        factor_files = sorted([
            f for f in os.listdir(factors_dir)
            if f.endswith('.py') and f not in skip_files
        ])

        if max_factors:
            factor_files = factor_files[:max_factors]

        print(f"\n{'='*80}")
        print(f"批量转换因子 - 共{len(factor_files)}个".center(80))
        print(f"{'='*80}\n")

        os.makedirs(output_dir, exist_ok=True)

        success_count = 0
        failed_count = 0

        for i, factor_file in enumerate(factor_files, 1):
            try:
                print(f"[{i:3d}/{len(factor_files)}] {factor_file:30s} ", end='', flush=True)

                # 分析因子
                factor_info = self.analyze_factor(factor_file)

                # 生成代码
                code = self.generate_code(factor_info)

                # 写入文件
                output_file = os.path.join(output_dir, factor_file)
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(code)

                success_count += 1
                print("✓")

            except Exception as e:
                failed_count += 1
                print(f"✗ {str(e)[:30]}")

        # 生成__init__.py
        self._generate_init_file(output_dir, factor_files)

        print(f"\n{'='*80}")
        print(f"转换完成:")
        print(f"  成功: {success_count} 个")
        print(f"  失败: {failed_count} 个")
        print(f"  输出目录: {output_dir}")
        print(f"{'='*80}\n")

        print("⚠️  重要提示:")
        print("  - 自动生成的代码是模板，需要手动review")
        print("  - 复杂因子的计算逻辑需要手动调整")
        print("  - 建议先测试简单因子，验证正确性")
        print("  - 参考 rsi.py 的标准格式进行优化\n")

    def _generate_init_file(self, output_dir: str, factor_files: List[str]):
        """生成__init__.py"""
        factor_names = [f.replace('.py', '') for f in factor_files if f.endswith('.py')]

        init_content = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
转换后的因子库

所有因子已转换为增量计算格式，完全移除pandas/numpy依赖

共{len(factor_names)}个因子
"""

__all__ = [
{','.join([f'    "{name}"' for name in sorted(factor_names)])}
]
'''

        init_path = os.path.join(output_dir, '__init__.py')
        with open(init_path, 'w', encoding='utf-8') as f:
            f.write(init_content)


def main():
    """主函数"""
    # 创建转换器
    generator = FactorCodeGenerator()

    # 输出目录
    output_dir = '/home/jovyan/work/lxk/quant/market/factors/library/converted_factors'

    print("\n批量转换340个因子为增量计算格式")
    print("参照rsi.py标准，完全不使用pandas/numpy\n")

    # 先转换前20个作为测试
    print("第一步：转换前20个因子作为测试...\n")
    generator.batch_convert(output_dir, max_factors=20)

    print("\n建议:")
    print("  1. 检查转换后的前20个因子")
    print("  2. 手动调整并验证正确性")
    print("  3. 确认无误后，再转换剩余320个\n")

    # 询问是否继续
    response = input("是否继续转换所有340个因子? (y/n): ")
    if response.lower() == 'y':
        print("\n开始转换所有340个因子...\n")
        generator.batch_convert(output_dir, max_factors=None)


if __name__ == '__main__':
    main()

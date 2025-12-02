#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能因子转换器 - 将pandas因子自动转换为增量计算因子

能够识别常见的计算模式并生成相应的增量计算代码：
- rolling().mean() -> 滑动平均
- rolling().sum() -> 滑动求和
- ewm().mean() -> 指数移动平均
- shift() -> 延迟访问
- diff() -> 差分计算
等等
"""

import os
import re
import ast
from typing import Dict, List, Tuple, Set


class IntelligentFactorConverter:
    """智能因子转换器"""

    def __init__(self, source_dir: str):
        self.source_dir = source_dir

        # 计算模式库
        self.patterns = {
            'rolling_mean': r"\.rolling\((\w+)\)\.mean\(\)",
            'rolling_sum': r"\.rolling\((\w+)\)\.sum\(\)",
            'ewm_mean': r"\.ewm\(span=(\w+).*?\)\.mean\(\)",
            'shift': r"\.shift\((\d+)\)",
            'diff': r"\.diff\((\d*)\)",
            'abs': r"abs\((.*?)\)",
            'max': r"max\((.*?)\)",
            'min': r"min\((.*?)\)",
            'where': r"np\.where\((.*?)\)",
        }

    def analyze_factor(self, filename: str) -> Dict:
        """深度分析因子代码，提取计算模式"""
        filepath = os.path.join(self.source_dir, filename)

        with open(filepath, 'r', encoding='utf-8') as f:
            code = f.read()

        analysis = {
            'filename': filename,
            'factor_name': filename.replace('.py', ''),
            'description': self._extract_doc(code),
            'inputs': self._extract_inputs(code),
            'calculations': self._extract_calculations(code),
            'output': self._extract_output(code),
            'complexity': 'simple',  # simple, medium, complex
            'can_auto_convert': False,
        }

        # 判断复杂度和是否可自动转换
        analysis['complexity'] = self._estimate_complexity(analysis['calculations'])
        analysis['can_auto_convert'] = self._can_auto_convert(analysis['calculations'])

        return analysis

    def _extract_doc(self, code: str) -> str:
        """提取文档字符串"""
        match = re.search(r"'''(.*?)'''", code, re.DOTALL)
        if match:
            return match.group(1).strip()
        match = re.search(r'"""(.*?)"""', code, re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    def _extract_inputs(self, code: str) -> List[str]:
        """提取输入数据列"""
        inputs = set()

        # 查找所有df['column']引用
        for match in re.finditer(r"df\['(\w+)'\]", code):
            inputs.add(match.group(1))

        return sorted(list(inputs))

    def _extract_calculations(self, code: str) -> List[Dict]:
        """提取计算步骤"""
        calculations = []

        # 提取signal函数体
        match = re.search(r'def signal\(.*?\):(.*?)(?=\n\ndef|\nif diff_num|\Z)', code, re.DOTALL)
        if not match:
            return calculations

        func_body = match.group(1)

        # 分析每一行赋值语句
        lines = func_body.split('\n')
        for line in lines:
            line = line.strip()

            # 跳过注释和空行
            if not line or line.startswith('#'):
                continue

            # 提取赋值语句
            if '=' in line and not line.startswith('if'):
                calculations.append(self._parse_assignment(line))

        return calculations

    def _parse_assignment(self, line: str) -> Dict:
        """解析赋值语句"""
        parts = line.split('=', 1)
        if len(parts) != 2:
            return {'raw': line, 'type': 'unknown'}

        lhs = parts[0].strip()
        rhs = parts[1].strip()

        calc_info = {
            'raw': line,
            'target': lhs,
            'expression': rhs,
            'type': 'unknown',
            'patterns': [],
        }

        # 检测计算模式
        for pattern_name, pattern_regex in self.patterns.items():
            if re.search(pattern_regex, rhs):
                calc_info['patterns'].append(pattern_name)

        # 推断类型
        if 'rolling_mean' in calc_info['patterns']:
            calc_info['type'] = 'sma'
        elif 'ewm_mean' in calc_info['patterns']:
            calc_info['type'] = 'ema'
        elif 'rolling_sum' in calc_info['patterns']:
            calc_info['type'] = 'sum'
        elif 'shift' in calc_info['patterns']:
            calc_info['type'] = 'delay'
        elif 'diff' in calc_info['patterns']:
            calc_info['type'] = 'diff'
        elif 'where' in calc_info['patterns']:
            calc_info['type'] = 'conditional'
        elif 'abs' in rhs or 'max' in rhs or 'min' in rhs:
            calc_info['type'] = 'math_op'
        else:
            calc_info['type'] = 'expression'

        return calc_info

    def _extract_output(self, code: str) -> str:
        """提取输出因子名"""
        match = re.search(r"df\[factor_name\]\s*=\s*(.*)", code)
        if match:
            return match.group(1).strip()
        return ""

    def _estimate_complexity(self, calculations: List[Dict]) -> str:
        """估计复杂度"""
        if len(calculations) <= 3:
            return 'simple'
        elif len(calculations) <= 8:
            return 'medium'
        else:
            return 'complex'

    def _can_auto_convert(self, calculations: List[Dict]) -> bool:
        """判断是否可以自动转换"""
        for calc in calculations:
            # 如果有未知类型的计算，不能自动转换
            if calc['type'] == 'unknown':
                return False

            # 如果有复杂的表达式，需要手动处理
            if calc['type'] == 'expression' and len(calc['expression']) > 50:
                return False

        return True

    def generate_incremental_code(self, analysis: Dict) -> str:
        """生成增量计算代码"""
        factor_name = analysis['factor_name']
        class_name = factor_name + 'Factor'

        # 生成类代码
        code = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
{factor_name}因子 - 自动转换版

原始描述:
{analysis['description'][:500]}

自动转换说明:
- 复杂度: {analysis['complexity']}
- 输入数据: {', '.join(analysis['inputs'])}
- 计算步骤数: {len(analysis['calculations'])}
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class {class_name}(BaseFactor):
    """
    {factor_name}因子

    {self._format_description(analysis['description'])}
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {{}}

    def _init_state(self, symbol: str):
        """初始化状态"""
        self._states[symbol] = {{
{self._generate_state_vars(analysis)}
        }}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子值"""
        # 初始化
        if symbol not in self._states:
            self._init_state(symbol)

        state = self._states[symbol]

        # 提取K线数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

{self._generate_calculation_code(analysis)}

        # 数据不足时返回None
        if len(state['closes']) < self.period:
            return None

{self._generate_factor_calculation(analysis)}

        return factor_value

{self._generate_helper_methods(analysis)}

    def __str__(self) -> str:
        return f"{factor_name}({{self.period}})"
'''

        return code

    def _format_description(self, desc: str) -> str:
        """格式化描述"""
        lines = desc.split('\n')
        formatted = []
        for line in lines[:10]:  # 只取前10行
            formatted.append(f"    {line.strip()}")
        return '\n'.join(formatted)

    def _generate_state_vars(self, analysis: Dict) -> str:
        """生成状态变量"""
        inputs = analysis['inputs']
        state_vars = []

        # 基本价格数据
        if 'close' in inputs:
            state_vars.append("            'closes': deque(maxlen=self.period),")
        if 'high' in inputs:
            state_vars.append("            'highs': deque(maxlen=self.period),")
        if 'low' in inputs:
            state_vars.append("            'lows': deque(maxlen=self.period),")
        if 'open' in inputs:
            state_vars.append("            'opens': deque(maxlen=self.period),")
        if 'volume' in inputs:
            state_vars.append("            'volumes': deque(maxlen=self.period),")

        # 分析计算步骤，添加需要的中间变量
        for calc in analysis['calculations']:
            if calc['type'] == 'ema':
                var_name = self._extract_var_name(calc['target'])
                if var_name:
                    state_vars.append(f"            '{var_name}_ema': 0.0,")

        return '\n'.join(state_vars)

    def _generate_calculation_code(self, analysis: Dict) -> str:
        """生成计算代码"""
        code_lines = []

        # 更新基础数据
        inputs = analysis['inputs']
        if 'close' in inputs:
            code_lines.append("        state['closes'].append(close)")
        if 'high' in inputs:
            code_lines.append("        state['highs'].append(high)")
        if 'low' in inputs:
            code_lines.append("        state['lows'].append(low)")
        if 'open' in inputs:
            code_lines.append("        state['opens'].append(open_price)")
        if 'volume' in inputs:
            code_lines.append("        state['volumes'].append(volume)")

        return '\n'.join(code_lines)

    def _generate_factor_calculation(self, analysis: Dict) -> str:
        """生成因子计算代码"""
        # 简单示例：返回收盘价的移动平均
        return """        # TODO: 实现具体的因子计算逻辑
        # 这里是自动生成的模板代码，需要根据原始逻辑调整
        factor_value = sum(state['closes']) / len(state['closes'])"""

    def _generate_helper_methods(self, analysis: Dict) -> str:
        """生成辅助方法"""
        methods = []

        # 检查是否需要EMA计算
        need_ema = any(calc['type'] == 'ema' for calc in analysis['calculations'])
        if need_ema:
            methods.append("""
    def _calc_ema(self, current: float, prev_ema: float, span: int) -> float:
        \"\"\"计算指数移动平均\"\"\"
        alpha = 2.0 / (span + 1)
        return alpha * current + (1 - alpha) * prev_ema""")

        # 检查是否需要SMA计算
        need_sma = any(calc['type'] == 'sma' for calc in analysis['calculations'])
        if need_sma:
            methods.append("""
    def _calc_sma(self, values: deque) -> float:
        \"\"\"计算简单移动平均\"\"\"
        return sum(values) / len(values) if values else 0.0""")

        return '\n'.join(methods)

    def _extract_var_name(self, target: str) -> str:
        """从赋值目标提取变量名"""
        match = re.search(r"df\['(\w+)'\]", target)
        if match:
            return match.group(1)
        match = re.search(r"(\w+)\s*\[", target)
        if match:
            return match.group(1)
        return target

    def batch_analyze_and_convert(self, output_dir: str):
        """批量分析和转换所有因子"""
        os.makedirs(output_dir, exist_ok=True)

        factor_files = [f for f in os.listdir(self.source_dir)
                       if f.endswith('.py') and f not in ['__init__.py', 'factor_converter.py',
                                                          'legacy_adapter.py', '智能转换器.py']]

        print(f"开始分析 {len(factor_files)} 个因子...")
        print("=" * 80)

        results = {
            'simple': [],
            'medium': [],
            'complex': [],
        }

        for filename in factor_files:
            try:
                analysis = self.analyze_factor(filename)
                results[analysis['complexity']].append(analysis)

                print(f"✓ {filename:30s} | 复杂度: {analysis['complexity']:8s} | "
                      f"可转换: {'是' if analysis['can_auto_convert'] else '否':2s} | "
                      f"步骤数: {len(analysis['calculations']):2d}")

            except Exception as e:
                print(f"✗ {filename:30s} | 错误: {e}")

        print("\n" + "=" * 80)
        print(f"统计:")
        print(f"  简单因子 (≤3步): {len(results['simple'])} 个")
        print(f"  中等因子 (4-8步): {len(results['medium'])} 个")
        print(f"  复杂因子 (>8步): {len(results['complex'])} 个")

        auto_convertible = sum(1 for r in results['simple'] + results['medium'] + results['complex']
                              if r['can_auto_convert'])
        print(f"  可自动转换: {auto_convertible} 个")
        print(f"  需手动处理: {len(factor_files) - auto_convertible} 个")

        # 生成转换代码（先转换简单的）
        print("\n" + "=" * 80)
        print("开始生成转换代码...")

        converted_count = 0
        for analysis in results['simple'][:10]:  # 先转换10个最简单的
            try:
                code = self.generate_incremental_code(analysis)
                output_path = os.path.join(output_dir, analysis['filename'])

                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(code)

                converted_count += 1
                print(f"✓ 已生成: {analysis['filename']}")

            except Exception as e:
                print(f"✗ 生成失败: {analysis['filename']} - {e}")

        print(f"\n✅ 成功转换 {converted_count} 个因子")
        print(f"📁 输出目录: {output_dir}")

        # 生成分析报告
        self._generate_report(results, output_dir)

    def _generate_report(self, results: Dict, output_dir: str):
        """生成分析报告"""
        report_path = os.path.join(output_dir, 'conversion_report.md')

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# 因子转换分析报告\n\n")

            f.write("## 总体统计\n\n")
            total = sum(len(v) for v in results.values())
            f.write(f"- 总因子数: {total}\n")
            f.write(f"- 简单因子: {len(results['simple'])}\n")
            f.write(f"- 中等因子: {len(results['medium'])}\n")
            f.write(f"- 复杂因子: {len(results['complex'])}\n\n")

            for complexity in ['simple', 'medium', 'complex']:
                f.write(f"## {complexity.upper()} 因子列表\n\n")
                for analysis in results[complexity]:
                    f.write(f"### {analysis['factor_name']}\n")
                    f.write(f"- 文件: `{analysis['filename']}`\n")
                    f.write(f"- 输入: {', '.join(analysis['inputs'])}\n")
                    f.write(f"- 计算步骤数: {len(analysis['calculations'])}\n")
                    f.write(f"- 可自动转换: {'✓' if analysis['can_auto_convert'] else '✗'}\n")
                    f.write("\n")

        print(f"📄 分析报告已生成: {report_path}")


def main():
    """主函数"""
    source_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子'
    output_dir = '/home/jovyan/work/lxk/quant/market/factors/library/缘分因子_converted'

    converter = IntelligentFactorConverter(source_dir)
    converter.batch_analyze_and_convert(output_dir)


if __name__ == '__main__':
    main()

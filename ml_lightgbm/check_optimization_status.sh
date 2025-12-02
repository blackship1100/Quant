#!/bin/bash
# 检查优化程序运行状态

echo "======================================"
echo "🔍 优化程序运行状态"
echo "======================================"
echo ""

# 检查进程是否存在
if ps -p 21852 > /dev/null 2>&1; then
    echo "✅ 进程正在运行 (PID: 21852)"
    echo ""

    # 显示进程详情
    echo "📊 进程详情:"
    ps -p 21852 -o pid,stat,%cpu,%mem,time,etime,cmd
    echo ""

    # 显示内存使用
    echo "💾 内存使用:"
    ps -p 21852 -o rss --no-headers | awk '{printf "   %.2f MB\n", $1/1024}'
    echo ""

    # 显示运行时间
    echo "⏰ 运行时间:"
    ps -p 21852 -o etime --no-headers | awk '{print "   "$0}'
    echo ""

    # 检查输出文件
    echo "📁 输出文件:"
    if [ -f "/home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json" ]; then
        ls -lh /home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json | awk '{print "   "$9" - "$5" (修改时间: "$6" "$7" "$8")"}'
    else
        echo "   ⚠️ 结果文件尚未生成"
    fi

    echo ""
    echo "💡 提示:"
    echo "   - 预计还需约20小时完成"
    echo "   - 完成后会自动保存到 最佳策略配置.json"
    echo "   - 您可以随时运行此脚本查看状态"

else
    echo "❌ 进程已停止 (PID: 21852 不存在)"
    echo ""
    echo "📁 检查输出文件..."
    if [ -f "/home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json" ]; then
        echo "✅ 找到结果文件:"
        ls -lh /home/jovyan/work/lxk/quant/ml_lightgbm/最佳策略配置.json
    else
        echo "⚠️ 未找到结果文件"
    fi
fi

echo ""
echo "======================================"

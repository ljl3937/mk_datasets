#!/bin/bash
# Quick Start Script for Markdown Dataset Tools
# 快速开始脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印彩色消息
print_message() {
    echo -e "${GREEN}🚀 $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# 显示帮助信息
show_help() {
    echo "Markdown Dataset Tools - Quick Start"
    echo ""
    echo "用法:"
    echo "  $0 [选项] <命令> [参数]"
    echo ""
    echo "命令:"
    echo "  batch <目录> <领域> <输出文件>     批量处理目录中的Markdown文件"
    echo "  single <文件> <领域> <输出文件>    处理单个Markdown文件"
    echo "  retry <日志文件> <领域> <输出目录> 重试处理失败的文件"
    echo "  demo                              运行演示"
    echo "  install                           安装依赖"
    echo ""
    echo "选项:"
    echo "  -h, --help                        显示帮助信息"
    echo "  -v, --verbose                     启用详细日志"
    echo ""
    echo "示例:"
    echo "  $0 batch ./docs LangChain ./output.json"
    echo "  $0 single ./guide.md FastAPI ./guide.json"
    echo "  $0 retry markdown_to_dataset.log LangChain ./retry/"
    echo "  $0 demo"
    echo "  $0 install"
}

# 安装依赖
install_deps() {
    print_message "安装依赖包..."
    pip install -r requirements.txt
    print_info "✅ 依赖安装完成"
}

# 检查依赖
check_deps() {
    if ! python -c "import aiohttp, aiofiles" 2>/dev/null; then
        print_error "缺少依赖包，请运行: $0 install"
        exit 1
    fi
}

# 批量处理
batch_process() {
    local directory="$1"
    local domain="$2"
    local output="$3"

    print_info "批量处理目录: $directory"
    print_info "技术领域: $domain"
    print_info "输出文件: $output"

    if [ ! -d "$directory" ]; then
        print_error "目录不存在: $directory"
        exit 1
    fi

    # 执行批量处理
    python markdown_to_dataset.py "$directory" "$domain" "$output"

    if [ $? -eq 0 ]; then
        print_message "✅ 批量处理完成！"
        print_info "输出文件: $output"
        print_info "日志文件: markdown_to_dataset.log"
    else
        print_error "❌ 批量处理失败"
        exit 1
    fi
}

# 单文件处理
single_process() {
    local file="$1"
    local domain="$2"
    local output="$3"
    local verbose=""

    if [ "$VERBOSE" = "true" ]; then
        verbose="--verbose"
    fi

    print_info "处理文件: $file"
    print_info "技术领域: $domain"
    print_info "输出文件: $output"

    if [ ! -f "$file" ]; then
        print_error "文件不存在: $file"
        exit 1
    fi

    # 执行单文件处理
    python process_single_file.py "$file" "$domain" "$output" $verbose

    if [ $? -eq 0 ]; then
        print_message "✅ 单文件处理完成！"
        print_info "输出文件: $output"
    else
        print_error "❌ 单文件处理失败"
        exit 1
    fi
}

# 重试处理
retry_process() {
    local log_file="$1"
    local domain="$2"
    local output_dir="$3"

    print_info "从日志文件提取失败文件: $log_file"
    print_info "技术领域: $domain"
    print_info "输出目录: $output_dir"

    if [ ! -f "$log_file" ]; then
        print_error "日志文件不存在: $log_file"
        exit 1
    fi

    # 执行重试处理
    python retry_failed_files.py --from-log "$log_file" "$domain" "$output_dir"

    if [ $? -eq 0 ]; then
        print_message "✅ 重试处理完成！"
        print_info "输出目录: $output_dir"
    else
        print_error "❌ 重试处理失败"
        exit 1
    fi
}

# 运行演示
run_demo() {
    print_message "运行演示..."

    # 检查示例文档是否存在
    if [ ! -d "example_docs" ]; then
        print_error "示例文档目录不存在"
        exit 1
    fi

    # 创建输出目录
    mkdir -p demo_output

    print_info "步骤 1: 批量处理示例文档"
    python markdown_to_dataset.py ./example_docs/langchain LangChain ./demo_output/batch_demo.json

    print_info "步骤 2: 单文件处理演示"
    python process_single_file.py ./example_docs/langchain/quickstart.md LangChain ./demo_output/single_demo.json

    print_info "步骤 3: 显示结果统计"
    echo "批量处理结果:"
    python -c "import json; data=json.load(open('./demo_output/batch_demo.json')); print(f'  总问答对: {len(data[\"data\"])}')"

    echo "单文件处理结果:"
    python -c "import json; data=json.load(open('./demo_output/single_demo.json')); print(f'  总问答对: {len(data[\"data\"])}')"

    print_message "✅ 演示完成！"
    print_info "输出目录: ./demo_output/"
    print_info "查看文件:"
    ls -la demo_output/
}

# 主函数
main() {
    VERBOSE="false"

    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_help
                exit 0
                ;;
            -v|--verbose)
                VERBOSE="true"
                shift
                ;;
            batch)
                check_deps
                if [ $# -lt 5 ]; then
                    print_error "参数不足"
                    echo "用法: $0 batch <目录> <领域> <输出文件>"
                    exit 1
                fi
                batch_process "$2" "$3" "$4"
                exit 0
                ;;
            single)
                check_deps
                if [ $# -lt 5 ]; then
                    print_error "参数不足"
                    echo "用法: $0 single <文件> <领域> <输出文件>"
                    exit 1
                fi
                single_process "$2" "$3" "$4"
                exit 0
                ;;
            retry)
                check_deps
                if [ $# -lt 5 ]; then
                    print_error "参数不足"
                    echo "用法: $0 retry <日志文件> <领域> <输出目录>"
                    exit 1
                fi
                retry_process "$2" "$3" "$4"
                exit 0
                ;;
            demo)
                check_deps
                run_demo
                exit 0
                ;;
            install)
                install_deps
                exit 0
                ;;
            *)
                print_error "未知命令: $1"
                show_help
                exit 1
                ;;
        esac
        shift
    done

    # 如果没有提供命令，显示帮助
    show_help
}

# 运行主函数
main "$@"
#!/bin/bash
# SceneCut Pro Docker部署脚本

set -e

echo "🚀 SceneCut Pro API Docker部署脚本"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置
PROJECT_NAME="scenecut-pro"
API_PORT=8000
NGINX_PORT=80

# 函数：打印彩色消息
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查Docker是否安装
check_docker() {
    print_status "检查Docker环境..."
    if ! command -v docker &> /dev/null; then
        print_error "Docker未安装，请先安装Docker"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose未安装，请先安装Docker Compose"
        exit 1
    fi
    
    print_success "Docker环境检查通过"
}

# 创建必要的目录
create_directories() {
    print_status "创建必要的目录..."
    mkdir -p output temp logs videos ssl
    print_success "目录创建完成"
}

# 检查模型文件
check_model() {
    print_status "检查模型文件..."
    if [ ! -f "app/models/transnetv2_pytorch_weights.pth" ]; then
        print_warning "模型文件不存在，将在Docker构建时自动下载"
    else
        print_success "模型文件已存在"
    fi
}

# 构建Docker镜像
build_image() {
    print_status "构建Docker镜像..."
    docker build -t ${PROJECT_NAME}:latest .
    print_success "Docker镜像构建完成"
}

# 启动服务
start_services() {
    print_status "启动服务..."
    
    # 停止已存在的容器
    docker-compose down --remove-orphans 2>/dev/null || true
    
    # 启动服务
    docker-compose up -d
    
    print_success "服务启动完成"
}

# 等待服务就绪
wait_for_service() {
    print_status "等待API服务就绪..."
    for i in {1..30}; do
        if curl -f http://localhost:${API_PORT}/health &>/dev/null; then
            print_success "API服务已就绪"
            return 0
        fi
        echo -n "."
        sleep 2
    done
    print_error "API服务启动超时"
    return 1
}

# 显示服务状态
show_status() {
    print_status "服务状态："
    docker-compose ps
    echo
    
    print_status "API服务信息："
    echo "🌐 API地址: http://localhost:${API_PORT}"
    echo "📚 API文档: http://localhost:${API_PORT}/docs"
    echo "❤️  健康检查: http://localhost:${API_PORT}/health"
    echo "ℹ️  API信息: http://localhost:${API_PORT}/api/v1/info"
    echo
    
    print_status "测试API:"
    echo "curl http://localhost:${API_PORT}/health"
    echo
}

# 显示使用说明
show_usage() {
    echo
    print_status "使用说明："
    echo "1. 文件上传API:"
    echo "   curl -X POST -F 'video=@video.mp4' http://localhost:${API_PORT}/api/v1/segment"
    echo
    echo "2. URL视频API:"
    echo "   curl -X POST -F 'video_url=https://example.com/video.mp4' http://localhost:${API_PORT}/api/v1/segment-url"
    echo
    echo "3. 查看任务状态:"
    echo "   curl http://localhost:${API_PORT}/api/v1/tasks/{task_id}"
    echo
    echo "4. 停止服务:"
    echo "   docker-compose down"
    echo
    echo "5. 查看日志:"
    echo "   docker-compose logs -f"
    echo
}

# 清理功能
cleanup() {
    print_status "清理Docker资源..."
    docker-compose down --volumes --remove-orphans
    docker system prune -f
    print_success "清理完成"
}

# 主函数
main() {
    case "${1:-deploy}" in
        "deploy")
            check_docker
            create_directories
            check_model
            build_image
            start_services
            wait_for_service
            show_status
            show_usage
            ;;
        "start")
            start_services
            wait_for_service
            show_status
            ;;
        "stop")
            print_status "停止服务..."
            docker-compose down
            print_success "服务已停止"
            ;;
        "restart")
            print_status "重启服务..."
            docker-compose restart
            wait_for_service
            show_status
            ;;
        "logs")
            docker-compose logs -f
            ;;
        "status")
            show_status
            ;;
        "cleanup")
            cleanup
            ;;
        "build")
            build_image
            ;;
        *)
            echo "用法: $0 {deploy|start|stop|restart|logs|status|cleanup|build}"
            echo
            echo "  deploy  - 完整部署 (默认)"
            echo "  start   - 启动服务"
            echo "  stop    - 停止服务"
            echo "  restart - 重启服务"
            echo "  logs    - 查看日志"
            echo "  status  - 查看状态"
            echo "  cleanup - 清理资源"
            echo "  build   - 构建镜像"
            exit 1
            ;;
    esac
}

main "$@"
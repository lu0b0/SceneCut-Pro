#!/bin/bash
# TransNetV2 Pro 纯Docker部署脚本 (不使用Docker Compose)

set -e

echo "🚀 TransNetV2 Pro 纯Docker部署脚本"

# 配置
PROJECT_NAME="transnetv2-pro"
CONTAINER_NAME="transnetv2-api"
API_PORT=8100
IMAGE_TAG="latest"
DOCKERFILE="Dockerfile"

# 检测是否在中国，使用优化的Dockerfile
if curl -s --connect-timeout 3 https://www.google.com > /dev/null 2>&1; then
    echo "检测到国际网络，使用标准Dockerfile"
    DOCKERFILE="Dockerfile"
else
    echo "检测到国内网络，使用优化Dockerfile"
    DOCKERFILE="Dockerfile.cn"
fi

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查Docker
check_docker() {
    print_status "检查Docker环境..."
    if ! command -v docker &> /dev/null; then
        print_error "Docker未安装，请先安装Docker"
        exit 1
    fi
    print_success "Docker环境检查通过"
}

# 创建目录
create_directories() {
    print_status "创建必要的目录..."
    mkdir -p output temp logs videos
    print_success "目录创建完成"
}

# 构建镜像
build_image() {
    print_status "构建Docker镜像... (使用 ${DOCKERFILE})"
    docker build -f ${DOCKERFILE} -t ${PROJECT_NAME}:${IMAGE_TAG} .
    print_success "Docker镜像构建完成"
}

# 停止已存在的容器
stop_existing() {
    print_status "停止已存在的容器..."
    if docker ps -q -f name=${CONTAINER_NAME} | grep -q .; then
        docker stop ${CONTAINER_NAME}
        docker rm ${CONTAINER_NAME}
        print_success "已停止并删除旧容器"
    fi
}

# 启动服务
start_service() {
    print_status "启动API服务..."
    
    docker run -d \
        --name ${CONTAINER_NAME} \
        --restart unless-stopped \
        -p ${API_PORT}:8000 \
        -v "$(pwd)/output:/app/output" \
        -v "$(pwd)/temp:/app/temp" \
        -v "$(pwd)/logs:/app/logs" \
        -v "$(pwd)/videos:/app/videos:ro" \
        -e PYTHONPATH=/app \
        -e API_HOST=0.0.0.0 \
        -e API_PORT=8000 \
        -e LOG_LEVEL=INFO \
        --health-cmd="curl -f http://localhost:8000/health || exit 1" \
        --health-interval=30s \
        --health-timeout=10s \
        --health-start-period=60s \
        --health-retries=3 \
        ${PROJECT_NAME}:${IMAGE_TAG}
    
    print_success "API服务启动完成"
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
    docker ps -f name=${CONTAINER_NAME}
    echo
    
    print_status "容器详细信息："
    docker inspect ${CONTAINER_NAME} --format='{{.State.Status}}: {{.State.Health.Status}}'
    echo
    
    print_status "API服务信息："
    echo "🌐 API地址: http://localhost:${API_PORT}"
    echo "📚 API文档: http://localhost:${API_PORT}/docs"
    echo "❤️  健康检查: http://localhost:${API_PORT}/health"
    echo "ℹ️  API信息: http://localhost:${API_PORT}/api/v1/info"
    echo
}

# 显示使用说明
show_usage() {
    echo
    print_status "Docker管理命令："
    echo "docker logs ${CONTAINER_NAME}           # 查看日志"
    echo "docker logs -f ${CONTAINER_NAME}        # 实时日志"
    echo "docker stop ${CONTAINER_NAME}           # 停止服务"
    echo "docker start ${CONTAINER_NAME}          # 启动服务"
    echo "docker restart ${CONTAINER_NAME}        # 重启服务"
    echo "docker exec -it ${CONTAINER_NAME} bash  # 进入容器"
    echo "docker rm ${CONTAINER_NAME}             # 删除容器"
    echo
    
    print_status "API使用示例："
    echo "# 文件上传"
    echo "curl -X POST -F 'video=@video.mp4' http://localhost:${API_PORT}/api/v1/segment"
    echo
    echo "# URL视频"
    echo "curl -X POST -F 'video_url=https://example.com/video.mp4' http://localhost:${API_PORT}/api/v1/segment-url"
    echo
}

# 清理功能
cleanup() {
    print_status "清理Docker资源..."
    docker stop ${CONTAINER_NAME} 2>/dev/null || true
    docker rm ${CONTAINER_NAME} 2>/dev/null || true
    docker rmi ${PROJECT_NAME}:${IMAGE_TAG} 2>/dev/null || true
    docker system prune -f
    print_success "清理完成"
}

# 主函数
main() {
    case "${1:-deploy}" in
        "deploy")
            check_docker
            create_directories
            build_image
            stop_existing
            start_service
            wait_for_service
            show_status
            show_usage
            ;;
        "start")
            docker start ${CONTAINER_NAME}
            wait_for_service
            show_status
            ;;
        "stop")
            print_status "停止服务..."
            docker stop ${CONTAINER_NAME}
            print_success "服务已停止"
            ;;
        "restart")
            print_status "重启服务..."
            docker restart ${CONTAINER_NAME}
            wait_for_service
            show_status
            ;;
        "logs")
            docker logs -f ${CONTAINER_NAME}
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
        "shell")
            docker exec -it ${CONTAINER_NAME} bash
            ;;
        "build-cn")
            DOCKERFILE="Dockerfile.cn"
            build_image
            ;;
        "deploy-cn")
            DOCKERFILE="Dockerfile.cn"
            check_docker
            create_directories
            build_image
            stop_existing
            start_service
            wait_for_service
            show_status
            show_usage
            ;;
        *)
            echo "用法: $0 {deploy|start|stop|restart|logs|status|cleanup|build|shell|build-cn|deploy-cn}"
            echo
            echo "  deploy     - 完整部署 (自动选择Dockerfile)"
            echo "  deploy-cn  - 使用中国优化版部署"
            echo "  start      - 启动服务"
            echo "  stop       - 停止服务"
            echo "  restart    - 重启服务"
            echo "  logs       - 查看日志"
            echo "  status     - 查看状态"
            echo "  cleanup    - 清理资源"
            echo "  build      - 构建镜像 (自动选择)"
            echo "  build-cn   - 使用中国优化版构建"
            echo "  shell      - 进入容器"
            echo
            echo "镜像源说明:"
            echo "  标准版 (Dockerfile)     - 使用官方源，适合海外服务器"
            echo "  中国版 (Dockerfile.cn)  - 使用国内镜像源，适合国内服务器"
            exit 1
            ;;
    esac
}

main "$@"
# TransNetV2 Pro Docker 部署指南

## 🚀 快速开始

### 前置要求
- CentOS 7/8 或其他Linux发行版
- Docker 20.10+
- Docker Compose 1.28+
- 至少 4GB RAM
- 至少 10GB 可用磁盘空间

### 一键部署
```bash
# 克隆项目
git clone <repository-url>
cd transnetv2pro

# 执行一键部署
./deploy.sh
```

## 📋 详细部署步骤

### 1. 安装Docker (CentOS)
```bash
# 更新系统
sudo yum update -y

# 安装Docker
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install -y docker-ce docker-ce-cli containerd.io

# 启动Docker
sudo systemctl start docker
sudo systemctl enable docker

# 安装Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/1.29.2/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 验证安装
docker --version
docker-compose --version
```

### 2. 项目准备
```bash
# 进入项目目录
cd transnetv2pro

# 检查项目结构
ls -la

# 确保脚本可执行
chmod +x deploy.sh
```

### 3. 构建和启动服务
```bash
# 方式1: 一键部署
./deploy.sh

# 方式2: 手动步骤
docker-compose build
docker-compose up -d
```

### 4. 验证部署
```bash
# 检查服务状态
docker-compose ps

# 查看日志
docker-compose logs -f

# 健康检查
curl http://localhost:8000/health

# API测试
python3 test_docker_api.py
```

## 🔧 配置说明

### 端口配置
- **API服务**: 8000 (可修改 docker-compose.yml)
- **Nginx代理**: 80, 443 (可选)

### 目录映射
```yaml
volumes:
  - ./output:/app/output     # 输出文件
  - ./temp:/app/temp         # 临时文件
  - ./logs:/app/logs         # 日志文件
  - ./videos:/app/videos:ro  # 本地视频 (只读)
```

### 环境变量
```yaml
environment:
  - PYTHONPATH=/app
  - API_HOST=0.0.0.0
  - API_PORT=8000
  - LOG_LEVEL=INFO
```

## 🌐 API使用

### 基本信息
- **API文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health
- **API信息**: http://localhost:8000/api/v1/info

### 文件上传API
```bash
curl -X POST \
  -F "video=@/path/to/video.mp4" \
  -F "split_mode=scene" \
  -F "min_scene_length=15" \
  -F "visualize=true" \
  http://localhost:8000/api/v1/segment
```

### URL视频API
```bash
curl -X POST \
  -F "video_url=https://example.com/video.mp4" \
  -F "split_mode=scene" \
  -F "min_scene_length=15" \
  -F "visualize=true" \
  -F "keep_video=false" \
  http://localhost:8000/api/v1/segment-url
```

### 查询任务状态
```bash
curl http://localhost:8000/api/v1/tasks/{task_id}
```

### 下载结果
```bash
curl http://localhost:8000/api/v1/download/{task_id}/scenes.json
```

## 🛠️ 管理命令

### 服务管理
```bash
# 启动服务
./deploy.sh start

# 停止服务
./deploy.sh stop

# 重启服务
./deploy.sh restart

# 查看日志
./deploy.sh logs

# 查看状态
./deploy.sh status
```

### 资源清理
```bash
# 清理Docker资源
./deploy.sh cleanup

# 手动清理
docker-compose down --volumes
docker system prune -f
```

## 🔍 故障排除

### 常见问题

**1. 服务启动失败**
```bash
# 检查日志
docker-compose logs api

# 检查端口占用
netstat -tlnp | grep 8000

# 重新构建镜像
docker-compose build --no-cache
```

**2. 模型文件下载失败**
```bash
# 手动下载模型
mkdir -p app/models
wget -O app/models/transnetv2_pytorch_weights.pth \
  "https://github.com/soCzech/TransNetV2/releases/download/v1.0/transnetv2_pytorch_weights.pth"

# 重新构建
docker-compose build
```

**3. 权限问题**
```bash
# 修复目录权限
sudo chown -R $USER:$USER output temp logs
chmod -R 755 output temp logs
```

**4. 内存不足**
```bash
# 检查内存使用
docker stats

# 调整batch_size (在config.json中)
"batch_size": 256  # 减小批处理大小
```

### 性能优化

**1. GPU支持**
```bash
# 安装nvidia-docker
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list
sudo apt-get update && sudo apt-get install -y nvidia-docker2
sudo systemctl restart docker

# 启用GPU (取消docker-compose.yml中的注释)
# runtime: nvidia
```

**2. 资源限制**
```yaml
# 在docker-compose.yml中添加
deploy:
  resources:
    limits:
      memory: 4G
      cpus: '2.0'
```

## 📊 监控和日志

### 日志查看
```bash
# 实时日志
docker-compose logs -f api

# 特定时间段日志
docker-compose logs --since="1h" api

# 错误日志
docker-compose logs api | grep ERROR
```

### 监控指标
```bash
# 容器状态
docker-compose ps

# 资源使用
docker stats

# 健康检查
watch -n 5 'curl -s http://localhost:8000/health | jq'
```

## 🔐 安全配置

### 基本安全
1. 修改默认端口
2. 配置防火墙规则
3. 使用HTTPS (nginx配置)
4. 限制文件上传大小
5. 定期更新Docker镜像

### 生产环境建议
```bash
# 使用非root用户运行
RUN adduser --disabled-password --gecos '' appuser
USER appuser

# 限制资源使用
ulimit -n 1024
ulimit -u 512
```

## 📞 技术支持

### 常用调试命令
```bash
# 进入容器
docker-compose exec api bash

# 查看容器内日志
docker-compose exec api tail -f /app/logs/*.log

# 测试API连通性
docker-compose exec api curl http://localhost:8000/health
```

### 获取帮助
- 查看API文档: http://localhost:8000/docs
- 检查健康状态: http://localhost:8000/health
- 运行测试脚本: `python3 test_docker_api.py`
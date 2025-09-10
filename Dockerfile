# SceneCut Pro API Docker Image
FROM python:3.9-slim

# 设置应用信息
LABEL maintainer="SceneCut Pro Team"
LABEL description="SceneCut Pro - Professional Video Scene Segmentation API"

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV DEBIAN_FRONTEND=noninteractive

# 配置国内镜像源加速
RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list && \
    sed -i 's/security.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list && \
    echo "Acquire::http::Pipeline-Depth 0;" > /etc/apt/apt.conf.d/99nopipelining && \
    echo "Acquire::http::No-Cache true;" >> /etc/apt/apt.conf.d/99nopipelining && \
    echo "Acquire::BrokenProxy true;" >> /etc/apt/apt.conf.d/99nopipelining

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    # FFmpeg for video processing
    ffmpeg \
    # Build tools for Python packages
    build-essential \
    # For downloading files
    wget \
    curl \
    # For image processing
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    # For matplotlib
    libfreetype6-dev \
    libpng-dev \
    # Clean up
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 配置pip国内镜像源
RUN mkdir -p /root/.pip && \
    echo "[global]" > /root/.pip/pip.conf && \
    echo "index-url = https://mirrors.aliyun.com/pypi/simple/" >> /root/.pip/pip.conf && \
    echo "trusted-host = mirrors.aliyun.com" >> /root/.pip/pip.conf && \
    echo "timeout = 120" >> /root/.pip/pip.conf

# 复制requirements文件并安装Python依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建必要的目录
RUN mkdir -p /app/temp /app/output /app/logs /app/models

# 下载模型文件（如果不存在）
RUN if [ ! -f "app/models/transnetv2_pytorch_weights.pth" ]; then \
    echo "Downloading TransNetV2 model weights..." && \
    (wget -O app/models/transnetv2_pytorch_weights.pth \
    "https://github.com/soCzech/TransNetV2/releases/download/v1.0/transnetv2_pytorch_weights.pth" \
    || wget -O app/models/transnetv2_pytorch_weights.pth \
    "https://ghproxy.com/https://github.com/soCzech/TransNetV2/releases/download/v1.0/transnetv2_pytorch_weights.pth" \
    || echo "Model download failed, please add manually"); \
fi

# 设置权限
RUN chmod +x /app && \
    chmod -R 755 /app/app && \
    chmod -R 777 /app/temp /app/output /app/logs

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动命令
CMD ["python", "-m", "uvicorn", "app.api.server:app", "--host", "0.0.0.0", "--port", "8000"]
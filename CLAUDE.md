# CLAUDE.md

本文件为 Claude Code (claude.ai/code) 在此仓库中工作时提供指导。

## 项目概述

SceneCut Pro 是一个基于 TransNetV2 深度学习模型的专业视频场景分割 API 服务。它能自动检测视频中的场景变化，并提供 REST API 和命令行接口。

## 快速命令

### 安装和设置
```bash
# 安装依赖
pip install -r requirements.txt

# 安装应用程序
python setup.py install
```

### 运行应用程序
```bash
# 命令行接口（直接处理本地视频）
python bin/segmentation_cli.py [video_path] --mode scene --threshold 0.5

# API 服务器
python -m app.api.server
# 或
uvicorn app.api.server:app --reload --host 0.0.0.0 --port 8000
# 或安装后
scenecut-api
```

### Docker 部署
```bash
# 完整部署
./deploy.sh deploy

# 构建 Docker 镜像
docker build -t scenecut-pro:latest .

# 启动服务
docker-compose up -d

# 查看状态
docker-compose ps
```

### 代码质量检查
```bash
# 使用 black 格式化代码
black app/ bin/ --line-length 120

# 使用 flake8 检查
flake8 app/ bin/ --max-line-length=120
```

## 系统架构

### 核心模块结构
- **app/core/** - 视频处理核心组件
  - `video_validator.py` - 验证输入视频文件的有效性
  - `frame_extractor.py` - 提取帧（48x27 RGB）供模型输入
  - `scene_predictor.py` - 使用 TransNetV2 模型预测场景边界
  - `scene_detector.py` - 将预测结果转换为实际场景边界，支持动态阈值
  - `video_splitter.py` - 基于检测到的场景使用 FFmpeg 分割视频
  - `visualizer.py` - 生成场景边界可视化图表

### 模型实现
- **app/models/** - TransNetV2 PyTorch 实现
  - `transnetv2.py` - 包含 DDCNN 架构的主模型
  - 模型参数：F=16（滤波器）、L=3（层数）、S=2（块数）、D=1024（全连接层维度）
  - 支持帧相似度和颜色直方图特征
  - 模型权重文件：`app/models/transnetv2_pytorch_weights.pth`

### 用户接口
- **app/api/** - FastAPI REST 服务器
  - `server.py` - 带异步任务处理的主 API 服务器
  - 端点：`/api/v1/segment`、`/api/v1/segment-url`、`/api/v1/tasks/{task_id}`
  - 支持文件上传和基于 URL 的视频处理
  - 支持可配置阈值（可选参数，不填则使用动态阈值）

- **bin/segmentation_cli.py** - 命令行工具
  - 直接处理本地视频文件
  - 支持批量处理
  - 同步执行，适合脚本集成

### 插件系统
- **app/plugins/** - 可扩展的插件架构
  - `base.py` - 基础插件接口
  - `manager.py` - 插件发现和管理
  - `plugins/` 目录中的插件（scene_analyzer、content_tagger）

### 工具模块
- **app/utils/** - 支持工具
  - `ffmpeg_utils.py` - FFmpeg 集成，处理视频 I/O 操作
  - `config_manager.py` - 配置管理
  - `logger.py` - 日志系统
  - `threading.py` - 线程管理

## 关键技术细节

### 视频处理流程
1. 输入视频帧被调整为 48x27 RGB 以供 TransNetV2 模型使用
2. 模型使用阈值检测预测场景边界
3. 支持两种阈值模式：
   - **动态阈值**（推荐）：根据视频内容自动计算最佳阈值
   - **固定阈值**：用户指定 0.1-0.9 之间的值
4. 最小场景长度过滤（默认 15 帧）
5. 支持 PyTorch CUDA 进行 GPU 加速
6. 所有视频 I/O 操作使用 FFmpeg

### API 特性
- FastAPI 框架，支持异步后台任务处理
- 任务队列系统，支持长时间运行的视频处理
- 支持视频文件上传和 URL 下载
- 实时任务状态查询
- 可视化结果生成（PNG 格式）
- 健康检查和状态监控端点

### Docker 部署
- 包含健康检查
- 自动下载模型（如果不存在）
- 支持环境变量配置
- 包含 nginx 反向代理配置

## 依赖项

核心：PyTorch、OpenCV、FFmpeg、NumPy、matplotlib、scipy
API：FastAPI、uvicorn、aiofiles、python-multipart
开发：pytest、black、flake8

## 常见任务

### 添加新的 API 端点
1. 在 `app/api/server.py` 中添加新路由
2. 实现相应的处理函数
3. 更新 API 文档字符串

### 修改场景检测算法
1. 编辑 `app/core/scene_detector.py` 中的 `scenes_from_predictions` 函数
2. 动态阈值算法在第 70-118 行
3. 场景合并逻辑在 `merge_short_scenes` 函数中

### 调整模型参数
1. 模型配置在 `app/models/transnetv2.py`
2. 默认参数可在 `ConfigManager` 中设置

## 测试文件

- `test_api.py` - API 基本测试
- `test_threshold_api.py` - 阈值功能测试
- `test_api_completeness.py` - API 完整性验证
- `api_usage_example.py` - API 使用示例

注意：目前没有专门的 tests 目录，测试通过根目录下的 test_*.py 文件进行。
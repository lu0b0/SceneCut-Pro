"""API服务器模块

实现基于FastAPI的REST API服务器。
"""

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import uuid
import os
import tempfile
import shutil
import logging
import traceback
import time
import json
import requests
import urllib.parse
from typing import List, Dict, Any, Optional
from enum import Enum
from pydantic import BaseModel

from ..utils.config_manager import ConfigManager
from ..models.transnetv2 import TransNetV2
from ..core.video_validator import validate_video
from ..core.frame_extractor import get_frames
from ..core.scene_predictor import predict_scenes
from ..core.scene_detector import scenes_from_predictions
from ..utils.ffmpeg_utils import check_ffmpeg, get_video_info
import subprocess
import datetime
import threading
from ..core.visualizer import visualize_predictions
import torch
import numpy as np

# 创建配置管理器
config = ConfigManager()

# 创建API应用
app = FastAPI(
    title="SceneCut Pro API",
    description="专业视频场景智能分割处理API",
    version="1.0.0"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 添加全局异常处理器
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    全局异常处理器，捕获所有未处理的异常
    """
    error_id = str(uuid.uuid4())
    error_message = f"发生未处理的异常: {str(exc)}"
    logging.error(f"[错误ID: {error_id}] {error_message}")
    logging.debug(f"[错误ID: {error_id}] 详细堆栈: {traceback.format_exc()}")
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "内部服务器错误",
            "message": str(exc),
            "error_id": error_id,
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S')
        }
    )

# 工作目录
WORK_DIR = os.path.join(tempfile.gettempdir(), "video_segmentation_api")
os.makedirs(WORK_DIR, exist_ok=True)

# 任务存储
tasks = {}

# 模型定义
class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class SceneInfo(BaseModel):
    start_frame: int
    end_frame: int
    start_time: float
    end_time: float
    frame_count: int
    
    def model_dump(self, **kwargs) -> dict:
        """自定义序列化，确保时间精度统一为6位小数"""
        data = super().model_dump(**kwargs)
        # 格式化时间字段为6位小数
        data['start_time'] = float(f"{data['start_time']:.6f}")
        data['end_time'] = float(f"{data['end_time']:.6f}")
        return data

class TaskResult(BaseModel):
    scene_count: int
    scenes: Optional[List[SceneInfo]] = None
    visualization_url: Optional[str] = None
    output_files: Optional[List[str]] = None

class TaskDetail(BaseModel):
    id: str
    status: TaskStatus
    created_at: float
    updated_at: float
    completed_at: Optional[float] = None
    progress: int
    message: str
    video_filename: str
    parameters: Dict[str, Any]
    results: Optional[TaskResult] = None
    error: Optional[str] = None

class VideoMergeRequest(BaseModel):
    video_urls: List[str]

class MergedVideoInfo(BaseModel):
    id: str
    output_url: str
    created_at: float
    expires_at: float
    video_count: int
    total_duration: Optional[float] = None
    file_size: Optional[int] = None

# 全局变量
tasks: Dict[str, TaskDetail] = {}
merged_videos: Dict[str, MergedVideoInfo] = {}

# 创建依赖项
def get_task(task_id: str) -> TaskDetail:
    """获取任务，如果不存在则抛出异常"""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    return tasks[task_id]

def download_video_from_url(url: str, output_path: str) -> bool:
    """从URL下载视频文件"""
    try:
        # 验证URL格式
        parsed_url = urllib.parse.urlparse(url)
        if not parsed_url.scheme or not parsed_url.netloc:
            raise ValueError("无效的URL格式")
        
        # 检查是否是视频文件 (对于动态URL可以跳过检查)
        video_extensions = ['.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm']
        url_path = parsed_url.path.lower()
        has_video_ext = any(url_path.endswith(ext) for ext in video_extensions)
        
        # 如果没有视频扩展名但包含视频相关参数，仍然尝试下载
        if not has_video_ext and 'video' not in url.lower():
            logging.warning(f"URL可能不是视频文件: {url}")
        
        # 设置请求头模拟浏览器访问
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'video/webm,video/ogg,video/*;q=0.9,application/ogg;q=0.7,audio/*;q=0.6,*/*;q=0.5',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'identity',
            'Range': 'bytes=0-',
            'Referer': f"{parsed_url.scheme}://{parsed_url.netloc}/",
            'Connection': 'keep-alive',
            'Sec-Fetch-Dest': 'video',
            'Sec-Fetch-Mode': 'no-cors',
            'Sec-Fetch-Site': 'same-origin'
        }
        
        # 下载文件
        logging.info(f"开始下载视频: {url}")
        response = requests.get(url, headers=headers, stream=True, timeout=60, allow_redirects=True)
        response.raise_for_status()
        
        # 获取文件大小
        total_size = int(response.headers.get('content-length', 0))
        if total_size > 500 * 1024 * 1024:  # 500MB限制
            raise ValueError("视频文件过大 (>500MB)")
        
        # 保存文件
        downloaded_size = 0
        with open(output_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    downloaded_size += len(chunk)
                    if downloaded_size > 500 * 1024 * 1024:
                        raise ValueError("下载的文件过大")
        
        logging.info(f"视频下载完成: {output_path} ({downloaded_size} bytes)")
        return True
        
    except requests.exceptions.RequestException as e:
        logging.error(f"下载视频失败: {e}")
        return False
    except Exception as e:
        logging.error(f"下载视频时发生错误: {e}")
        return False

def merge_videos_with_ffmpeg(video_paths: List[str], output_path: str) -> bool:
    """使用FFmpeg合并视频文件"""
    try:
        # 创建临时文件列表
        temp_list_file = output_path + "_filelist.txt"
        with open(temp_list_file, 'w', encoding='utf-8') as f:
            for video_path in video_paths:
                # 确保路径正确转义
                safe_path = video_path.replace("'", "'\"'\"'")
                f.write(f"file '{safe_path}'\n")
        
        # 使用ffmpeg合并视频
        ffmpeg_path, _ = check_ffmpeg()
        cmd = [
            ffmpeg_path,
            '-f', 'concat',
            '-safe', '0',
            '-i', temp_list_file,
            '-c', 'copy',  # 直接复制流，不重新编码
            '-avoid_negative_ts', 'make_zero',
            '-y',  # 覆盖输出文件
            output_path
        ]
        
        logging.info(f"执行FFmpeg合并命令: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        # 清理临时文件
        if os.path.exists(temp_list_file):
            os.remove(temp_list_file)
        
        if result.returncode != 0:
            logging.error(f"FFmpeg合并失败: {result.stderr}")
            return False
        
        logging.info(f"视频合并成功: {output_path}")
        return True
        
    except Exception as e:
        logging.error(f"合并视频时发生错误: {e}")
        return False

def cleanup_expired_videos():
    """清理过期的合并视频"""
    current_time = time.time()
    expired_ids = []
    
    for video_id, video_info in merged_videos.items():
        if current_time > video_info.expires_at:
            expired_ids.append(video_id)
            # 删除文件
            video_path = video_info.output_url.replace('/api/v1/merged-videos/', '')
            full_path = os.path.join(WORK_DIR, 'merged', video_path)
            try:
                if os.path.exists(full_path):
                    os.remove(full_path)
                    logging.info(f"已删除过期视频: {full_path}")
            except Exception as e:
                logging.error(f"删除过期视频失败: {e}")
    
    # 从缓存中移除
    for video_id in expired_ids:
        del merged_videos[video_id]
    
    if expired_ids:
        logging.info(f"清理了 {len(expired_ids)} 个过期视频")

# 启动定时清理任务
def start_cleanup_timer():
    """启动定时清理任务"""
    cleanup_expired_videos()
    # 每小时清理一次
    timer = threading.Timer(3600, start_cleanup_timer)
    timer.daemon = True
    timer.start()

@app.post("/api/v1/segment-url", response_model=TaskDetail)
async def segment_video_from_url(
    background_tasks: BackgroundTasks,
    video_url: str = Form(...),
    threshold: Optional[float] = Form(None),
    split_mode: str = Form("scene"),
    min_scene_length: int = Form(15),
    visualize: bool = Form(True),
    keep_video: bool = Form(False)
):
    """
    从网络URL下载视频并进行分割处理
    
    参数：
        video_url: 视频文件URL
        threshold: 分割阈值（可选，范围0.1-0.9，不填则使用动态阈值自动计算）
        split_mode: 分割模式 (scene/transition)
        min_scene_length: 最小场景长度（帧数）
        visualize: 是否生成可视化结果
        keep_video: 是否保留下载的视频文件（默认false，处理完成后删除）
        
    返回：
        任务信息
    
    注意：
        当不提供threshold参数时，系统会根据视频内容自动计算最佳阈值。
        动态阈值算法会分析视频的复杂度、场景变化模式等因素来确定合适的分割点。
    """
    # 验证阈值参数
    if threshold is not None:
        if threshold < 0.1 or threshold > 0.9:
            raise HTTPException(status_code=400, detail="阈值必须在0.1到0.9之间")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    
    # 创建任务目录
    task_dir = os.path.join(WORK_DIR, task_id)
    os.makedirs(task_dir, exist_ok=True)
    
    # 从URL获取文件名
    parsed_url = urllib.parse.urlparse(video_url)
    url_filename = os.path.basename(parsed_url.path)
    if not url_filename or '.' not in url_filename:
        url_filename = f"video_{task_id}.mp4"
    
    # 下载视频文件
    video_path = os.path.join(task_dir, url_filename)
    
    # 创建任务信息
    current_time = time.time()
    task_info = TaskDetail(
        id=task_id,
        status=TaskStatus.PENDING,
        created_at=current_time,
        updated_at=current_time,
        progress=0,
        message="任务已创建，正在下载视频",
        video_filename=url_filename,
        parameters={
            "video_url": video_url,
            "threshold": threshold,
            "split_mode": split_mode,
            "min_scene_length": min_scene_length,
            "visualize": visualize,
            "keep_video": keep_video
        }
    )
    
    # 保存任务信息
    tasks[task_id] = task_info
    
    # 异步处理任务
    background_tasks.add_task(
        process_video_url_task, 
        task_id, 
        video_url,
        video_path,
        threshold, 
        split_mode,
        min_scene_length,
        visualize,
        keep_video
    )
    
    return task_info

@app.post("/api/v1/segment", response_model=TaskDetail)
async def segment_video(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    threshold: Optional[float] = Form(None),
    split_mode: str = Form("scene"),
    min_scene_length: int = Form(15),
    visualize: bool = Form(True)
):
    """
    上传视频并进行分割处理
    
    参数：
        video: 视频文件
        threshold: 分割阈值（可选，范围0.1-0.9，不填则使用动态阈值自动计算）
        split_mode: 分割模式 (scene/transition)
        min_scene_length: 最小场景长度（帧数）
        visualize: 是否生成可视化结果
        
    返回：
        任务信息
    
    注意：
        当不提供threshold参数时，系统会根据视频内容自动计算最佳阈值。
        动态阈值算法会分析视频的复杂度、场景变化模式等因素来确定合适的分割点。
    """
    # 验证阈值参数
    if threshold is not None:
        if threshold < 0.1 or threshold > 0.9:
            raise HTTPException(status_code=400, detail="阈值必须在0.1到0.9之间")
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    
    # 创建任务目录
    task_dir = os.path.join(WORK_DIR, task_id)
    os.makedirs(task_dir, exist_ok=True)
    
    # 保存上传的视频
    video_path = os.path.join(task_dir, video.filename)
    with open(video_path, "wb") as f:
        shutil.copyfileobj(video.file, f)
    
    # 创建任务信息
    current_time = time.time()
    task_info = TaskDetail(
        id=task_id,
        status=TaskStatus.PENDING,
        created_at=current_time,
        updated_at=current_time,
        progress=0,
        message="任务已创建，等待处理",
        video_filename=video.filename,
        parameters={
            "threshold": threshold,
            "split_mode": split_mode,
            "min_scene_length": min_scene_length,
            "visualize": visualize
        }
    )
    
    # 保存任务信息
    tasks[task_id] = task_info
    
    # 异步处理任务
    background_tasks.add_task(
        process_video_task, 
        task_id, 
        video_path, 
        threshold, 
        split_mode,
        min_scene_length,
        visualize
    )
    
    return task_info

@app.get("/api/v1/tasks/{task_id}", response_model=TaskDetail)
async def get_task_status(task_id: str, task: TaskDetail = Depends(get_task)):
    """
    获取任务状态
    
    参数：
        task_id: 任务ID
        
    返回：
        任务状态信息
    """
    return task

@app.get("/api/v1/tasks", response_model=Dict[str, Any])
async def list_tasks(limit: int = 10, offset: int = 0, status: Optional[str] = None):
    """
    列出所有任务
    
    参数：
        limit: 返回任务数量限制
        offset: 偏移量
        status: 筛选任务状态
        
    返回：
        任务列表
    """
    # 筛选任务
    filtered_tasks = list(tasks.values())
    if status:
        filtered_tasks = [t for t in filtered_tasks if t.status == status]
    
    # 排序（按创建时间降序）
    filtered_tasks.sort(key=lambda x: x.created_at, reverse=True)
    
    # 分页
    total = len(filtered_tasks)
    paginated_tasks = filtered_tasks[offset:offset+limit]
    
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": paginated_tasks
    }

@app.delete("/api/v1/tasks/{task_id}", response_model=Dict[str, Any])
async def delete_task(task_id: str, task: TaskDetail = Depends(get_task)):
    """
    删除任务
    
    参数：
        task_id: 任务ID
        
    返回：
        操作结果
    """
    # 如果任务正在处理，标记为取消
    if task.status == TaskStatus.PROCESSING:
        task.status = TaskStatus.CANCELLED
        task.updated_at = time.time()
        task.message = "任务已取消"
        tasks[task_id] = task
    else:
        # 删除任务目录
        task_dir = os.path.join(WORK_DIR, task_id)
        if os.path.exists(task_dir):
            shutil.rmtree(task_dir)
        
        # 删除任务信息
        del tasks[task_id]
    
    return {
        "success": True,
        "message": "任务已删除或取消"
    }

@app.get("/api/v1/download/{task_id}/{file_name}")
async def download_result(task_id: str, file_name: str, task: TaskDetail = Depends(get_task)):
    """
    下载处理结果
    
    参数：
        task_id: 任务ID
        file_name: 文件名
        
    返回：
        文件流
    """
    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")
    
    # 检查文件是否存在
    task_dir = os.path.join(WORK_DIR, task_id)
    file_path = os.path.join(task_dir, file_name)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 返回文件
    return FileResponse(
        path=file_path,
        filename=file_name,
        media_type="application/octet-stream"
    )

# 全局模型缓存
_model_cache = None

def get_model():
    """获取或加载模型"""
    global _model_cache
    if _model_cache is None:
        model_path = config.get("processing", "weights_path")
        device_setting = config.get("processing", "accelerator", "auto")
        
        if device_setting == "cpu":
            device = torch.device("cpu")
        elif device_setting == "gpu":
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:  # auto
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        logging.info(f"Loading model from {model_path} on {device}")
        _model_cache = TransNetV2.load_from_path(model_path, device)
        
    return _model_cache

@app.get("/health")
async def health_check():
    """健康检查端点"""
    try:
        # 检查基本组件
        import torch
        import cv2
        import numpy as np
        
        # 检查模型文件是否存在
        model_path = config.get("processing", "weights_path")
        model_exists = os.path.exists(model_path)
        
        # 检查FFmpeg
        try:
            ffmpeg_path, ffprobe_path = check_ffmpeg()
            ffmpeg_ok = True
        except:
            ffmpeg_ok = False
        
        # 检查工作目录
        work_dir_ok = os.path.exists(WORK_DIR) and os.access(WORK_DIR, os.W_OK)
        
        status = "healthy" if (model_exists and ffmpeg_ok and work_dir_ok) else "unhealthy"
        
        return {
            "status": status,
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S'),
            "version": "1.0.0",
            "components": {
                "model_file": model_exists,
                "ffmpeg": ffmpeg_ok,
                "work_directory": work_dir_ok,
                "pytorch": True,
                "opencv": True
            },
            "active_tasks": len([t for t in tasks.values() if t.status == TaskStatus.PROCESSING])
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S'),
            "error": str(e)
        }

@app.post("/api/v1/merge-videos", response_model=MergedVideoInfo)
async def merge_videos(request: VideoMergeRequest):
    """
    合并多个网络视频为一个文件
    
    参数：
        request: 包含视频URL列表的请求体
    
    返回：
        合并视频信息，包含下载地址和过期时间
    """
    if not request.video_urls:
        raise HTTPException(status_code=400, detail="视频URL列表不能为空")
    
    if len(request.video_urls) > 20:
        raise HTTPException(status_code=400, detail="最多支持合并20个视频")
    
    # 生成合并任务ID
    merge_id = str(uuid.uuid4())
    current_time = time.time()
    expires_at = current_time + 24 * 3600  # 24小时后过期
    
    try:
        # 创建临时目录
        temp_dir = os.path.join(WORK_DIR, 'temp_merge', merge_id)
        os.makedirs(temp_dir, exist_ok=True)
        
        # 创建合并视频输出目录
        merged_dir = os.path.join(WORK_DIR, 'merged')
        os.makedirs(merged_dir, exist_ok=True)
        
        # 下载所有视频
        downloaded_paths = []
        total_duration = 0
        
        for i, video_url in enumerate(request.video_urls):
            video_filename = f"video_{i+1}_{merge_id}.mp4"
            video_path = os.path.join(temp_dir, video_filename)
            
            logging.info(f"下载视频 {i+1}/{len(request.video_urls)}: {video_url}")
            
            if not download_video_from_url(video_url, video_path):
                # 清理已下载的文件
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise HTTPException(status_code=400, detail=f"下载第{i+1}个视频失败: {video_url}")
            
            downloaded_paths.append(video_path)
            
            # 获取视频时长
            try:
                video_info = get_video_info(video_path)
                if video_info and 'duration' in video_info:
                    total_duration += float(video_info['duration'])
            except:
                pass  # 忽略获取时长失败的情况
        
        # 生成随机输出文件名
        import random
        import string
        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        timestamp = int(current_time)
        output_filename = f"merged_{timestamp}_{random_suffix}.mp4"
        
        output_path = os.path.join(merged_dir, output_filename)
        
        logging.info(f"开始合并 {len(downloaded_paths)} 个视频到: {output_path}")
        
        if not merge_videos_with_ffmpeg(downloaded_paths, output_path):
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(status_code=500, detail="视频合并失败")
        
        # 清理临时文件
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        # 获取输出文件大小
        file_size = os.path.getsize(output_path) if os.path.exists(output_path) else None
        
        # 创建合并视频信息
        merged_info = MergedVideoInfo(
            id=merge_id,
            output_url=f"/api/v1/merged-videos/{output_filename}",
            created_at=current_time,
            expires_at=expires_at,
            video_count=len(request.video_urls),
            total_duration=total_duration if total_duration > 0 else None,
            file_size=file_size
        )
        
        # 保存到缓存
        merged_videos[merge_id] = merged_info
        
        logging.info(f"视频合并完成: {merge_id}, 输出: {output_filename}")
        
        return merged_info
        
    except HTTPException:
        raise
    except Exception as e:
        # 清理临时文件
        temp_dir = os.path.join(WORK_DIR, 'temp_merge', merge_id)
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        error_message = f"合并视频失败: {str(e)}"
        logging.error(error_message)
        raise HTTPException(status_code=500, detail=error_message)

@app.get("/api/v1/merged-videos/{filename}")
async def download_merged_video(filename: str):
    """
    下载合并的视频文件
    
    参数：
        filename: 合并视频的文件名
    
    返回：
        视频文件
    """
    file_path = os.path.join(WORK_DIR, 'merged', filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="视频文件不存在或已过期")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="video/mp4"
    )

@app.get("/api/v1/merged-videos", response_model=List[MergedVideoInfo])
async def list_merged_videos():
    """
    列出所有可用的合并视频
    
    返回：
        合并视频信息列表
    """
    # 清理过期视频
    cleanup_expired_videos()
    
    return list(merged_videos.values())

@app.delete("/api/v1/merged-videos/{merge_id}")
async def delete_merged_video(merge_id: str):
    """
    删除指定的合并视频
    
    参数：
        merge_id: 合并视频ID
    
    返回：
        删除结果
    """
    if merge_id not in merged_videos:
        raise HTTPException(status_code=404, detail="合并视频不存在")
    
    video_info = merged_videos[merge_id]
    
    # 删除文件
    video_path = video_info.output_url.replace('/api/v1/merged-videos/', '')
    full_path = os.path.join(WORK_DIR, 'merged', video_path)
    
    try:
        if os.path.exists(full_path):
            os.remove(full_path)
        
        # 从缓存中移除
        del merged_videos[merge_id]
        
        return {"success": True, "message": "合并视频已删除"}
        
    except Exception as e:
        logging.error(f"删除合并视频失败: {e}")
        raise HTTPException(status_code=500, detail="删除视频文件失败")

@app.get("/api/v1/info")
async def api_info():
    """API信息端点"""
    return {
        "name": "SceneCut Pro API",
        "version": "1.0.0",
        "description": "专业视频场景智能分割处理API",
        "endpoints": {
            "segment_file": "/api/v1/segment",
            "segment_url": "/api/v1/segment-url",
            "merge_videos": "/api/v1/merge-videos",
            "merged_videos_list": "/api/v1/merged-videos",
            "download_merged": "/api/v1/merged-videos/{filename}",
            "task_status": "/api/v1/tasks/{task_id}",
            "task_list": "/api/v1/tasks",
            "download": "/api/v1/download/{task_id}/{file_name}",
            "cancel": "/api/v1/tasks/{task_id}/cancel",
            "health": "/health",
            "docs": "/docs"
        },
        "parameters": {
            "threshold": {
                "description": "场景分割阈值，可选参数",
                "type": "float",
                "range": "0.1-0.9",
                "default": "不填则使用动态阈值（推荐）"
            },
            "split_mode": {
                "description": "分割模式",
                "type": "string",
                "values": ["scene", "transition"],
                "default": "scene"
            },
            "min_scene_length": {
                "description": "最小场景长度（帧数）",
                "type": "integer",
                "default": 15
            },
            "visualize": {
                "description": "是否生成可视化结果",
                "type": "boolean",
                "default": True
            }
        },
        "supported_formats": [".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv", ".webm"],
        "max_file_size": "500MB"
    }

@app.post("/api/v1/tasks/{task_id}/cancel")
async def cancel_task(task_id: str, task: TaskDetail = Depends(get_task)):
    """
    取消正在执行的任务
    
    参数：
        task_id: 任务ID
        
    返回：
        操作结果
    """
    if task.status != TaskStatus.PROCESSING and task.status != TaskStatus.PENDING:
        raise HTTPException(status_code=400, detail="只能取消正在处理或等待中的任务")
    
    # 更新任务状态
    task.status = TaskStatus.CANCELLED
    task.updated_at = time.time()
    task.message = "任务已取消"
    tasks[task_id] = task
    
    return {
        "success": True,
        "message": "任务已标记为取消"
    }

async def process_video_url_task(
    task_id: str, 
    video_url: str,
    video_path: str,
    threshold: Optional[float], 
    split_mode: str,
    min_scene_length: int,
    visualize: bool,
    keep_video: bool = False
):
    """处理网络视频URL任务"""
    task = tasks[task_id]
    task.status = TaskStatus.PROCESSING
    task.updated_at = time.time()
    task.message = "正在下载视频"
    task.progress = 5
    tasks[task_id] = task
    
    try:
        # 下载视频
        task.progress = 10
        task.message = "正在下载视频文件"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        if not download_video_from_url(video_url, video_path):
            raise ValueError("视频下载失败")
        
        if not os.path.exists(video_path) or os.path.getsize(video_path) == 0:
            raise ValueError("下载的视频文件无效")
        
        logging.info(f"视频下载成功: {video_path}")
        
        # 处理视频（复用现有逻辑）
        await process_video_task(task_id, video_path, threshold, split_mode, min_scene_length, visualize)
        
        # 处理完成后，根据keep_video参数决定是否保留下载的文件
        if not keep_video:
            try:
                if os.path.exists(video_path):
                    os.remove(video_path)
                    logging.info(f"已清理下载的视频文件: {video_path}")
            except Exception as cleanup_error:
                logging.warning(f"清理下载文件失败: {cleanup_error}")
        else:
            logging.info(f"保留下载的视频文件: {video_path}")
        
    except Exception as e:
        error_message = f"处理URL视频任务 {task_id} 失败: {str(e)}"
        logging.error(error_message)
        
        task.status = TaskStatus.FAILED
        task.progress = 0
        task.message = "处理失败"
        task.updated_at = time.time()
        task.error = f"{str(e)}\n\n如需技术支持，请提供以下错误ID: {task_id}"
        tasks[task_id] = task
        
        # 清理下载的文件
        try:
            if os.path.exists(video_path):
                os.remove(video_path)
        except:
            pass

async def process_video_task(
    task_id: str, 
    video_path: str, 
    threshold: Optional[float], 
    split_mode: str,
    min_scene_length: int,
    visualize: bool
):
    """
    处理视频任务（异步）
    
    参数：
        task_id: 任务ID
        video_path: 视频文件路径
        threshold: 分割阈值
        split_mode: 分割模式
        min_scene_length: 最小场景长度
        visualize: 是否生成可视化
    """
    task = tasks[task_id]
    task.status = TaskStatus.PROCESSING
    task.updated_at = time.time()
    task.message = "正在处理视频"
    task.progress = 5
    tasks[task_id] = task
    
    try:
        # 初始化处理
        task.progress = 10
        task.message = "正在验证视频"
        tasks[task_id] = task
        
        # 1. 验证视频
        task.progress = 15
        task.message = "正在验证视频"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        ffmpeg_path, ffprobe_path = check_ffmpeg()
        validation_result = validate_video(video_path, ffprobe_path)
        if not validation_result["valid"]:
            raise ValueError(f"视频验证失败: {validation_result['message']}")
        
        # 2. 获取视频信息
        video_info = get_video_info(video_path, ffprobe_path)
        fps = video_info["fps"]
        
        # 3. 加载模型
        task.progress = 25
        task.message = "正在加载模型"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        model = get_model()
        
        # 4. 提取帧
        task.progress = 35
        task.message = "正在提取帧"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        batch_size = config.get("processing", "batch_size", 512)
        frames = get_frames(
            video_path=video_path,
            output_size=(48, 27),
            use_gpu=config.get("processing", "accelerator") != "cpu",
            batch_size=batch_size,
            show_progress=False
        )
        
        # 5. 预测场景
        task.progress = 55
        task.message = "正在预测场景"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        predictions, frame_indices = predict_scenes(
            model,
            frames,
            batch_size=batch_size
        )
        
        # 6. 检测场景边界
        task.progress = 75
        task.message = "正在检测场景边界"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        # 分析预测分数分布（用于调试）
        logging.info(f"预测分数统计: min={np.min(predictions):.4f}, max={np.max(predictions):.4f}, mean={np.mean(predictions):.4f}")
        logging.info(f"百分位分布: 10%={np.percentile(predictions, 10):.4f}, 25%={np.percentile(predictions, 25):.4f}, 50%={np.percentile(predictions, 50):.4f}, 75%={np.percentile(predictions, 75):.4f}, 90%={np.percentile(predictions, 90):.4f}")
        logging.info("使用智能动态阈值算法（与GUI相同），将由scene_detector自动计算最佳阈值")
        
        # 使用更小的最小场景长度来检测更多场景
        actual_min_scene_length = max(1, min_scene_length // 3)  # 减小到原来的1/3
        logging.info(f"使用最小场景长度: {actual_min_scene_length} 帧 (原始: {min_scene_length})")
        
        # 使用与CLI完全相同的简单调用方式
        scenes_array = scenes_from_predictions(
            predictions,
            frame_indices,
            threshold=threshold,  # 使用用户提供的阈值或None
            min_scene_length=actual_min_scene_length,
            fps=fps,
            split_mode=split_mode
        )
        
        # 7. 转换为SceneInfo对象
        task.progress = 90
        task.message = "正在生成结果"
        task.updated_at = time.time()
        tasks[task_id] = task
        
        scenes = []
        for scene in scenes_array:
            start_frame, end_frame = int(scene[0]), int(scene[1])
            # 使用高精度时间计算，确保统一的6位小数格式
            start_time = float(f"{start_frame / fps:.6f}")
            end_time = float(f"{end_frame / fps:.6f}")
            frame_count = end_frame - start_frame + 1
            
            scenes.append(SceneInfo(
                start_frame=start_frame,
                end_frame=end_frame,
                start_time=start_time,
                end_time=end_time,
                frame_count=frame_count
            ))
        
        # 8. 创建可视化（如果需要）
        if visualize:
            task.progress = 95
            task.message = "正在创建可视化"
            task.updated_at = time.time()
            tasks[task_id] = task
            
            task_dir = os.path.join(WORK_DIR, task_id)
            os.makedirs(task_dir, exist_ok=True)
            vis_path = os.path.join(task_dir, "visualization.png")
            
            try:
                visualize_predictions(
                    predictions,
                    scenes_array,
                    vis_path,
                    frame_indices=frame_indices,
                    frames=frames
                )
                logging.info(f"可视化保存到: {vis_path}")
            except Exception as e:
                logging.warning(f"创建可视化失败: {e}")
        
        logging.info(f"成功检测到 {len(scenes)} 个场景")
        
        # 输出场景详细信息（用于调试）
        for i, scene in enumerate(scenes):
            logging.info(f"场景 {i+1}: 帧 {scene.start_frame}-{scene.end_frame}, 时间 {scene.start_time:.6f}s-{scene.end_time:.6f}s")
        
        # 创建结果文件（在实际应用中，这些将由实际处理生成）
        task_dir = os.path.join(WORK_DIR, task_id)
        
        # 创建JSON结果文件
        result_path = os.path.join(task_dir, "scenes.json")
        with open(result_path, "w") as f:
            # 使用自定义JSON序列化器确保时间精度
            scene_data = []
            for s in scenes:
                scene_dict = s.model_dump()
                # 确保时间字段格式统一为6位小数
                scene_dict['start_time'] = float(f"{scene_dict['start_time']:.6f}")
                scene_dict['end_time'] = float(f"{scene_dict['end_time']:.6f}")
                scene_data.append(scene_dict)
            json.dump(scene_data, f, indent=2)
        
        # 可视化文件已在上面的真实处理过程中创建
        visualization_path = None
        if visualize:
            visualization_path = os.path.join(task_dir, "visualization.png")
            if not os.path.exists(visualization_path):
                logging.warning("可视化文件未成功创建")
                visualization_path = None
        
        # 更新任务状态为完成
        task.status = TaskStatus.COMPLETED
        task.progress = 100
        task.message = "处理完成"
        task.updated_at = time.time()
        task.completed_at = time.time()
        
        # 设置结果
        task.results = TaskResult(
            scene_count=len(scenes),
            scenes=scenes,
            visualization_url=f"/api/v1/download/{task_id}/visualization.png" if visualization_path else None,
            output_files=["scenes.json"]
        )
        
        tasks[task_id] = task
        
    except Exception as e:
        error_message = f"处理任务 {task_id} 失败: {str(e)}"
        logging.error(error_message)
        logging.debug(f"处理任务 {task_id} 失败的详细堆栈: {traceback.format_exc()}")
        
        # 更新任务状态为失败
        task.status = TaskStatus.FAILED
        task.progress = 0
        task.message = "处理失败"
        task.updated_at = time.time()
        task.error = f"{str(e)}\n\n如需技术支持，请提供以下错误ID: {task_id}"
        tasks[task_id] = task
        
        # 保存错误日志到任务目录，便于后续调试
        try:
            task_dir = os.path.join(WORK_DIR, task_id)
            error_log_path = os.path.join(task_dir, "error.log")
            with open(error_log_path, "w") as f:
                f.write(f"错误时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"错误消息: {str(e)}\n\n")
                f.write("详细堆栈跟踪:\n")
                f.write(traceback.format_exc())
        except Exception as log_error:
            logging.error(f"保存错误日志失败: {str(log_error)}")


def start_api_server(host="0.0.0.0", port=8000):
    """启动API服务器"""
    # 启动定时清理任务
    start_cleanup_timer()
    logging.info("已启动视频缓存清理定时器")
    
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    start_api_server()
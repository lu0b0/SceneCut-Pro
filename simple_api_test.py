#!/usr/bin/env python3
"""
简化的API测试脚本 - 专注于获取视频分割时间段
"""

import requests
import time
import json


def test_video_segmentation_simple(video_path: str, api_url: str = "http://localhost:8000"):
    """
    简化的视频分割测试，直接返回时间段数组
    
    Args:
        video_path: 视频文件路径
        api_url: API服务器地址
        
    Returns:
        tuple: (start_times_array, end_times_array)
    """
    
    print(f"🎬 开始处理视频: {video_path}")
    
    # 1. 上传视频
    print("📤 上传视频...")
    with open(video_path, 'rb') as video_file:
        files = {'video': video_file}
        data = {
            'split_mode': 'scene',
            'min_scene_length': 15,
            'visualize': True
        }
        
        response = requests.post(f"{api_url}/api/v1/segment", files=files, data=data)
        response.raise_for_status()
        task_info = response.json()
    
    task_id = task_info['id']
    print(f"✅ 任务创建成功，ID: {task_id}")
    
    # 2. 等待处理完成
    print("⏳ 等待处理完成...")
    while True:
        response = requests.get(f"{api_url}/api/v1/tasks/{task_id}")
        response.raise_for_status()
        status = response.json()
        
        print(f"📈 进度: {status.get('progress', 0)}% - {status.get('message', '')}")
        
        if status['status'] == 'completed':
            print("✅ 处理完成!")
            break
        elif status['status'] in ['failed', 'cancelled']:
            raise Exception(f"任务失败: {status.get('error', '未知错误')}")
        
        time.sleep(2)
    
    # 3. 下载结果
    print("📥 下载结果...")
    response = requests.get(f"{api_url}/api/v1/download/{task_id}/scenes.json")
    response.raise_for_status()
    result_data = response.json()
    print(result_data)
    # 4. 提取时间段 - 根据实际API返回结构
    print(f"🔍 检查返回数据结构...")
    print(f"📊 数据类型: {type(result_data)}")
    
    # API返回的是直接的场景数组，而不是包装在对象中
    if isinstance(result_data, list):
        # 直接是场景数组
        segments = result_data
        print(f"📊 直接获得场景数组，长度: {len(segments)}")
    elif isinstance(result_data, dict):
        # 如果是对象格式，尝试不同的键名
        print(f"📊 对象格式，可用键: {list(result_data.keys())}")
        if 'video_segments' in result_data:
            segments = result_data['video_segments']
        elif 'scenes' in result_data:
            segments = result_data['scenes']
        elif 'segments' in result_data:
            segments = result_data['segments']
        else:
            raise ValueError(f"未找到预期的segments数据。可用键: {list(result_data.keys())}")
    else:
        raise ValueError(f"不支持的返回数据类型: {type(result_data)}")
    
    if not segments:
        raise ValueError("segments数据为空")
    
    print(f"📊 segments长度: {len(segments)}")
    
    # 提取时间信息
    if len(segments) > 0:
        sample_seg = segments[0]
        print(f"📝 第一个segment结构: {type(sample_seg)}")
        if isinstance(sample_seg, dict):
            print(f"📝 可用字段: {list(sample_seg.keys())}")
        
        # 根据API服务器的SceneInfo模型，字段名是start_time和end_time
        if isinstance(sample_seg, dict):
            if 'start_time' in sample_seg and 'end_time' in sample_seg:
                start_times = [seg['start_time'] for seg in segments]
                end_times = [seg['end_time'] for seg in segments]
            elif 'start_time_seconds' in sample_seg and 'end_time_seconds' in sample_seg:
                start_times = [seg['start_time_seconds'] for seg in segments]
                end_times = [seg['end_time_seconds'] for seg in segments]
            else:
                raise ValueError(f"未找到时间字段。可用字段: {list(sample_seg.keys())}")
        elif isinstance(sample_seg, (list, tuple)) and len(sample_seg) >= 2:
            # 数组格式 [start, end]
            start_times = [seg[0] for seg in segments]
            end_times = [seg[1] for seg in segments]
        else:
            raise ValueError(f"不支持的segment格式: {type(sample_seg)}")
    else:
        raise ValueError("segments数组为空")
    
    print(f"🎯 检测到 {len(segments)} 个视频片段")
    print(f"⏰ 开始时间: {start_times}")
    print(f"⏰ 结束时间: {end_times}")
    
    return start_times, end_times


if __name__ == "__main__":
    # 测试指定的视频文件
    video_file = "E:/transnetv2pro/out/ac487246-6dad-4d01-9e29-b7a87c88dce2.mp4"
    
    try:
        start_times, end_times = test_video_segmentation_simple(video_file)
        
        print("\n" + "="*50)
        print("📊 最终结果:")
        print(f"🟢 开始时间数组: {start_times}")
        print(f"🔴 结束时间数组: {end_times}")
        print("="*50)
        
    except Exception as e:
        print(f"❌ 错误: {e}")
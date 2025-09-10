#!/usr/bin/env python3
"""
URL视频API测试脚本
"""

import requests
import time
import json


def test_video_url_segmentation(video_url: str, api_url: str = "http://124.222.149.49:8100", keep_video: bool = False):
    """
    测试URL视频分割API
    
    Args:
        video_url: 视频URL
        api_url: API服务器地址
        
    Returns:
        tuple: (start_times_array, end_times_array)
    """
    
    print(f"🌐 开始处理网络视频: {video_url}")
    
    # 1. 提交URL视频分割任务
    print("📤 提交URL视频处理任务...")
    data = {
        'video_url': video_url,
        'split_mode': 'scene',
        'min_scene_length': 15,
        'visualize': True,
        'keep_video': keep_video
    }
    
    response = requests.post(f"{api_url}/api/v1/segment-url", data=data)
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
        
        time.sleep(3)  # URL下载可能需要更长时间
    
    # 3. 下载结果
    print("📥 下载结果...")
    response = requests.get(f"{api_url}/api/v1/download/{task_id}/scenes.json")
    response.raise_for_status()
    result_data = response.json()
    print(result_data)
    print(f"🔍 检查返回数据结构...")
    print(f"📊 数据类型: {type(result_data)}")
    
    # 处理结果数据
    if isinstance(result_data, list):
        segments = result_data
        print(f"📊 直接获得场景数组，长度: {len(segments)}")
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
        
        # 提取时间数据
        if isinstance(sample_seg, dict):
            if 'start_time' in sample_seg and 'end_time' in sample_seg:
                start_times = [seg['start_time'] for seg in segments]
                end_times = [seg['end_time'] for seg in segments]
            else:
                raise ValueError(f"未找到时间字段。可用字段: {list(sample_seg.keys())}")
        else:
            raise ValueError(f"不支持的segment格式: {type(sample_seg)}")
    else:
        raise ValueError("segments数组为空")
    
    print(f"🎯 检测到 {len(segments)} 个视频片段")
    print(f"⏰ 开始时间: {start_times}")
    print(f"⏰ 结束时间: {end_times}")
    
    return start_times, end_times


if __name__ == "__main__":
    # 测试一个公共的示例视频URL
    # 你可以替换为任何可访问的MP4视频URL
    test_video_url = "https://aweme.snssdk.com/aweme/v1/play/?video_id=v0d00fg10000d1md7ufog65hchinc3q0&ratio=720p&line=0"
    
    try:
        # 测试时默认不保留视频文件（自动清理）
        start_times, end_times = test_video_url_segmentation(test_video_url, keep_video=False)
        
        print("\n" + "="*50)
        print("📊 最终结果:")
        print(f"🟢 开始时间数组: {start_times}")
        print(f"🔴 结束时间数组: {end_times}")
        print("="*50)
        
        # 检查时间精度
        print("\n🔍 时间精度检查:")
        for i, (start, end) in enumerate(zip(start_times, end_times)):
            print(f"片段 {i+1}: {start:.6f}s - {end:.6f}s")
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
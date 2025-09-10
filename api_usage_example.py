#!/usr/bin/env python3
"""
SceneCut Pro API 使用示例
演示如何使用API进行视频场景分割
"""

import requests
import json
import time
import sys

API_BASE_URL = "http://localhost:8000"

def check_api_health():
    """检查API服务状态"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            health = response.json()
            print(f"✅ API服务状态: {health['status']}")
            print(f"   版本: {health['version']}")
            print(f"   活跃任务数: {health['active_tasks']}")
            return True
        else:
            print(f"❌ API服务异常: HTTP {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ 无法连接到API服务器")
        print("   请先启动服务器: python -m app.api.server")
        return False
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        return False

def get_api_info():
    """获取API信息"""
    try:
        response = requests.get(f"{API_BASE_URL}/api/v1/info")
        if response.status_code == 200:
            info = response.json()
            print("\n📋 API信息:")
            print(f"   名称: {info['name']}")
            print(f"   版本: {info['version']}")
            print(f"   支持格式: {', '.join(info['supported_formats'])}")
            
            if 'parameters' in info:
                print("\n📝 参数说明:")
                for param_name, param_info in info['parameters'].items():
                    print(f"   - {param_name}: {param_info['description']}")
                    if 'range' in param_info:
                        print(f"     范围: {param_info['range']}")
                    if 'default' in param_info:
                        print(f"     默认: {param_info['default']}")
            return True
    except Exception as e:
        print(f"❌ 获取API信息失败: {e}")
        return False

def process_video_file(video_path, use_dynamic_threshold=True, custom_threshold=None):
    """
    处理本地视频文件
    
    Args:
        video_path: 视频文件路径
        use_dynamic_threshold: 是否使用动态阈值
        custom_threshold: 自定义阈值 (0.1-0.9)
    """
    print(f"\n🎬 处理视频: {video_path}")
    
    # 准备请求
    url = f"{API_BASE_URL}/api/v1/segment"
    
    with open(video_path, 'rb') as f:
        files = {'video': f}
        data = {
            'split_mode': 'scene',
            'min_scene_length': 15,
            'visualize': True
        }
        
        # 设置阈值
        if not use_dynamic_threshold and custom_threshold is not None:
            data['threshold'] = custom_threshold
            print(f"   使用固定阈值: {custom_threshold}")
        else:
            print("   使用动态阈值（系统自动计算）")
        
        # 上传视频
        print("   上传中...")
        response = requests.post(url, files=files, data=data)
    
    if response.status_code != 200:
        print(f"❌ 上传失败: HTTP {response.status_code}")
        print(f"   {response.text}")
        return None
    
    # 获取任务信息
    task = response.json()
    task_id = task['id']
    print(f"   任务ID: {task_id}")
    
    # 等待处理完成
    return wait_for_task(task_id)

def process_video_url(video_url, use_dynamic_threshold=True, custom_threshold=None):
    """
    处理网络视频URL
    
    Args:
        video_url: 视频URL
        use_dynamic_threshold: 是否使用动态阈值
        custom_threshold: 自定义阈值 (0.1-0.9)
    """
    print(f"\n🌐 处理URL视频: {video_url}")
    
    # 准备请求
    url = f"{API_BASE_URL}/api/v1/segment-url"
    
    data = {
        'video_url': video_url,
        'split_mode': 'scene',
        'min_scene_length': 15,
        'visualize': True,
        'keep_video': False
    }
    
    # 设置阈值
    if not use_dynamic_threshold and custom_threshold is not None:
        data['threshold'] = custom_threshold
        print(f"   使用固定阈值: {custom_threshold}")
    else:
        print("   使用动态阈值（系统自动计算）")
    
    # 发送请求
    print("   提交任务...")
    response = requests.post(url, data=data)
    
    if response.status_code != 200:
        print(f"❌ 提交失败: HTTP {response.status_code}")
        print(f"   {response.text}")
        return None
    
    # 获取任务信息
    task = response.json()
    task_id = task['id']
    print(f"   任务ID: {task_id}")
    
    # 等待处理完成
    return wait_for_task(task_id)

def wait_for_task(task_id):
    """等待任务完成"""
    print("   处理中", end="")
    
    while True:
        # 获取任务状态
        response = requests.get(f"{API_BASE_URL}/api/v1/tasks/{task_id}")
        if response.status_code != 200:
            print(f"\n❌ 获取状态失败: HTTP {response.status_code}")
            return None
        
        task = response.json()
        status = task['status']
        progress = task['progress']
        
        # 更新进度显示
        print(f"\r   处理中... [{progress}%] {task['message']}", end="")
        
        if status == 'completed':
            print(f"\n✅ 处理完成!")
            return task['results']
        
        elif status == 'failed':
            print(f"\n❌ 处理失败: {task.get('error', '未知错误')}")
            return None
        
        elif status == 'cancelled':
            print(f"\n⚠️ 任务已取消")
            return None
        
        time.sleep(1)

def display_results(results):
    """显示处理结果"""
    if not results:
        return
    
    print("\n📊 处理结果:")
    print(f"   检测到 {results['scene_count']} 个场景")
    
    if results.get('scenes'):
        print("\n   场景列表:")
        for i, scene in enumerate(results['scenes'], 1):
            duration = scene['end_time'] - scene['start_time']
            print(f"   {i:3d}. {scene['start_time']:8.2f}s - {scene['end_time']:8.2f}s "
                  f"(时长: {duration:6.2f}s, 帧: {scene['start_frame']}-{scene['end_frame']})")
    
    if results.get('visualization_url'):
        print(f"\n   可视化图表: {API_BASE_URL}{results['visualization_url']}")

def main():
    """主函数"""
    print("=" * 60)
    print("SceneCut Pro API 使用示例")
    print("=" * 60)
    
    # 检查API服务
    if not check_api_health():
        sys.exit(1)
    
    # 获取API信息
    get_api_info()
    
    # 示例1: 处理本地视频文件
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        
        print("\n" + "=" * 60)
        print("示例1: 使用动态阈值处理视频")
        print("=" * 60)
        results = process_video_file(video_path, use_dynamic_threshold=True)
        display_results(results)
        
        print("\n" + "=" * 60)
        print("示例2: 使用固定阈值(0.5)处理视频")
        print("=" * 60)
        results = process_video_file(video_path, use_dynamic_threshold=False, custom_threshold=0.5)
        display_results(results)
    
    # 示例2: 处理URL视频
    else:
        print("\n" + "=" * 60)
        print("示例: 处理测试URL视频")
        print("=" * 60)
        
        # 这里使用一个示例URL，实际使用时替换为真实的视频URL
        test_url = "http://example.com/sample_video.mp4"
        print(f"\n⚠️ 使用示例URL: {test_url}")
        print("   实际使用时请替换为有效的视频URL")
        
        # results = process_video_url(test_url, use_dynamic_threshold=True)
        # display_results(results)
        
        print("\n💡 提示:")
        print("   1. 处理本地文件: python api_usage_example.py <video_file>")
        print("   2. 确保API服务器正在运行: python -m app.api.server")
        print("   3. 支持的视频格式: .mp4, .avi, .mov, .mkv, .flv, .wmv, .webm")

if __name__ == "__main__":
    main()
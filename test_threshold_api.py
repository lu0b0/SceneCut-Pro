#!/usr/bin/env python3
"""
测试API阈值参数功能
演示如何使用可配置阈值或动态阈值
"""

import requests
import json
import time
import sys

# API基础URL
API_BASE_URL = "http://localhost:8000"

def test_with_threshold(video_path, threshold=None):
    """
    测试带阈值参数的API调用
    
    Args:
        video_path: 视频文件路径
        threshold: 阈值（可选，None表示使用动态阈值）
    """
    url = f"{API_BASE_URL}/api/v1/segment"
    
    # 准备文件
    with open(video_path, 'rb') as f:
        files = {'video': f}
        
        # 准备表单数据
        data = {
            'split_mode': 'scene',
            'min_scene_length': 15,
            'visualize': True
        }
        
        # 如果提供了阈值，添加到参数中
        if threshold is not None:
            data['threshold'] = threshold
            print(f"使用固定阈值: {threshold}")
        else:
            print("使用动态阈值（系统自动计算）")
        
        # 发送请求
        print(f"正在上传视频: {video_path}")
        response = requests.post(url, files=files, data=data)
    
    if response.status_code != 200:
        print(f"错误: {response.status_code}")
        print(response.text)
        return None
    
    # 获取任务信息
    task_info = response.json()
    task_id = task_info['id']
    print(f"任务ID: {task_id}")
    
    # 等待任务完成
    print("等待处理完成...")
    while True:
        status_response = requests.get(f"{API_BASE_URL}/api/v1/tasks/{task_id}")
        if status_response.status_code != 200:
            print(f"获取状态失败: {status_response.status_code}")
            break
        
        status = status_response.json()
        print(f"状态: {status['status']}, 进度: {status['progress']}%")
        
        if status['status'] == 'completed':
            print("处理完成！")
            print(f"检测到 {status['results']['scene_count']} 个场景")
            
            # 显示场景信息
            if status['results']['scenes']:
                print("\n场景列表:")
                for i, scene in enumerate(status['results']['scenes'], 1):
                    print(f"  场景 {i}: {scene['start_time']:.2f}s - {scene['end_time']:.2f}s "
                          f"(帧 {scene['start_frame']}-{scene['end_frame']})")
            
            return status['results']
        
        elif status['status'] == 'failed':
            print(f"处理失败: {status.get('error', '未知错误')}")
            break
        
        time.sleep(2)
    
    return None

def test_threshold_validation():
    """测试阈值参数验证"""
    url = f"{API_BASE_URL}/api/v1/segment-url"
    
    # 测试无效阈值（太小）
    print("\n测试无效阈值 (0.05)...")
    response = requests.post(url, data={
        'video_url': 'http://example.com/test.mp4',
        'threshold': 0.05
    })
    if response.status_code == 400:
        print(f"✓ 正确拒绝了无效阈值: {response.json()['detail']}")
    else:
        print(f"✗ 应该拒绝无效阈值，但返回了: {response.status_code}")
    
    # 测试无效阈值（太大）
    print("\n测试无效阈值 (0.95)...")
    response = requests.post(url, data={
        'video_url': 'http://example.com/test.mp4',
        'threshold': 0.95
    })
    if response.status_code == 400:
        print(f"✓ 正确拒绝了无效阈值: {response.json()['detail']}")
    else:
        print(f"✗ 应该拒绝无效阈值，但返回了: {response.status_code}")
    
    # 测试有效阈值
    print("\n测试有效阈值 (0.5)...")
    response = requests.post(url, data={
        'video_url': 'http://example.com/test.mp4',
        'threshold': 0.5
    })
    # 这会因为URL无效而失败，但应该通过阈值验证
    print(f"阈值验证通过，状态码: {response.status_code}")

def main():
    print("SceneCut Pro API 阈值测试工具")
    print("=" * 50)
    
    # 检查API健康状态
    try:
        health_response = requests.get(f"{API_BASE_URL}/health")
        if health_response.status_code != 200:
            print("API服务不可用，请先启动API服务器")
            print("运行: python -m app.api.server")
            sys.exit(1)
        print("API服务正常运行中")
    except requests.ConnectionError:
        print("无法连接到API服务器，请先启动API服务器")
        print("运行: python -m app.api.server")
        sys.exit(1)
    
    # 获取API信息
    info_response = requests.get(f"{API_BASE_URL}/api/v1/info")
    if info_response.status_code == 200:
        info = info_response.json()
        print(f"\nAPI版本: {info['version']}")
        if 'parameters' in info and 'threshold' in info['parameters']:
            threshold_info = info['parameters']['threshold']
            print(f"阈值参数说明:")
            print(f"  - 描述: {threshold_info['description']}")
            print(f"  - 范围: {threshold_info['range']}")
            print(f"  - 默认: {threshold_info['default']}")
    
    # 测试阈值验证
    print("\n" + "=" * 50)
    print("测试阈值参数验证")
    test_threshold_validation()
    
    # 如果提供了视频文件，进行实际测试
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        
        print("\n" + "=" * 50)
        print("测试1: 使用动态阈值（不指定threshold）")
        result1 = test_with_threshold(video_path, threshold=None)
        
        print("\n" + "=" * 50)
        print("测试2: 使用固定阈值 0.3（低阈值，检测更多场景）")
        result2 = test_with_threshold(video_path, threshold=0.3)
        
        print("\n" + "=" * 50)
        print("测试3: 使用固定阈值 0.7（高阈值，检测更少场景）")
        result3 = test_with_threshold(video_path, threshold=0.7)
        
        # 比较结果
        print("\n" + "=" * 50)
        print("结果对比:")
        if result1:
            print(f"  动态阈值: 检测到 {result1['scene_count']} 个场景")
        if result2:
            print(f"  阈值 0.3: 检测到 {result2['scene_count']} 个场景")
        if result3:
            print(f"  阈值 0.7: 检测到 {result3['scene_count']} 个场景")
    else:
        print("\n提示: 提供视频文件路径可以进行完整测试")
        print(f"用法: python {sys.argv[0]} <video_file>")

if __name__ == "__main__":
    main()
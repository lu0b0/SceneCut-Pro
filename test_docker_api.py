#!/usr/bin/env python3
"""
Docker部署的API测试脚本
"""

import requests
import time
import json
import sys


def test_api_health(api_url="http://localhost:8000"):
    """测试API健康状态"""
    try:
        response = requests.get(f"{api_url}/health", timeout=10)
        response.raise_for_status()
        health_data = response.json()
        
        print("🏥 API健康检查:")
        print(f"  状态: {health_data['status']}")
        print(f"  时间: {health_data['timestamp']}")
        print(f"  版本: {health_data['version']}")
        print(f"  活动任务: {health_data['active_tasks']}")
        
        print("\n🔧 组件状态:")
        for component, status in health_data['components'].items():
            status_icon = "✅" if status else "❌"
            print(f"  {component}: {status_icon}")
        
        return health_data['status'] == 'healthy'
        
    except Exception as e:
        print(f"❌ 健康检查失败: {e}")
        return False


def test_api_info(api_url="http://localhost:8000"):
    """测试API信息端点"""
    try:
        response = requests.get(f"{api_url}/api/v1/info", timeout=10)
        response.raise_for_status()
        info_data = response.json()
        
        print("\nℹ️ API信息:")
        print(f"  名称: {info_data['name']}")
        print(f"  版本: {info_data['version']}")
        print(f"  描述: {info_data['description']}")
        print(f"  最大文件大小: {info_data['max_file_size']}")
        
        print("\n🔗 可用端点:")
        for name, endpoint in info_data['endpoints'].items():
            print(f"  {name}: {endpoint}")
        
        print(f"\n📁 支持格式: {', '.join(info_data['supported_formats'])}")
        
        return True
        
    except Exception as e:
        print(f"❌ API信息获取失败: {e}")
        return False


def test_url_processing(video_url, api_url="http://localhost:8000"):
    """测试URL视频处理"""
    try:
        print(f"\n🌐 测试URL视频处理: {video_url}")
        
        # 提交任务
        data = {
            'video_url': video_url,
            'split_mode': 'scene',
            'min_scene_length': 15,
            'visualize': True,
            'keep_video': False
        }
        
        response = requests.post(f"{api_url}/api/v1/segment-url", data=data, timeout=30)
        response.raise_for_status()
        task_info = response.json()
        
        task_id = task_info['id']
        print(f"✅ 任务创建成功: {task_id}")
        
        # 等待处理完成
        print("⏳ 等待处理完成...")
        start_time = time.time()
        
        while True:
            response = requests.get(f"{api_url}/api/v1/tasks/{task_id}", timeout=10)
            response.raise_for_status()
            status = response.json()
            
            elapsed = time.time() - start_time
            print(f"📈 进度: {status.get('progress', 0)}% - {status.get('message', '')} (用时: {elapsed:.1f}s)")
            
            if status['status'] == 'completed':
                print("✅ 处理完成!")
                
                # 获取结果
                response = requests.get(f"{api_url}/api/v1/download/{task_id}/scenes.json", timeout=10)
                response.raise_for_status()
                result_data = response.json()
                
                print(f"🎯 检测到 {len(result_data)} 个场景")
                
                # 显示前几个场景
                for i, scene in enumerate(result_data[:3]):
                    print(f"  场景 {i+1}: {scene['start_time']:.6f}s - {scene['end_time']:.6f}s")
                
                if len(result_data) > 3:
                    print(f"  ... 还有 {len(result_data)-3} 个场景")
                
                return True
                
            elif status['status'] in ['failed', 'cancelled']:
                print(f"❌ 任务失败: {status.get('error', '未知错误')}")
                return False
            
            time.sleep(3)
            
            # 超时检查
            if elapsed > 300:  # 5分钟超时
                print("⏰ 处理超时")
                return False
                
    except Exception as e:
        print(f"❌ URL处理测试失败: {e}")
        return False


def main():
    """主测试函数"""
    api_url = "http://localhost:8000"
    
    print("🧪 TransNetV2 Pro Docker API 测试")
    print("=" * 50)
    
    # 1. 健康检查
    if not test_api_health(api_url):
        print("❌ API健康检查失败，请检查服务状态")
        sys.exit(1)
    
    # 2. API信息
    if not test_api_info(api_url):
        print("❌ API信息获取失败")
        sys.exit(1)
    
    # 3. URL处理测试
    test_video_url = "https://sample-videos.com/zip/10/mp4/SampleVideo_640x360_1mb.mp4"
    print(f"\n📺 使用测试视频: {test_video_url}")
    
    if test_url_processing(test_video_url, api_url):
        print("\n🎉 所有测试通过!")
    else:
        print("\n❌ URL处理测试失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
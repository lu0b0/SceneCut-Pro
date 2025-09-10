#!/usr/bin/env python3
"""
视频分割API测试用例
测试完整的视频分割流程，从上传视频到获取分割时间段
"""

import requests
import time
import json
import os
from typing import List, Dict, Any


class VideoSegmentationAPITest:
    """视频分割API测试类"""
    
    def __init__(self, api_base_url: str = "http://localhost:8000"):
        self.api_base_url = api_base_url
        self.session = requests.Session()
    
    def test_video_segmentation(self, video_path: str) -> List[Dict[str, Any]]:
        """
        测试完整的视频分割流程
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            包含每段视频时间信息的列表
        """
        print(f"🎬 开始测试视频分割API")
        print(f"📁 视频文件: {video_path}")
        print(f"🌐 API地址: {self.api_base_url}")
        print("-" * 60)
        
        # 1. 检查文件是否存在
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        file_size = os.path.getsize(video_path)
        print(f"📊 文件大小: {file_size / (1024*1024):.2f} MB")
        
        # 2. 上传视频并创建分割任务
        print("\n🚀 步骤1: 上传视频并创建分割任务...")
        task_info = self._upload_video(video_path)
        task_id = task_info['id']
        print(f"✅ 任务创建成功")
        print(f"🆔 任务ID: {task_id}")
        print(f"📋 任务状态: {task_info['status']}")
        
        # 3. 轮询任务状态直到完成
        print("\n⏳ 步骤2: 监控任务处理进度...")
        final_status = self._wait_for_completion(task_id)
        
        if final_status['status'] != 'completed':
            raise RuntimeError(f"任务处理失败: {final_status.get('error', '未知错误')}")
        
        print(f"✅ 任务处理完成!")
        print(f"🎯 检测到 {final_status['results']['scene_count']} 个场景")
        
        # 4. 下载并解析结果
        print("\n📥 步骤3: 下载分割结果...")
        segments_data = self._download_results(task_id)
        
        # 5. 提取时间段信息
        print("\n📊 步骤4: 提取时间段信息...")
        time_segments = self._extract_time_segments(segments_data)
        
        # 6. 显示结果
        self._display_results(time_segments)
        
        return time_segments
    
    def _upload_video(self, video_path: str) -> Dict[str, Any]:
        """上传视频文件"""
        url = f"{self.api_base_url}/api/v1/segment"
        
        with open(video_path, 'rb') as video_file:
            files = {'video': video_file}
            data = {
                'split_mode': 'scene',
                'min_scene_length': 15,
                'visualize': True
            }
            
            response = self.session.post(url, files=files, data=data)
            response.raise_for_status()
            
            return response.json()
    
    def _wait_for_completion(self, task_id: str, max_wait_time: int = 600) -> Dict[str, Any]:
        """等待任务完成"""
        url = f"{self.api_base_url}/api/v1/tasks/{task_id}"
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            response = self.session.get(url)
            response.raise_for_status()
            
            status = response.json()
            current_status = status['status']
            progress = status.get('progress', 0)
            message = status.get('message', '')
            
            print(f"📈 进度: {progress}% | 状态: {current_status} | 信息: {message}")
            
            if current_status in ['completed', 'failed', 'cancelled']:
                return status
            
            time.sleep(2)
        
        raise TimeoutError(f"任务处理超时 (>{max_wait_time}秒)")
    
    def _download_results(self, task_id: str) -> Dict[str, Any]:
        """下载处理结果"""
        url = f"{self.api_base_url}/api/v1/download/{task_id}/scenes.json"
        
        response = self.session.get(url)
        response.raise_for_status()
        
        return response.json()
    
    def _extract_time_segments(self, segments_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """从结果数据中提取时间段信息"""
        if 'video_segments' not in segments_data:
            raise ValueError("结果数据中缺少video_segments字段")
        
        video_segments = segments_data['video_segments']
        time_segments = []
        
        for segment in video_segments:
            time_info = {
                'segment_id': segment['segment_id'],
                'start_time_seconds': segment['start_time_seconds'],
                'end_time_seconds': segment['end_time_seconds'],
                'duration_seconds': segment['duration_seconds'],
                'start_time_formatted': segment['start_time_formatted'],
                'end_time_formatted': segment['end_time_formatted'],
                'duration_formatted': segment['duration_formatted'],
                'start_frame': segment['start_frame'],
                'end_frame': segment['end_frame'],
                'frame_count': segment['frame_count']
            }
            time_segments.append(time_info)
        
        return time_segments
    
    def _display_results(self, time_segments: List[Dict[str, Any]]):
        """显示分割结果"""
        print(f"\n🎬 视频分割结果 ({len(time_segments)} 个片段):")
        print("=" * 80)
        
        for segment in time_segments:
            print(f"📺 片段 {segment['segment_id']:2d}: "
                  f"{segment['start_time_formatted']} → {segment['end_time_formatted']} "
                  f"(时长: {segment['duration_formatted']})")
            print(f"   ⏱️  秒数: {segment['start_time_seconds']:.3f}s → {segment['end_time_seconds']:.3f}s")
            print(f"   🎞️  帧数: {segment['start_frame']} → {segment['end_frame']} ({segment['frame_count']} 帧)")
            print()
        
        # 创建开始和结束时间数组
        start_times = [seg['start_time_seconds'] for seg in time_segments]
        end_times = [seg['end_time_seconds'] for seg in time_segments]
        
        print("📊 时间数组:")
        print(f"🟢 开始时间: {start_times}")
        print(f"🔴 结束时间: {end_times}")
        
        # 保存到JSON文件
        result_file = "video_segments_result.json"
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump({
                'segments': time_segments,
                'start_times_array': start_times,
                'end_times_array': end_times,
                'total_segments': len(time_segments)
            }, f, indent=2, ensure_ascii=False)
        
        print(f"💾 结果已保存到: {result_file}")


def test_health_check(api_base_url: str = "http://localhost:8000") -> bool:
    """测试API服务器健康状态"""
    try:
        response = requests.get(f"{api_base_url}/health", timeout=10)
        if response.status_code == 200:
            health_data = response.json()
            print(f"✅ API服务器健康状态: {health_data.get('status', 'unknown')}")
            return True
        else:
            print(f"❌ API服务器返回错误状态码: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ 无法连接到API服务器: {e}")
        return False


def main():
    """主测试函数"""
    # 配置
    VIDEO_PATH = "/mnt/e/transnetv2pro/out/ac487246-6dad-4d01-9e29-b7a87c88dce2.mp4"
    API_BASE_URL = "http://localhost:8000"
    
    print("🔬 视频分割API测试程序")
    print("=" * 60)
    
    try:
        # 1. 健康检查
        print("🏥 步骤0: API服务器健康检查...")
        if not test_health_check(API_BASE_URL):
            print("❌ API服务器不可用，请确保服务器正在运行")
            print("💡 启动命令: python -m app.api.server")
            return
        
        # 2. 创建测试实例
        api_test = VideoSegmentationAPITest(API_BASE_URL)
        
        # 3. 执行完整测试
        time_segments = api_test.test_video_segmentation(VIDEO_PATH)
        
        # 4. 输出最终结果
        print("\n" + "=" * 80)
        print("🎉 测试完成! 最终时间段数组:")
        
        start_times = [seg['start_time_seconds'] for seg in time_segments]
        end_times = [seg['end_time_seconds'] for seg in time_segments]
        
        print(f"📊 共检测到 {len(time_segments)} 个视频片段")
        print(f"🟢 开始时间数组: {start_times}")
        print(f"🔴 结束时间数组: {end_times}")
        
        # 验证时间段连续性
        print("\n🔍 时间段连续性验证:")
        for i in range(len(time_segments) - 1):
            current_end = time_segments[i]['end_time_seconds']
            next_start = time_segments[i + 1]['start_time_seconds']
            gap = next_start - current_end
            
            if abs(gap) > 0.1:  # 允许0.1秒的误差
                print(f"⚠️  片段 {i+1} 和 {i+2} 之间有时间间隔: {gap:.3f}秒")
            else:
                print(f"✅ 片段 {i+1} 和 {i+2} 时间连续")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        print(f"📋 详细错误信息:")
        traceback.print_exc()


if __name__ == "__main__":
    main()
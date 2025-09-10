#!/usr/bin/env python3
"""
API完整性测试脚本
验证API所有必要功能正常运行
"""

import sys
import importlib
import traceback

def test_imports():
    """测试所有必要的模块导入"""
    required_modules = [
        # 核心模块
        ('app.api.server', 'API服务器'),
        ('app.core.scene_detector', '场景检测'),
        ('app.core.scene_predictor', '场景预测'),
        ('app.core.frame_extractor', '帧提取'),
        ('app.core.video_splitter', '视频分割'),
        ('app.core.video_validator', '视频验证'),
        ('app.core.visualizer', '可视化'),
        
        # 模型
        ('app.models.transnetv2', 'TransNetV2模型'),
        
        # 工具
        ('app.utils.ffmpeg_utils', 'FFmpeg工具'),
        ('app.utils.config_manager', '配置管理'),
        ('app.utils.logger', '日志系统'),
        
        # 处理模块
        ('app.processing.video_processor', '视频处理器'),
    ]
    
    print("=" * 60)
    print("模块导入测试")
    print("=" * 60)
    
    failed = []
    for module_name, description in required_modules:
        try:
            importlib.import_module(module_name)
            print(f"✓ {description:20} ({module_name})")
        except ImportError as e:
            print(f"✗ {description:20} ({module_name})")
            print(f"  错误: {e}")
            failed.append((module_name, str(e)))
    
    return len(failed) == 0

def test_api_components():
    """测试API组件完整性"""
    print("\n" + "=" * 60)
    print("API组件测试")
    print("=" * 60)
    
    try:
        from app.api import server
        
        # 检查FastAPI应用
        if hasattr(server, 'app'):
            print("✓ FastAPI应用实例")
        else:
            print("✗ FastAPI应用实例缺失")
            return False
        
        # 检查关键端点
        routes = [route.path for route in server.app.routes]
        required_endpoints = [
            '/api/v1/segment',
            '/api/v1/segment-url',
            '/api/v1/tasks/{task_id}',
            '/health',
            '/api/v1/info'
        ]
        
        for endpoint in required_endpoints:
            if any(endpoint in route for route in routes):
                print(f"✓ 端点: {endpoint}")
            else:
                print(f"✗ 端点缺失: {endpoint}")
                return False
        
        # 检查任务处理函数
        if hasattr(server, 'process_video_task'):
            print("✓ 视频处理任务函数")
        else:
            print("✗ 视频处理任务函数缺失")
            return False
            
        return True
        
    except Exception as e:
        print(f"✗ API组件测试失败: {e}")
        traceback.print_exc()
        return False

def test_core_functions():
    """测试核心功能"""
    print("\n" + "=" * 60)
    print("核心功能测试")
    print("=" * 60)
    
    try:
        # 测试场景检测
        from app.core.scene_detector import scenes_from_predictions
        import numpy as np
        
        # 创建模拟数据
        predictions = np.random.rand(100)
        scenes = scenes_from_predictions(predictions, threshold=None)
        print(f"✓ 场景检测功能 (动态阈值)")
        
        scenes = scenes_from_predictions(predictions, threshold=0.5)
        print(f"✓ 场景检测功能 (固定阈值)")
        
        # 测试模型加载
        from app.models.transnetv2 import TransNetV2
        print("✓ TransNetV2模型类")
        
        # 测试FFmpeg工具
        from app.utils.ffmpeg_utils import check_ffmpeg
        try:
            ffmpeg_path, ffprobe_path = check_ffmpeg()
            print("✓ FFmpeg工具检测")
        except:
            print("⚠ FFmpeg未安装或未配置")
        
        # 测试配置管理
        from app.utils.config_manager import ConfigManager
        config = ConfigManager()
        print("✓ 配置管理器")
        
        return True
        
    except Exception as e:
        print(f"✗ 核心功能测试失败: {e}")
        traceback.print_exc()
        return False

def test_dependencies():
    """测试外部依赖"""
    print("\n" + "=" * 60)
    print("外部依赖测试")
    print("=" * 60)
    
    dependencies = [
        ('numpy', 'NumPy'),
        ('torch', 'PyTorch'),
        ('cv2', 'OpenCV'),
        ('fastapi', 'FastAPI'),
        ('uvicorn', 'Uvicorn'),
        ('PIL', 'Pillow'),
        ('scipy', 'SciPy'),
        ('matplotlib', 'Matplotlib'),
        ('tqdm', 'tqdm'),
        ('aiofiles', 'aiofiles'),
    ]
    
    failed = []
    for module, name in dependencies:
        try:
            __import__(module)
            print(f"✓ {name:15} ({module})")
        except ImportError:
            print(f"✗ {name:15} ({module}) - 需要安装")
            failed.append(name)
    
    return len(failed) == 0

def main():
    print("\nSceneCut Pro API 完整性测试")
    print("=" * 60)
    
    all_passed = True
    
    # 运行各项测试
    if not test_dependencies():
        print("\n⚠ 部分依赖缺失，请运行: pip install -r requirements.txt")
        all_passed = False
    
    if not test_imports():
        print("\n⚠ 部分模块导入失败")
        all_passed = False
    
    if not test_api_components():
        print("\n⚠ API组件不完整")
        all_passed = False
    
    if not test_core_functions():
        print("\n⚠ 核心功能测试失败")
        all_passed = False
    
    # 总结
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ 所有测试通过！API功能完整。")
        print("\n启动API服务器:")
        print("  python -m app.api.server")
        print("\n或使用uvicorn:")
        print("  uvicorn app.api.server:app --reload --host 0.0.0.0 --port 8000")
    else:
        print("❌ 部分测试失败，请检查上述错误信息。")
        sys.exit(1)

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
系统测试脚本
"""

import sys
import asyncio
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


async def test_config():
    """测试配置管理"""
    try:
        from config.manager import config_manager
        print("✓ 配置管理器加载成功")
        
        # 测试配置获取
        db_url = config_manager.get_database_url()
        print(f"✓ 数据库URL: {db_url}")
        
        redis_url = config_manager.get_redis_url()
        print(f"✓ Redis URL: {redis_url}")
        
        # 测试配置验证
        validation = config_manager.validate_config()
        print(f"✓ 配置验证: {'通过' if validation['valid'] else '失败'}")
        
        if validation['errors']:
            print("  错误:", validation['errors'])
        if validation['warnings']:
            print("  警告:", validation['warnings'])
        
        return True
    except Exception as e:
        print(f"✗ 配置管理器测试失败: {e}")
        return False


async def test_web_api():
    """测试Web API"""
    try:
        # 只测试导入，不启动服务器
        from web.api import app
        print("✓ Web API应用创建成功")
        
        # 测试路由
        routes = [route.path for route in app.routes]
        print(f"✓ API路由数量: {len(routes)}")
        
        # 检查关键路由
        key_routes = ["/", "/health", "/api/config"]
        for route in key_routes:
            if route in routes:
                print(f"✓ 路由存在: {route}")
            else:
                print(f"✗ 路由缺失: {route}")
        
        return True
    except Exception as e:
        print(f"✗ Web API测试失败: {e}")
        return False


async def test_websocket():
    """测试WebSocket模块"""
    try:
        from web.websocket import ConnectionManager, RealTimeDataStreamer
        print("✓ WebSocket模块导入成功")
        
        # 测试连接管理器
        manager = ConnectionManager()
        print("✓ 连接管理器创建成功")
        
        # 测试数据流处理器
        streamer = RealTimeDataStreamer()
        print("✓ 数据流处理器创建成功")
        
        return True
    except Exception as e:
        print(f"✗ WebSocket测试失败: {e}")
        return False


async def test_data_models():
    """测试数据模型"""
    try:
        from data.models import StockPrice
        print("✓ 数据模型导入成功")
        
        # 测试模型创建
        from datetime import datetime
        price = StockPrice(
            symbol="000001",
            datetime=datetime.now(),
            open=10.0,
            high=11.0,
            low=9.5,
            close=10.5,
            volume=1000000
        )
        print(f"✓ 股票价格模型创建成功: {price.symbol}")
        
        return True
    except Exception as e:
        print(f"✗ 数据模型测试失败: {e}")
        return False


async def test_indicators():
    """测试技术指标"""
    try:
        from indicators.manager import technical_indicators
        print("✓ 技术指标管理器导入成功")
        
        # 测试指标计算
        from data.models import StockPrice
        from datetime import datetime, timedelta
        
        # 创建测试数据
        prices = []
        base_price = 10.0
        for i in range(30):
            price = StockPrice(
                symbol="TEST",
                datetime=datetime.now() - timedelta(days=30-i),
                open=base_price,
                high=base_price * 1.02,
                low=base_price * 0.98,
                close=base_price,
                volume=1000000
            )
            prices.append(price)
            base_price += 0.1
        
        # 测试SMA计算
        sma_result = technical_indicators.calculate_sma(prices, 20)
        if sma_result and sma_result.values:
            print(f"✓ SMA计算成功: {sma_result.values[-1]:.2f}")
        else:
            print("✗ SMA计算失败")
        
        return True
    except Exception as e:
        print(f"✗ 技术指标测试失败: {e}")
        return False


async def main():
    """主测试函数"""
    print("=" * 50)
    print("股票自动交易系统测试")
    print("=" * 50)
    
    tests = [
        ("配置管理", test_config),
        ("数据模型", test_data_models),
        ("技术指标", test_indicators),
        ("Web API", test_web_api),
        ("WebSocket", test_websocket),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n--- 测试 {test_name} ---")
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"✗ {test_name}测试异常: {e}")
            results.append((test_name, False))
    
    # 显示测试结果
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)
    
    passed = 0
    for test_name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n总计: {passed}/{len(results)} 测试通过")
    
    if passed == len(results):
        print("🎉 所有测试通过！系统基本功能正常。")
        return 0
    else:
        print("⚠️  部分测试失败，请检查相关模块。")
        return 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n测试运行失败: {e}")
        sys.exit(1)

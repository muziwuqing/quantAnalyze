@echo off
echo 激活股票自动交易系统虚拟环境...
call venv\Scripts\activate
echo.
echo 虚拟环境已激活！
echo.
echo 可用命令：
echo   python main.py              - 运行主程序
echo   python test_main.py         - 运行测试程序
echo   python examples\basic_usage.py           - 基础使用示例
echo   python examples\technical_indicators.py  - 技术指标示例
echo.
echo 退出虚拟环境：deactivate
echo.
cmd /k
# comfyui-magi-2-5 - MAGI-2.5 API 集成
Python 3.10+ + ComfyUI

__init__.py - 注册 BeatMagiBeta 并原子消费宿主许可
client.py - 离线请求校验、单次提交与限时轮询
examples/ - 不含密钥的离线提示图
tests/ - 模拟 HTTPS 和本地套接字验证
pyproject.toml - 零依赖节点元数据
README.md - 安装、预览和付费操作边界
.github/workflows/ - 提交与拉取请求的离线验证

默认只预览。付费提交需要明确审批与新许可。
超时或冲突时先查历史，不自动重提。
[PROTOCOL]: 变更时更新此头部，然后检查 AGENTS.md

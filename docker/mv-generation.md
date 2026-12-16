# 在本机从歌词生成 MV

使用隔离的 Compose 项目和全新数据库。网关只监听 127.0.0.1 的 41837 端口。启动时会用工作室后端创建用户、单条视频项目、剧本和生成任务。请在可信的个人电脑上使用。本机部署不代表离线推理，工作进程会向所选供应商发送必要的文字和图片。

## 本机配置

在代码仓库外建一个仅自己可读写的目录，将其绝对路径设置为环境变量 `MV_WORK_DIR`。默认值为仓库的父目录。以下路径都相对该目录。目录权限建议 700，文件权限 600。

- `.mv.env` 存放四个互不相同的随机值，使用十六进制字符，每行一项。变量名为 `MV_MYSQL_PASSWORD`、`MV_MYSQL_ROOT_PASSWORD`、`MV_REDIS_PASSWORD` 和 `MV_JWT_SECRET`。不要在重启时重新生成。
- `login.txt` 包含两行，分别以 `用户名：` 和 `密码：` 开头，使用中文全角冒号。首次注册会成为独立数据库的首位管理员。登录文件和草稿只读挂载到后端。
- `.private/mv-subscription` 存放可用的 MiniMax 订阅密钥。工作进程只读挂载此文件以及宿主机的 `~/.codex/auth.json`。不要把密钥填入歌词、表单或日志。
- `v2/draft.json` 包含四个必填字符串，标题 `title`、歌词 `lyrics`、画面创意 `brief` 和音乐描述 `music_prompt`。可选的 `direction` 结构见后端 `mv_direction_plan.py`。预设两位角色、三个场景和 4 至 40 镜，每页恰好四镜，角色与场景索引从 0 开始。

## 启动与恢复

在仓库根运行 `./docker/start_mv.command --check` 检查本机配置。检查不会验证账户、下载模型或调用生成。启用 Docker Desktop 后，从以下三种方式中选择一种。启动会提交真实请求，可能消耗订阅额度或积分。

- 单独验证音乐权限时，使用仅本机用户可读写的 `.private/music-test` 目录。将待验证的音乐密钥存为 `candidate`，权限设为 600。运行 `./docker/start_mv.command --test-music`。只有 Celery 工作进程挂载此目录。工作室会优先用当前歌词生成一次实际歌曲，可能产生费用。通过时长检查和完整解码后，工作进程才把候选文件改名为 `music-key` 启用。相同任务后续沿用这份音轨。H3 单独使用订阅密钥。该模式与本机配乐互斥，重启仍需带上相同参数。
- 使用 Apple Silicon 本机配乐时运行 `./docker/start_mv.command --local-music`。需要 uv、FFmpeg 和 FFprobe。首次使用会下载约 28.52 GB 的 [Music 3 MLX 权重](https://huggingface.co/appautomaton/MiniMax-Music3-MLX)。使用独立的预发布推理库，长曲可能提前结束。此模式在宿主机生成配乐后启动容器。相同歌词和音乐风格复用这次生成的音轨。工作进程只能使用预先计算的匹配曲目，改词后需要重新运行启动命令。
- 运行 `./docker/start_mv.command` 使用云端音乐接口。[M Plan](https://platform.minimax.cn/subscribe/coding-plan) 已停用音乐模型。只有当前凭据能同时通过订阅检查并调用[音乐接口](https://platform.minimax.cn/docs/guides/music-generation)时才可用。工作室不会自动换用按量付费密钥。

浏览器打开后，在时间轴的生成进度中查看文字分镜、设定、实图和失败原因。重新运行相同配置只打开同一个项目，失败后请在工作室里重试。已返回的 H3 任务编号会保留。提交结果未知时先核对服务商记录，自动恢复会被阻止。渲染成功后仍需检查节奏、声音和画面。切换到其他项目时不要把私有素材误作公共素材发布。

使用 `./docker/start_mv.command --stop` 停止容器，数据卷保持不变。请同时备份数据库、本机配置、音乐缓存、上传目录和私有媒体卷。

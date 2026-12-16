#!/bin/bash
# Deploy the local studio and ask its backend to open the MV project.
set +x
set -euo pipefail
umask 077
export PATH="/usr/local/bin:/opt/homebrew/bin:/Applications/Docker.app/Contents/Resources/bin:$HOME/.local/bin:$PATH"

fail_mv() {
  printf '第二版工作室启动器：%s\n' "$1" >&2
  exit 1
}

run_mv_compose() {
  docker compose --env-file "$MV_WORK_DIR/.mv.env" -p aivideo-mv-v2 \
    "${compose_files[@]}" "$@"
}

check_mv_music() {
  local binary
  [[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] ||
    fail_mv '本机音乐生成需要 Apple Silicon Mac，并以原生 arm64 运行。'
  for binary in uv ffmpeg ffprobe; do
    command -v "$binary" >/dev/null || fail_mv "本机音乐生成需要 $binary。"
  done
  [[ -r "$music_provider" ]] || fail_mv '缺少 MiniMax Music 3 本机生成模块。'
  printf '%s\n' 'MiniMax Music 3 MLX 首次生成需下载约 28.52 GB 权重，另需依赖与音频临时空间。' \
    '预发布版的长曲效果尚未充分验证。权重许可见 https://huggingface.co/appautomaton/MiniMax-Music3-MLX'
}

run_mv_music() {
  HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 \
    uv run --no-project --isolated --no-env-file --python 3.13 --prerelease explicit \
    --with 'mlx-minimax-music3==0.0.1a0' --with 'huggingface_hub==1.4.1' \
    python -B "$music_provider" --draft "$MV_WORK_DIR/v2/draft.json" ||
    fail_mv '本机音乐未准备好，本次未提交生成任务。'
}

check_mv_inputs() {
  local input
  for input in "$MV_WORK_DIR/login.txt" "$MV_WORK_DIR/v2/draft.json" \
    "$HOME/.codex/auth.json" "$MV_WORK_DIR/.private/mv-subscription" \
    ../ai-pic-backend/app/mv_launch.py; do
    [[ -f "$input" && -s "$input" && -r "$input" ]] || fail_mv "必需文件缺失、为空或不可读（${input##*/}）。"
  done
}

check_mv_docker() {
  local endpoint diagnostic
  endpoint=$(docker context inspect --format '{{(index .Endpoints "docker").Host}}' 2>/dev/null) ||
    fail_mv '无法确认 Docker 上下文，请检查 Docker Desktop。'
  [[ "$endpoint" == unix:///* && "${DOCKER_HOST:-$endpoint}" == unix:///* ]] ||
    fail_mv '请使用本机 Docker Desktop 上下文。'
  if ! diagnostic=$(docker info --format '{{.ServerVersion}}' 2>&1); then
    case "$diagnostic" in
      *"permission denied"*|*"operation not permitted"*) fail_mv '当前进程无权访问本机 Docker 套接字，无法启动服务。' ;;
      *) fail_mv '无法连接本机 Docker，请检查 Docker Desktop 与当前上下文。' ;;
    esac
  fi
}

show_mv_project() {
  local url="$1"
  [[ "$url" == http://127.0.0.1:41837/login\?next=* ]] || return 1
  printf '%s\n' '第二版工作室已启动，可在 http://127.0.0.1:41837/ 查看进度。'
  if [[ "$(uname -s)" == Darwin ]]; then
    /usr/bin/open -a TextEdit "$MV_WORK_DIR/login.txt" || true
    /usr/bin/open "$url" || true
  fi
}

launch_mv_project() {
  local url
  printf '%s\n' '正在构建应用镜像。首次构建需要下载依赖。'
  run_mv_compose build ai-video-backend ai-video-frontend
  printf '%s\n' '正在等待 MySQL、Redis、API、生成任务服务及工作室页面就绪。'
  run_mv_compose up -d --no-build --wait --wait-timeout 420
  printf '%s\n' '正在通过工作室后端启动第二版项目。'
  if [[ "$test_music" == 1 ]]; then
    printf '%s\n' '正在等待工作室交付。请保留此窗口，关闭后可用同一启动器重新查看任务。'
    if ! run_mv_compose exec -T ai-video-backend python -m app.mv_launch --deliver 2>/dev/null |
        while IFS= read -r url; do
          if [[ "$url" == http://127.0.0.1:41837/login\?next=* ]]; then show_mv_project "$url"; fi
        done; then
      fail_mv '未能确认成片交付，请查看时间轴任务状态。'
    fi
    [[ -s "$result_dir/status.json" ]] || fail_mv '未收到交付记录。'
    printf '工作室已校验成片并保存至 %s\n' "$result_dir"
    if [[ "$(uname -s)" == Darwin ]]; then /usr/bin/open "$result_dir" || true; fi
  else
    url=$(run_mv_compose exec -T ai-video-backend python -m app.mv_launch 2>/dev/null | tail -n 1) ||
      fail_mv '后端未能确认任务状态。请先访问 http://127.0.0.1:41837/ 检查项目。'
    show_mv_project "$url" || fail_mv '后端未返回本机地址。'
  fi
}

mode=
local_music=0
test_music=0
music_provider=../ai-pic-backend/app/services/providers/minimax_provider/music_mlx.py
compose_files=(-f docker-compose.mv-generation.yml)
for arg in "$@"; do
  case "$arg" in
    --start|--check|--stop)
      [[ -z "$mode" ]] || fail_mv '启动、检查、停止只能选一项。'
      mode=$arg ;;
    --local-music) local_music=1 ;;
    --test-music) test_music=1 ;;
    *) fail_mv '可选参数为 --start、--check、--stop，可加 --local-music 或 --test-music。' ;;
  esac
done
if [[ "$local_music" == 1 ]]; then
  [[ "$test_music" == 0 ]] || fail_mv '请只选择一种音乐来源。'
  compose_files+=(-f docker-compose.mv-local-music.yml)
elif [[ "$test_music" == 1 ]]; then
  compose_files+=(-f docker-compose.mv-music-test.yml)
fi

unset CDPATH
cd -- "$(dirname "$0")"
MV_WORK_DIR=$(cd -- "${MV_WORK_DIR:-../..}" && pwd -P)
export MV_WORK_DIR
[[ -f "$MV_WORK_DIR/.mv.env" && -r "$MV_WORK_DIR/.mv.env" ]] || fail_mv '缺少工作室配置文件 .mv.env。'
docker compose version >/dev/null 2>&1 || fail_mv '请安装带有 Docker Compose 的 Docker Desktop。'
run_mv_compose config -q >/dev/null 2>&1 || fail_mv 'Compose 配置校验失败，请检查 .mv.env 和应用配置。'

if [[ "$mode" == --stop ]]; then
  check_mv_docker
  run_mv_compose stop
  printf '%s\n' '第二版工作室已停止，数据库和生成文件已保留。'
  exit 0
fi

check_mv_inputs
if [[ "$test_music" == 1 ]]; then
  credential_dir="$MV_WORK_DIR/.private/music-test"
  [[ -s "$credential_dir/candidate" || -s "$credential_dir/music-key" ]] || fail_mv '缺少待验证或已验证的独立音乐凭据。'
fi
if [[ "$local_music" == 1 ]]; then
  check_mv_music
fi
if [[ "$mode" == --check ]]; then
  printf '%s\n' 'Compose 配置与必需文件检查通过。未启动容器，未验证凭据或调用生成服务。'
  exit 0
fi
check_mv_docker
if [[ "$test_music" == 1 ]]; then
  result_dir="$MV_WORK_DIR/v2/result"
  [[ ! -L "$result_dir" ]] || fail_mv '交付目录不能是符号链接。'
  mkdir -p -m 700 "$result_dir"
fi
if [[ "$local_music" == 1 ]]; then
  run_mv_music
fi
launch_mv_project

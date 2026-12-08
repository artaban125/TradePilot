#!/bin/bash
# Docker + NVIDIA Container Toolkit 설치 (Ubuntu 24.04, sudo 로 한 번 실행)
#   sudo bash backend/deploy/install_docker.sh /data/docker
# 루트 디스크(/)가 작아서 이미지 저장 위치(data-root)를 /data 아래로 둔다.
set -euo pipefail
DATA_ROOT=${1:-/data/docker}
USER_NAME=${SUDO_USER:-$(logname)}
[ "$(id -u)" = 0 ] || { echo "sudo 로 실행하세요"; exit 1; }

apt-get update
apt-get install -y ca-certificates curl gnupg
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release; echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | gpg --dearmor --yes -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  > /etc/apt/sources.list.d/nvidia-container-toolkit.list
apt-get update

# Docker 가 처음 켜지기 전에 저장 위치를 정한다. containerd 이미지 저장소를 끄면 이미지가 data-root 에만 쌓인다.
mkdir -p /etc/docker "$DATA_ROOT"
cat > /etc/docker/daemon.json <<JSON
{
  "data-root": "$DATA_ROOT",
  "features": {"containerd-snapshotter": false},
  "log-driver": "json-file",
  "log-opts": {"max-size": "50m", "max-file": "3"}
}
JSON
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin nvidia-container-toolkit
nvidia-ctk runtime configure --runtime=docker
systemctl restart docker
systemctl enable docker
usermod -aG docker "$USER_NAME"

echo "== 확인 =="
docker --version; docker compose version
docker info 2>/dev/null | grep -E "Docker Root Dir|Runtimes"
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi --query-gpu=name --format=csv,noheader
df -h / "$DATA_ROOT" | tail -2
echo "끝. $USER_NAME 은 로그아웃 후 다시 접속해야 sudo 없이 docker 를 쓸 수 있습니다."

# Docker 배포 (12-08 이규남)

백엔드(FastAPI + VLM + LLM, GPU)와 화면(nginx)을 컨테이너 2개로 실행한다. 모델·실행 기록·보관함은 이미지에 넣지 않고 서버 폴더를 연결한다.

| 파일 | 내용 |
|---|---|
| `Dockerfile.backend` | pytorch 2.6.0 + CUDA 12.4 베이스, `requirements-model.txt` (서버 tp-serve 와 같은 버전), `requirements-ocr.txt` (사진·스캔 원문 위치용 글자 인식, CPU), 실행에 필요한 코드만 복사 |
| `Dockerfile.web` | `frontend/` 를 vite 로 빌드 → nginx 로 내보냄 (`frontend/` 파일은 고치지 않음) |
| `nginx.conf` | `/api/…` → `backend:8000/…` (vite 개발 서버 proxy 와 같은 규칙) |
| `docker-compose.yml` | 두 서비스, GPU 1장, 자동 재시작, 포트는 127.0.0.1 에만 (5173 화면, 8000 백엔드) |
| `.env.example` | 서버 경로 설정 틀. `.env` 로 복사해 채움 (git 제외) |
| `install_docker.sh` | Docker + NVIDIA Container Toolkit 설치, 저장 위치를 /data 아래로 (sudo 로 한 번) |

## 처음 한 번

```bash
sudo bash backend/deploy/install_docker.sh <프로젝트 폴더>/docker   # 설치 뒤 다시 접속 (docker 그룹)
cd backend/deploy && cp .env.example .env && vi .env       # 경로 채우기
docker compose build
```

## 실행·중지·로그

```bash
cd backend/deploy
docker compose up -d                 # 시작 (모델 올리는 데 몇 분, 상태는 docker compose ps 의 healthy)
docker compose logs -f backend
docker compose down                  # 중지 (볼륨의 보관함·실행 기록은 남음)
```

## 새 버전 반영

```bash
git pull && cd backend/deploy && docker compose up -d --build
```

되돌리기: 이전 커밋으로 `git checkout <커밋>` 후 같은 명령. conda 방식으로 돌아가려면 `docker compose down` 후 예전 재시작 스크립트.

## 주의

- GPU 24GB 에는 서비스 하나만 올라간다. conda 로 띄운 백엔드(8000)와 컨테이너를 동시에 model 모드로 띄우지 않는다.
- 같은 포트(5173·8000)를 쓰므로 예전 uvicorn·vite 를 먼저 끈다.
- `.env`, 서버 주소·경로는 커밋하지 않는다 (저장소 공개).
- Docker 이미지·컨테이너 저장 위치(data-root)는 **프로젝트 폴더 안**(`<프로젝트 폴더>/docker`)에 둔다. 폴더 안 파일은 root 소유라 지울 때 sudo 가 필요하다.

## 서버 넘기기 전 (프로젝트 종료)

```bash
cd backend/deploy && docker compose down --rmi all
sudo systemctl stop docker docker.socket
sudo rm -rf <프로젝트 폴더>/docker          # 프로젝트 폴더를 지울 때 함께 지워짐
# Docker 자체를 지우려면: sudo apt-get purge -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin nvidia-container-toolkit
#   sudo rm -rf /etc/docker /var/lib/containerd /etc/apt/sources.list.d/docker.list /etc/apt/sources.list.d/nvidia-container-toolkit.list
```

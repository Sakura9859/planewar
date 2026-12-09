# 排行榜后端 / Leaderboard backend

`board.py` 是游戏「全网排行榜」的服务端：纯 Python 3 标准库（`http.server` + `sqlite3`），零依赖，单文件。这正是 https://baiyu98.one 线上在跑的那一份代码。

The global-leaderboard server for the game: pure Python 3 standard library (`http.server` + `sqlite3`), zero dependencies, single file — the same code that runs in production at baiyu98.one.

## 接口 / Endpoints

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/planewar/health` | GET | 健康检查 |
| `/api/planewar/top` | GET | 拉取当前赛季排行榜（`?season=YYYY-MM` 可指定赛季） |
| `/api/planewar/score` | POST | 提交成绩（JSON，带限流与基本校验） |

排行榜按月分赛季（`YYYY-MM`），成绩存本地 SQLite。

## 运行 / Run

直接跑（前台）：

```bash
python3 board.py
# 默认监听 127.0.0.1:18811，数据库 leaderboard.db 建在本文件同目录
```

环境变量 / Environment:

| 变量 | 默认 | 说明 |
| :--- | :--- | :--- |
| `PLANEWAR_HOST` | `127.0.0.1` | 监听地址 |
| `PLANEWAR_PORT` | `18811` | 监听端口 |
| `PLANEWAR_DB` | `./leaderboard.db` | SQLite 路径 |

生产部署（systemd + nginx 反代）见同目录 `planewar-board.service`、`nginx-planewar.conf` 与一键脚本 `deploy.sh`：

```bash
sudo APP_DIR=/opt/planewar NGINX_SITE=/etc/nginx/sites-enabled/your-site ./deploy.sh
```

游戏前端请求的是相对路径 `/api/planewar/*`，所以后端必须与静态页面同域部署（或自行改前端路径）。没有后端时游戏自动回退到本地排行榜，不影响游玩。

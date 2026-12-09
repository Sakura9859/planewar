# board.py — Plane War global leaderboard backend (stdlib only).
import hashlib
import json
import os
import sqlite3
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

DB_PATH = os.environ.get(
    "PLANEWAR_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "leaderboard.db"),
)
HOST = os.environ.get("PLANEWAR_HOST", "127.0.0.1")
PORT = int(os.environ.get("PLANEWAR_PORT", "18811"))

SCORE_PATH = "/api/planewar/score"
TOP_PATH = "/api/planewar/top"
HEALTH_PATH = "/api/planewar/health"

DB_LOCK = threading.Lock()
DB_CONN = None

RATE_LOCK = threading.Lock()
RATE_RECORDS = {}


def current_season():
    now = datetime.now()
    return f"{now.year:04d}-{now.month:02d}"


def normalize_season(value):
    if not isinstance(value, str):
        return current_season()

    s = value.strip()
    if len(s) < 6 or len(s) > 7:
        return current_season()
    if s[4] != "-" or not s[:4].isdigit() or not s[5:].isdigit():
        return current_season()

    month_str = s[5:]
    if len(month_str) < 1 or len(month_str) > 2:
        return current_season()

    month = int(month_str)
    if month < 1 or month > 12:
        return current_season()

    return f"{s[:4]}-{month:02d}"


def normalize_name(value):
    if not isinstance(value, str):
        return None

    name = value.strip()
    if len(name) < 1 or len(name) > 12:
        return None

    name = (
        name.replace("<", "")
        .replace(">", "")
        .replace("&", "")
        .replace('"', "")
        .replace("'", "")
    )
    name = name.strip()

    if name == "":
        name = "无名少侠"

    return name


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def get_client_ip(handler):
    ip = handler.headers.get("X-Real-IP")
    if not ip:
        xff = handler.headers.get("X-Forwarded-For")
        if xff:
            ip = xff.split(",")[0].strip()
    if not ip:
        ip = handler.client_address[0]
    return ip.strip()


def check_rate(ip_hash):
    now = time.time()

    with RATE_LOCK:
        arr = RATE_RECORDS.get(ip_hash)
        if arr is None:
            arr = []
            RATE_RECORDS[ip_hash] = arr

        cutoff = now - 3600
        arr[:] = [t for t in arr if t > cutoff]

        if arr and now - arr[-1] < 10:
            return "too fast"
        if len(arr) >= 30:
            return "too many"

        arr.append(now)
        return None


def init_db():
    global DB_CONN

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    DB_CONN = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=5.0)
    DB_CONN.execute("PRAGMA journal_mode=WAL")
    DB_CONN.execute("PRAGMA busy_timeout=5000")

    with DB_LOCK:
        DB_CONN.execute(
            """
            CREATE TABLE IF NOT EXISTS scores (
                name TEXT,
                score INTEGER,
                stage INTEGER,
                acc INTEGER,
                season TEXT,
                ip_hash TEXT,
                updated_at INTEGER,
                PRIMARY KEY (season, name)
            )
            """
        )
        DB_CONN.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_scores_season_score
            ON scores(season, score DESC, updated_at ASC)
            """
        )
        DB_CONN.commit()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, obj):
        body = json.dumps(
            obj, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == HEALTH_PATH:
            self.send_json(200, {"ok": True})
        elif path == TOP_PATH:
            self.handle_top(parsed)
        elif path == SCORE_PATH:
            self.send_json(405, {"error": "method not allowed"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == SCORE_PATH:
            self.handle_score()
        elif path in (TOP_PATH, HEALTH_PATH):
            self.close_connection = True
            self.send_json(405, {"error": "method not allowed"})
        else:
            self.close_connection = True
            self.send_json(404, {"error": "not found"})

    def _handle_other_method(self):
        path = urlsplit(self.path).path
        self.close_connection = True

        if path in (SCORE_PATH, TOP_PATH, HEALTH_PATH):
            self.send_json(405, {"error": "method not allowed"})
        else:
            self.send_json(404, {"error": "not found"})

    do_PUT = _handle_other_method
    do_DELETE = _handle_other_method
    do_PATCH = _handle_other_method
    do_OPTIONS = _handle_other_method
    do_HEAD = _handle_other_method

    def handle_top(self, parsed):
        qs = parse_qs(parsed.query, keep_blank_values=True)

        limit_raw = qs.get("limit", ["10"])[0]
        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            limit = 10
        if limit < 1:
            limit = 1
        elif limit > 50:
            limit = 50

        season_raw = qs.get("season", [None])[0]
        if season_raw is None:
            season = current_season()
        else:
            season = normalize_season(season_raw)

        with DB_LOCK:
            rows = DB_CONN.execute(
                """
                SELECT name, score, stage, acc, updated_at
                FROM scores
                WHERE season = ?
                ORDER BY score DESC, updated_at ASC, name ASC
                LIMIT ?
                """,
                (season, limit),
            ).fetchall()

        result = [
            {
                "name": row[0],
                "score": row[1],
                "stage": row[2],
                "acc": row[3],
                "d": row[4],
            }
            for row in rows
        ]
        self.send_json(200, result)

    def handle_score(self):
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            length = 0
        else:
            try:
                length = int(length_header)
            except (TypeError, ValueError):
                self.close_connection = True
                self.send_json(400, {"error": "bad json"})
                return

            if length < 0:
                self.close_connection = True
                self.send_json(400, {"error": "bad json"})
                return

        if length > 2048:
            self.close_connection = True
            self.send_json(413, {"error": "body too large"})
            return

        ip = get_client_ip(self)
        ip_hash = hashlib.sha256(ip.encode("utf-8")).hexdigest()

        rate_error = check_rate(ip_hash)
        if rate_error is not None:
            self.close_connection = True
            self.send_json(429, {"error": rate_error})
            return

        body = self.rfile.read(length) if length > 0 else b""
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            self.send_json(400, {"error": "bad json"})
            return

        if not isinstance(data, dict):
            self.send_json(400, {"error": "bad json"})
            return

        name = normalize_name(data.get("name"))
        if name is None:
            self.send_json(400, {"error": "invalid name"})
            return

        prev_name = normalize_name(data.get("prevName"))

        score = data.get("score")
        if not is_int(score) or score < 0 or score > 999999:
            self.send_json(400, {"error": "invalid score"})
            return

        stage = data.get("stage")
        if not is_int(stage) or stage < 1 or stage > 999:
            self.send_json(400, {"error": "invalid stage"})
            return

        acc = data.get("acc")
        if not is_int(acc) or acc < 0 or acc > 100:
            self.send_json(400, {"error": "invalid acc"})
            return

        season = normalize_season(data.get("season"))
        now = int(time.time())

        with DB_LOCK:
            if prev_name is not None and prev_name != name:
                # 改名：删掉同一赛季旧名那行（榜按名字区分，不分玩家）
                DB_CONN.execute(
                    "DELETE FROM scores WHERE season = ? AND name = ?",
                    (season, prev_name),
                )

            row = DB_CONN.execute(
                "SELECT score FROM scores WHERE season = ? AND name = ?",
                (season, name),
            ).fetchone()

            if row is None:
                DB_CONN.execute(
                    """
                    INSERT INTO scores
                    (name, score, stage, acc, season, ip_hash, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (name, score, stage, acc, season, ip_hash, now),
                )
                current_score = score
            elif score > row[0]:
                DB_CONN.execute(
                    """
                    UPDATE scores
                    SET score = ?, stage = ?, acc = ?, updated_at = ?
                    WHERE season = ? AND name = ?
                    """,
                    (score, stage, acc, now, season, name),
                )
                current_score = score
            else:
                current_score = row[0]

            rank = (
                DB_CONN.execute(
                    """
                    SELECT COUNT(*)
                    FROM scores
                    WHERE season = ? AND score > ?
                    """,
                    (season, current_score),
                ).fetchone()[0]
                + 1
            )

            total = DB_CONN.execute(
                "SELECT COUNT(*) FROM scores WHERE season = ?",
                (season,),
            ).fetchone()[0]

            DB_CONN.commit()

        log_name = name.replace("\n", "\\n").replace("\r", "\\r")
        print(
            f"{time.strftime('%Y-%m-%d %H:%M:%S')} "
            f"season={season} name={log_name} score={score} rank={rank}",
            flush=True,
        )

        self.send_json(200, {"rank": rank, "total": total})


def main():
    init_db()

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"planewar board listening on http://{HOST}:{PORT}", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if DB_CONN is not None:
            DB_CONN.close()


if __name__ == "__main__":
    main()

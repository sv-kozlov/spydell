"""Loopback-only project dashboard. All state stays in memory."""

import gzip
import hashlib
import json
import os
import re
import stat
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import dashboard_markdown, dashboard_tree, dashboard_usage, document_paths, workspace
from .compat import stamp
from .experience.sources import read, source_path
from .state import StateError, identifier

ASSETS = Path(__file__).parent / "assets"
DIAGRAMS = (".mmd", ".mermaid", ".svg", ".png")


def _inventory(root):
    """Fingerprint inputs, including additions, replacements and branch changes."""
    checkout = workspace.checkout(root) or {}
    branch = checkout.get("ref", "").removeprefix("refs/heads/") or checkout.get("head", "")[:10]
    folders, packages, docs, marks = [], [], [], {}
    sets = source_path(root, "docs/.spydell")
    changes = source_path(root, "openspec/changes")
    for base in (sets, changes, source_path(root, "openspec/specs"), source_path(root, "docs/architecture"),
                 source_path(root, "docs/diagrams"), source_path(root, "openspec/schemas")):
        for directory, children, names in base.walk():
            if any((directory / child).is_symlink() for child in children + names):
                raise StateError("Ссылка в дереве документов")
            if directory == sets:
                folders = sorted(p for p in (sets / c for c in children)
                                 if document_paths.allowed(p.name)
                                 and ((p / "map.md").is_file() or (p / "roadmap.md").is_file() or (p / "history").is_dir()))
            if directory == changes:
                packages = sorted(changes / identifier(c) for c in children
                                  if c != "archive" and document_paths.allowed(c))
            if directory == changes / "archive":
                packages.extend(sorted(directory / c for c in children
                                       if re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-zA-Z0-9][a-zA-Z0-9_.-]*", c)))
            for name in names:
                event = base == sets and directory.name == "history" and name.endswith(".yaml")
                if not event and base != changes and name != "schema.yaml" and not name.endswith((".md", *DIAGRAMS)) and name != "usage.jsonl":
                    continue
                path = directory / name
                rel = path.relative_to(root)
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise StateError("Нужны обычные файлы документов без ссылок")
                marks[str(rel)] = info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
                if name.endswith((".md", *DIAGRAMS)) and all(map(document_paths.allowed, rel.parts)):
                    docs.append(str(rel))
    extra = ["README.md", "AGENTS.md", "openspec/priorities.md", "openspec/config.yaml", "openspec/config.yml"]
    if (root / "docs").is_dir():
        extra.extend(str(p.relative_to(root)) for p in (root / "docs").iterdir()
                     if p.name.endswith((".md", *DIAGRAMS)) and document_paths.allowed(p.name))
    for name in extra:
        path = source_path(root, name)
        if path.exists():
            if not document_paths.safe(root, name):
                raise StateError("Недоступный документ проекта")
            marks[name] = stamp(path)
            if name.endswith((".md", *DIAGRAMS)):
                docs.append(name)
    return branch, folders, packages, sorted(docs), marks


def _client(editor):
    thread = os.getenv("CODEX_THREAD_ID", "")
    if editor == "auto":
        editor = ("cursor" if os.getenv("CURSOR_TRACE_ID") else
                  "vscode" if os.getenv("TERM_PROGRAM") == "vscode" else "none")
    return {"editor": editor, "thread": thread if re.fullmatch(r"[a-fA-F0-9-]{36}", thread) else ""}


class Dashboard:
    def __init__(self, project, usage=None, editor="auto"):
        if project.store:
            raise StateError("Дашборд читает локальные документы. Укажите их каталог через --planning-root.")
        self.root = project.planning
        self.client = _client(editor)
        self.usage = usage
        if usage:
            source_path(self.root, usage)
        self.lock = threading.Lock()
        self.previous = None
        self.documents = set()

    def snapshot(self):
        with self.lock:
            inventory = _inventory(self.root)
            branch, folders, packages, docs, marks = inventory
            if self.usage:
                marks[self.usage] = stamp(source_path(self.root, self.usage))
            if inventory != self.previous:
                result = dashboard_tree.build(self.root, folders, packages, docs)
                result.update(branch=branch, client=self.client)
                if self.usage:
                    result["usage"] = dashboard_usage.summarize(source_path(self.root, self.usage))
                    result["usage"]["file"] = self.usage
                else:
                    for folder, initiative in zip(folders, result["initiatives"]):
                        if (folder / "usage.jsonl").exists():
                            initiative["usage"] = dashboard_usage.summarize(folder / "usage.jsonl")
                self.body = json.dumps(result, ensure_ascii=False).encode()
                self.etag = '"' + hashlib.sha256(self.body).hexdigest() + '"'
                self.previous = inventory
                self.documents = set(docs)
            return self.etag, self.body

    def document(self, name):
        if name not in self.documents or not document_paths.safe(self.root, name):
            raise FileNotFoundError
        path = source_path(self.root, name)
        if name.endswith((".svg", ".png")):
            return json.dumps(dict(path=str(path), image=True)).encode()
        text = read(path, 2_000_000).decode("utf-8")
        if name.endswith((".mmd", ".mermaid")):
            return json.dumps(dict(path=str(path), mermaid=text)).encode()
        return json.dumps(dict(path=str(path), **dashboard_markdown.render(text, name, self.documents))).encode()

    def image(self, name):
        if (name not in self.documents or not name.endswith((".svg", ".png"))
                or not document_paths.safe(self.root, name)):
            raise FileNotFoundError
        return read(source_path(self.root, name), 8_000_000)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin", "http://" + host) != "http://" + host:
            return self.send_error(403)
        if self.server.authorize and not self.server.authorize():
            return self.send_error(403)
        try:
            target = urlsplit(self.path)
            if target.path == "/":
                return self.reply(self.server.page, "text/html")
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return self.send_error(403)
            if target.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if target.path == "/mermaid.js":
                return self.reply(self.server.mermaid, "application/javascript")
            if target.path == "/image":
                name = parse_qs(target.query).get("path", [""])[0]
                mime = "image/svg+xml" if name.endswith(".svg") else "image/png"
                return self.reply(self.server.board.image(name), mime)
            if target.path == "/dashboard.json":
                tag, body = self.server.board.snapshot()
                if self.headers.get("If-None-Match") == tag:
                    self.send_response(304)
                    self.end_headers()
                    return
                return self.reply(body, tag=tag)
            if target.path == "/document":
                name = parse_qs(target.query).get("path", [""])[0]
                return self.reply(self.server.board.document(name))
            self.send_error(404)
        except FileNotFoundError:
            self.send_error(404)
        except (ValueError, OSError, RecursionError):
            self.send_error(503)

    def reply(self, body, mime="application/json", tag=None):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        policy = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; "
        if mime == "text/html":
            policy += "script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' blob: data:"
        else:
            policy += "sandbox"
        self.send_header("Content-Security-Policy", policy)
        if tag:
            self.send_header("ETag", tag)
        self.end_headers()
        self.wfile.write(body)


def server(board, port=0, *, authorize=None):
    if not 0 <= port <= 65535:
        raise ValueError("Порт должен быть от 0 до 65535")
    template = dashboard_tree.data.TEMPLATE.read_text(encoding="utf-8")
    mermaid = gzip.decompress((ASSETS / "mermaid.min.js.gz").read_bytes())
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.authorize = authorize
    http.mermaid = mermaid
    http.board = board
    http.page = template.replace(dashboard_tree.data.PLACEHOLDER, 'null').encode()
    return http


class LiveDashboard:
    """One loopback listener for the lifetime of an MCP connection."""

    def __init__(self, project, authorize):
        board = Dashboard(project)
        board.snapshot()
        self.http = server(board, authorize=authorize)
        self.url = f"http://127.0.0.1:{self.http.server_port}/"
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        try:
            self.thread.start()
        except RuntimeError:
            self.http.server_close()
            raise

    def open(self, no_open):
        opened = False
        if not no_open:
            try:
                opened = bool(webbrowser.open(self.url))
            except (OSError, webbrowser.Error):
                pass  # The client can still display the URL.
        return {"url": self.url, "browser_opened": opened}

    def close(self):
        self.http.shutdown()
        self.thread.join()
        self.http.server_close()


def run(project, port, no_open, usage, editor):
    board = Dashboard(project, usage, editor)
    board.snapshot()
    with server(board, port) as http:
        url = f"http://127.0.0.1:{http.server_port}/"
        print(url, flush=True)
        if not no_open:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0

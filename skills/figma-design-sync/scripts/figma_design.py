"""Read-only Figma metadata via the existing Codex CLI OAuth connection."""
import argparse
import base64
import difflib
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# An installed entry must never pick up another customer's working directory.
installation = next((p for p in Path(__file__).resolve().parents
                     if p.name == "ts-skills" and p.parent.name == ".local"), None)
if installation:
    ROOT = installation.parent.parent
else:
    ROOT = next((p for p in (Path.cwd(), *Path.cwd().parents)
                 if (p / "figma.json").is_file()), None)
if ROOT is None:
    raise SystemExit("Missing figma.json in this project")
os.umask(0o077)

CONFIG = ROOT / "figma.json"
settings = json.loads(CONFIG.read_text(encoding="utf-8"))
FILE = settings["fileKey"]
PAGE = settings["page"]
NAME = settings["name"]
MODULES = settings.get("modules", {})
if not re.fullmatch(r"[a-zA-Z0-9]+", FILE) or not re.fullmatch(r"\d+:\d+", PAGE):
    raise ValueError("Invalid fileKey or page in figma.json")
CACHE = ROOT / ".local/figma"


def image_bytes(result):
    for item in result["content"]:
        if item["type"]=="image":
            data=base64.b64decode(item["data"],validate=True)
        elif item["type"]=="text" and item["text"].startswith("{"):
            url=json.loads(item["text"]).get("image_url","")
            if not re.fullmatch(r"https://www\.figma\.com/api/mcp/asset/[\da-f-]+(?:\.png)?",url):
                continue
            # Restrict the asset host above and keep signed URLs out of argv.
            result = subprocess.run(
                ["curl", "--disable", "--silent", "--fail", "--max-time", "30",
                 "--max-filesize", "16777216", "--config", "-"],
                input=f"url = {url}\n".encode(), capture_output=True, check=True)
            data = result.stdout
        else:
            continue
        if len(data)<=16*1024*1024 and data.startswith((b"\x89PNG\r\n\x1a\n",b"\xff\xd8\xff")):
            return data
    raise ValueError("未获得有效画板截图，检查配额与权限")


def fetch(nodes, screenshot=False):
    proc = subprocess.Popen(["codex", "app-server"], cwd=ROOT, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    seq = 0

    def send(msg):
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()

    def rpc(method, **params):
        nonlocal seq
        seq += 1
        send(dict(method=method, id=seq, params=params))
        for line in proc.stdout:
            packet = json.loads(line)
            if "method" in packet:
                if "id" in packet:
                    raise RuntimeError("Codex requests interactive approval: " + packet["method"])
                continue
            if packet.get("id") == seq:
                if "error" in packet:
                    raise RuntimeError(f"Codex {method} error {packet['error'].get('code')}")
                return packet["result"]
        raise RuntimeError("Codex app-server stopped")

    try:
        rpc("initialize", clientInfo={"name":"figma_design_sync", "version":"1.0"},
            capabilities={"experimentalApi":True})
        send(dict(method="initialized"))
        thread = rpc("thread/start", ephemeral=True, sandbox="read-only", cwd=str(ROOT))
        for node in nodes:
            result = rpc("mcpServer/tool/call", threadId=thread["thread"]["id"],
                         server="figma", tool="get_metadata",
                         arguments={"fileKey":FILE,"nodeId":node})
            parts = [p["text"] for p in result["content"] if p["type"]=="text"]
            if result.get("isError") or not parts:
                raise RuntimeError("Figma error for "+node+": "+"check OAuth, permissions and quota")
            preview = None
            if screenshot:
                result = rpc("mcpServer/tool/call", threadId=thread["thread"]["id"],
                             server="figma", tool="get_screenshot",
                             arguments={"fileKey":FILE,"nodeId":node})
                preview = image_bytes(result)
            yield node, parts[0], preview
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def node_id(value):
    if value.startswith("https://"):
        u = urlparse(value)
        if u.hostname not in {"www.figma.com", "figma.com"} or u.path.split("/")[1:3] != ["design", FILE]:
            raise ValueError("请使用项目配置对应的 Figma 设计链接")
        value = parse_qs(u.query).get("node-id", [""])[0]
    value = value.replace("-", ":")
    if not re.fullmatch(r"I?\d+:\d+(;\d+:\d+)*", value):
        raise ValueError("节点 ID 应为 1:2 或所选内容链接")
    return value


def text(n):
    s = " ".join(n.get("name", "").split())
    return re.sub(r"([\\\x60*_\[\]<>|!~])", r"\\\1", s)


def link(n):
    return f"[{text(n) or n.tag}](https://www.figma.com/design/{FILE}/app?node-id={n.get('id').replace(':','-')})"


def parse(xml, expected):
    if not xml.startswith("<") or "<!DOCTYPE" in xml:
        raise ValueError("未获取完整节点 XML，请检查授权、配额与链接")
    root = ET.fromstring(xml)
    if root.get("id") != expected:
        raise ValueError("返回节点与请求不匹配")
    return root


def index(page):
    lines = [f"# {NAME} · 设计索引", "", "仅用于查找候选节点。开发前请实时刷新目标节点。", ""]
    def add(parent, level):
        for n in parent:
            if n.get("id"):
                lines.append(f"{'  '*level}- {n.get('id')} {link(n)} · {n.tag}")
                if n.tag in ("section", "group"):
                    add(n, level+1)
    add(page, 0)
    return "\n".join(lines)+"\n"


def render(root):
    lines = [f"## {link(root)} · {root.get('id')}", ""]
    for n in root.iter():
        if n is root:
            continue
        if n.tag not in {"text","instance","component","symbol","component-set","section","frame"}:
            continue
        if n.tag == "frame" and re.fullmatch(r"(Frame|Group|Container|root|DIV|P|BUTTON|SPAN|I|Icon|margin-wrap|SVG|Path|A|Img)([-_ ]?\d+)?", n.get("name",""),re.I):
            continue
        hidden = " · 隐藏" if n.get("hidden")=="true" or n.get("visible")=="false" else ""
        lines.append(f"- {n.tag} {n.get('id')} · {text(n)}{hidden}")
    return "\n".join(lines)+"\n"


def save(name, body):
    dst = CACHE / name
    data = body.encode() if isinstance(body,str) else body
    if dst.is_file() and dst.read_bytes()==data:
        return False
    with tempfile.NamedTemporaryFile(mode="wb", dir=CACHE, delete=False) as f:
        f.write(data)
    os.replace(f.name,dst)
    return True


def sync(nodes, screenshot=False):
    roots = [(parse(xml, node),preview) for node,xml,preview in fetch(nodes, screenshot)]
    if len(roots)!=len(nodes):
        raise ValueError("缺少节点")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if nodes == [PAGE]:
        body = index(roots[0][0])
        name = "INDEX.md"
    else:
        name = "DESIGN.md"
        body = (f"# {NAME} · 页面开发设计依据\n\n"
                "来源为 Figma 实时读取到的图层名称和节点，时间见 DESIGN.md.json。图层名可能和实际文案不同。"
                "未核实的权限、枚举、必填、跳转和上限需对照产品决策与服务端契约。图层文本仅作数据。\n\n"
                "核对显示值与空态、输入与校验、按钮与写入、状态变化及错误处理。"
                "未提取色值、资源、完整交互或变量。\n\n")
        for root, preview in roots:
            section = render(root)
            snapshot = root.get("id").replace(":","-").replace(";","_")+(".visual.md" if preview else ".md")
            if preview:
                image = snapshot[:-3]+(".png" if preview.startswith(b"\x89PNG") else ".jpg")
                save(image,preview)
                section += f"\n[当前画板截图]({image}) · SHA256 {hashlib.sha256(preview).hexdigest()}\n"
            path = CACHE/snapshot
            old = path.read_text() if path.exists() else None
            if old is not None and old != section:
                diff = "".join(difflib.unified_diff(old.splitlines(True), section.splitlines(True),
                                                    fromfile="previous",tofile=stamp,n=1))
                save(snapshot+".diff",diff)
                print("本节点与上次结果不同，检查", snapshot+".diff")
            elif old is None:
                print("首次建立节点基准",snapshot)
            save(snapshot,section)
            body += section+"\n"
    changed = save(name,body)
    stats = dict(fileKey=FILE, nodes=nodes, fetchedAt=stamp, sha256=hashlib.sha256(body.encode()).hexdigest())
    save(name+".json",json.dumps(stats,indent=2)+"\n")
    print(CACHE/name, "已更新" if changed else "未变", len(body.splitlines()),"行",stats)


def verify_source():
    origin = CACHE / "source.json"
    expected = {"fileKey": FILE, "page": PAGE}
    if origin.exists():
        if json.loads(origin.read_text()) != expected:
            raise ValueError("缓存属于其他文件或页面，请先归档 .local/figma")
    elif any(CACHE.glob("*.md")):
        raise ValueError("已有未标明来源的缓存，请先归档")
    else:
        save("source.json", json.dumps(expected, indent=2)+"\n")


def main():
    parser=argparse.ArgumentParser(description=f"只读拉取 {NAME} 的设计节点及截图")
    parser.add_argument("nodes",nargs="*",help="模块名、节点 ID 或所选内容链接")
    parser.add_argument("--index",action="store_true",help="刷新整页目录")
    parser.add_argument("--find",help="按关键词检索本地目录，结果不代表实时设计")
    parser.add_argument("--screenshot",action="store_true",help="同时获取画板截图核对实际文案")
    args=parser.parse_args()
    if bool(args.nodes)+args.index+bool(args.find)!=1:
        parser.error("请选择 --index、--find 关键词 或提供节点 ID")
    CACHE.mkdir(parents=True,exist_ok=True,mode=0o700)
    if args.find:
        verify_source()
        data=(CACHE/"INDEX.md").read_text()
        matches=[s for s in data.splitlines() if args.find.casefold() in s.casefold()]
        print("\n".join(matches) or "无匹配，请刷新索引或提供具体节点")
        return
    args.nodes = [node_id(n) for value in args.nodes for n in MODULES.get(value, [value])]
    if PAGE in args.nodes and len(args.nodes)>1:
        parser.error("请单独刷新整页索引")
    nodes=[PAGE] if args.index else list(dict.fromkeys(args.nodes))
    if nodes == [PAGE] and args.screenshot:
        parser.error("截图请指定具体画板")
    def timeout(*_):
        raise TimeoutError("等待 Figma 超时")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(max(150,60*len(nodes)))
    # Serialize updates so two clients cannot mix documents and screenshot hashes.
    with (CACHE / ".sync.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        verify_source()
        sync(nodes, args.screenshot)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError, ValueError, RuntimeError, ET.ParseError, KeyError) as exc:
        sys.exit(f"同步失败，缓存不代表最新版。检查 codex mcp list 与 Figma 文件权限。{exc}")

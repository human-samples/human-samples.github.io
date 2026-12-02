#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人间样本 · GitHub Release 发版工具

**只给「功能 / 板块 / 采集方式」的变化发版。每日新收的人物条目不进 Release。**

用法（在本仓库根目录跑）：

    python3 scripts/release.py check           # 看今天有没有「该发版」的功能级改动
    python3 scripts/release.py sync            # CHANGELOG.md 顶部版本还没发 → 自动打 tag 建 release
    python3 scripts/release.py sync --dry-run  # 只打印要发什么，不真发
    python3 scripts/release.py list            # 列已发版本

判定「功能级改动」的规则（见 classify_changes）：
  - 改了 build.py / 模板结构 / 样式 / 脚本 / 文档 → 功能级
  - index.html、intro.html、library.html 去掉内嵌数据后仍不同 → 功能级
  - 只是 p/ 下多了样本页、source/*_public.json 多了条目、sitemap 多了 URL → 内容级，不发版

发布流程：
  1. 在 CHANGELOG.md 最上面写一节 `## vX.Y · YYYY-MM-DD · 标题`
  2. 跑 `python3 scripts/release.py sync`
  3. 脚本读那一节，打 tag（指向 HEAD）并建 GitHub Release，正文就是那一节的内容

凭证：从 `git credential fill` 取本机已缓存的 GitHub token（需 repo 权限）。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
REMOTE = "origin"

# 这些文件变了只说明「又收了人」，不是功能变化
CONTENT_ONLY_PREFIX = ("p/",)
CONTENT_ONLY_FILES = {
    "source/data_public.json",
    "source/craft_public.json",
    "sitemap.xml",
    "robots.txt",
}
# 这些 HTML 内嵌了数据，要比「去掉数据后的正文」
DATA_HTML = ("index.html", "intro.html", "library.html")

EMBED_RE = re.compile(
    r'(<script id="embedded(?:Data|Craft)"[^>]*>).*?(</script>)', re.S
)


def sh(*args, cwd=ROOT, check=True):
    r = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"✗ 命令失败：{' '.join(args)}\n{r.stderr.strip()}")
    return r.stdout.strip()


def git(*args, check=True):
    return sh("git", *args, check=check)


def repo_slug():
    url = git("remote", "get-url", REMOTE)
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?$", url)
    if not m:
        raise SystemExit(f"✗ 解析不出 GitHub 仓库地址：{url}")
    return m.group(1), m.group(2)


def token():
    for env in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(env):
            return os.environ[env]
    r = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True, text=True,
    )
    for line in r.stdout.splitlines():
        if line.startswith("password="):
            return line[len("password="):]
    raise SystemExit(
        "✗ 拿不到 GitHub 凭证。先跑一次 `git push` 让系统记住密码，"
        "或设置环境变量 GH_TOKEN。"
    )


def api(method, path, payload=None):
    owner, repo = repo_slug()
    url = f"https://api.github.com/repos/{owner}/{repo}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token()}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode()
            return json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:400]
        raise SystemExit(f"✗ GitHub API {method} {path} → {e.code}\n{detail}")


# ---------------- CHANGELOG 解析 ----------------

HEAD_RE = re.compile(r"^##\s+(v\d+\.\d+(?:\.\d+)?)\s*·\s*(\d{4}-\d{2}-\d{2})\s*·\s*(.+?)\s*$")


def parse_changelog():
    """返回 [{version, date, title, body}]，按文件顺序（新的在前）。"""
    if not CHANGELOG.exists():
        raise SystemExit(f"✗ 找不到 {CHANGELOG}")
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    out, cur = [], None
    for line in lines:
        m = HEAD_RE.match(line)
        if m:
            if cur:
                out.append(cur)
            cur = {"version": m.group(1), "date": m.group(2),
                   "title": m.group(3).strip(), "lines": []}
            continue
        if line.startswith("## "):      # 非版本小节（如「早期」）结束当前块
            if cur:
                out.append(cur)
            cur = None
            continue
        if cur is not None:
            cur["lines"].append(line)
    if cur:
        out.append(cur)
    for e in out:
        body = "\n".join(e.pop("lines"))
        # 可选：`<!-- target: <sha> -->` 指定 tag 指向的提交（历史版本补发时用）
        m = re.search(r"<!--\s*target:\s*([0-9a-f]{7,40})\s*-->", body)
        e["target"] = m.group(1) if m else "main"
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        e["body"] = body.strip() or "（无明细）"
    return out


def vkey(v):
    return tuple(int(x) for x in v.lstrip("v").split("."))


def published_tags():
    raw = git("tag", "-l", "v*", check=False)
    return sorted([t.strip() for t in raw.splitlines() if t.strip()], key=vkey)


# ---------------- 变更判定 ----------------

def normalize_html(text):
    """把内嵌的两大坨数据挖掉，只留页面结构。"""
    return EMBED_RE.sub(r"\1\2", text)


def classify_changes(base="HEAD"):
    """对比 base..工作区（含未提交改动），返回 (功能级文件, 内容级文件)。"""
    base_ref = base
    changed = set()
    # 已提交的差异
    diff = git("diff", "--name-only", f"{base_ref}..HEAD", check=False)
    changed |= {l.strip() for l in diff.splitlines() if l.strip()}
    # 未提交（含未跟踪）。porcelain 格式固定前两列是状态，第三列起是路径
    for line in git("status", "--porcelain", check=False).splitlines():
        if not line.strip():
            continue
        path = line[2:].strip()
        if " -> " in path:                 # 重命名
            path = path.split(" -> ")[-1]
        changed.add(path.strip('"'))

    feature, content = [], []
    for f in sorted(changed):
        if f.startswith(CONTENT_ONLY_PREFIX) or f in CONTENT_ONLY_FILES:
            content.append(f)
            continue
        if f in DATA_HTML:
            try:
                old = git("show", f"{base_ref}:{f}")
            except SystemExit:
                feature.append(f)          # 新增文件
                continue
            path = ROOT / f
            if not path.exists():
                feature.append(f)
                continue
            if normalize_html(old) == normalize_html(path.read_text(encoding="utf-8")):
                content.append(f)          # 只有数据变了
            else:
                feature.append(f)
            continue
        feature.append(f)
    return feature, content


# ---------------- 命令 ----------------

def cmd_check(args):
    tags = published_tags()
    base = tags[-1] if tags else git("rev-list", "--max-parents=0", "HEAD").splitlines()[0]
    feature, content = classify_changes(base)
    sections = parse_changelog()
    unreleased = [s for s in sections if s["version"] not in tags]

    print(f"上一个版本：{tags[-1] if tags else '（还没发过版）'}")
    print(f"对比基线：{base[:7]}")
    if content:
        print(f"内容级变化 {len(content)} 个文件（每日收录，不发版）：")
        for f in content[:8]:
            print(f"  · {f}")
        if len(content) > 8:
            print(f"  · …… 还有 {len(content) - 8} 个")
    if feature:
        print(f"功能级变化 {len(feature)} 个文件（应该发版）：")
        for f in feature[:12]:
            print(f"  · {f}")
    else:
        print("功能级变化：无")

    if unreleased:
        print(f"\nCHANGELOG 里待发的版本：{', '.join(s['version'] for s in unreleased)}")
        print("→ 跑 `python3 scripts/release.py sync` 发布")
        return 0
    if feature:
        print("\n⚠ 有功能级改动，但 CHANGELOG.md 没写新版本。")
        print("  在 CHANGELOG.md 最上面加一节 `## vX.Y · YYYY-MM-DD · 标题`，再跑 sync。")
        return 1
    print("\n✓ 没有需要发版的东西。")
    return 0


def cmd_sync(args):
    tags = published_tags()
    sections = parse_changelog()
    pending = [s for s in sections if s["version"] not in tags]
    if not pending:
        print(f"✓ 没有待发版本（已发：{', '.join(tags) or '无'}）")
        return 0

    # 按版本号从小到大发，保证 Releases 页顺序正确
    for sec in sorted(pending, key=lambda s: vkey(s["version"])):
        tag = sec["version"]
        name = f"{tag} · {sec['title']}"
        body = (f"{sec['body']}\n\n---\n\n"
                f"完整记录见 [CHANGELOG.md](https://github.com/{repo_slug()[0]}/"
                f"{repo_slug()[1]}/blob/main/CHANGELOG.md)。\n\n"
                f"主站：https://human-samples.github.io/\n\n"
                f"> 每日新收的人物条目不在这里记，站点「更新日志」视图按收录日期自动生成。")
        if args.dry_run:
            print(f"[dry-run] 会发 {tag}（{sec['date']}）· {sec['title']}  → target {sec['target'][:7]}")
            print("  " + body.splitlines()[0][:80])
            continue
        target = sec["target"]
        if target != "main":
            target = git("rev-parse", target)      # 补成完整 SHA，GitHub 不认短 SHA
        # 先本地打 annotated tag 并推上去，再建 release，避免 tag 与 release 对不上
        if not git("tag", "-l", tag, check=False).strip():
            git("tag", "-a", tag, target, "-m", f"{tag} · {sec['title']}")
        git("push", REMOTE, f"refs/tags/{tag}", check=False)
        rel = api("POST", "/releases", {
            "tag_name": tag,
            "name": name,
            "body": body,
            "target_commitish": target,
            "draft": False,
            "prerelease": False,
        })
        print(f"✓ 已发布 {tag} · {sec['title']}")
        print(f"  {rel.get('html_url', '')}")

    if not args.dry_run:
        git("fetch", REMOTE, "--tags", "--quiet", check=False)
    return 0


def cmd_list(args):
    tags = published_tags()
    if not tags:
        print("（还没发过版）")
        return 0
    sections = {s["version"]: s for s in parse_changelog()}
    for t in tags:
        s = sections.get(t)
        print(f"{t:8} {s['date'] if s else '?'}  {s['title'] if s else ''}")
    return 0


def main():
    p = argparse.ArgumentParser(description="人间样本 · GitHub Release 发版工具")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="判断有没有该发版的功能级改动").set_defaults(fn=cmd_check)
    s = sub.add_parser("sync", help="把 CHANGELOG 顶部未发的版本发出去")
    s.add_argument("--dry-run", action="store_true", help="只打印，不真发")
    s.set_defaults(fn=cmd_sync)
    sub.add_parser("list", help="列已发版本").set_defaults(fn=cmd_list)
    args = p.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()

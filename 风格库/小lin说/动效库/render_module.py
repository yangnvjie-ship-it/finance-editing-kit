#!/usr/bin/env python3
"""
小Lin说动效库 · JSON 参数一键实例化独立镜头 HTML 工具（v1.0）
位置：风格库/小lin说/动效库/render_module.py

用法示例：
  1) 查看可用模块与参数表（极省 token）：
     python3 render_module.py --list

  2) 单镜头一键生成：
     python3 render_module.py --module M-B4 \
       --params '{"t0":"社保","v0":520,"t1":"个税","v1":180,"t2":"残保金","v2":45,"brandName":"企业用工"}' \
       --theme gold-blue \
       --out "./某项目/05_税费拆账.html"

  3) 批量分镜 JSON 一键生成整集动效：
     python3 render_module.py --batch "./某项目/shots.json"
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SEARCH_DIRS = [BASE_DIR / "模块", BASE_DIR / "_待确认模块"]

THEMES = {
    "orig":      {"accent": "#EAE682", "accent2": "#16C784", "danger": "#E14678"},
    "gold-blue": {"accent": "#F4C95D", "accent2": "#4D7AE8", "danger": "#D63B45"},
    "amber-teal":{"accent": "#F5B864", "accent2": "#2AB7A9", "danger": "#C83232"},
}

PARAMS_PATTERN = re.compile(
    r"(/\*__PARAMS_START__\*/)(.*?)(/\*__PARAMS_END__\*/)",
    re.DOTALL,
)


def discover_modules():
    """扫描已入库与待确认模块目录，返回 {module_id: Path}"""
    found = {}
    for d in SEARCH_DIRS:
        if not d.exists():
            continue
        for f in sorted(d.glob("*.html")):
            if f.name == "index.html":
                continue
            mod_id = f.name.split("_")[0]
            if mod_id not in found:
                found[mod_id] = f
    return found


def extract_default_params(html_text: str):
    m = PARAMS_PATTERN.search(html_text)
    if not m:
        return None
    raw = m.group(2).strip()
    return json.loads(raw)


def rewrite_relative_paths(html_text: str, src_dir: Path, out_dir: Path) -> str:
    """将模板中所有相对 href/src/url(...) 路径按输出文件位置自动重算，避免跨目录丢字体或丢图。"""
    def resolve_rel(rel_path: str) -> str:
        if not rel_path or rel_path.startswith(("http://", "https://", "data:", "#", "/", "blob:")):
            return rel_path
        abs_target = (src_dir / rel_path).resolve()
        new_rel = os.path.relpath(abs_target, out_dir.resolve())
        return new_rel.replace("\\", "/")

    # 1. HTML href="..." / src="..."
    def repl_attr(match):
        attr, quote, val = match.group(1), match.group(2), match.group(3)
        return f"{attr}={quote}{resolve_rel(val)}{quote}"

    html_text = re.sub(r'\b(href|src)=(["\'])([^"\']+)\2', repl_attr, html_text)

    # 2. CSS url("...") / url('...')
    def repl_css_url(match):
        quote, val = match.group(1), match.group(2)
        return f"url({quote}{resolve_rel(val)}{quote})"

    html_text = re.sub(r'url\((["\'])([^"\']+)\1\)', repl_css_url, html_text)

    # 3. JS 字符串里引用的相对 assets/ 或 ../../../../ 路径
    def repl_js_path(match):
        quote, val = match.group(1), match.group(2)
        return f"{quote}{resolve_rel(val)}{quote}"

    html_text = re.sub(
        r'(["\'])((?:\.\./|assets/)[^"\']+\.(?:jpg|jpeg|png|webp|mp4|ttf|otf|woff2?))\1',
        repl_js_path,
        html_text,
    )
    return html_text


def render_single(mod_id: str, override_params: dict, out_path: Path, theme_name: str = None):
    modules = discover_modules()
    if mod_id not in modules:
        raise SystemExit(f"[错误] 未找到模块 '{mod_id}'，可用模块：{', '.join(modules.keys())}")

    tpl_path = modules[mod_id]
    html = tpl_path.read_text(encoding="utf-8")

    defaults = extract_default_params(html)
    if defaults is None:
        raise SystemExit(f"[错误] 模板 {tpl_path.name} 缺少 /*__PARAMS_START__*/ 注入锚点")

    merged = dict(defaults)
    if theme_name:
        if theme_name not in THEMES:
            raise SystemExit(f"[错误] 未知主题 '{theme_name}'，可选：{', '.join(THEMES.keys())}")
        merged.update(THEMES[theme_name])
    merged.update(override_params or {})

    injected_json = json.dumps(merged, ensure_ascii=False, indent=2)
    html = PARAMS_PATTERN.sub(
        lambda m: f"{m.group(1)}\n{injected_json}\n  {m.group(3)}",
        html,
        count=1,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    html = rewrite_relative_paths(html, tpl_path.parent, out_path.parent)
    out_path.write_text(html, encoding="utf-8")
    print(f"[OK] {mod_id} -> {out_path}")


def main():
    parser = argparse.ArgumentParser(description="小Lin说动效库 JSON 参数一键生成独立镜头 HTML")
    parser.add_argument("--list", action="store_true", help="列出所有可用动效模块及默认参数表")
    parser.add_argument("--module", help="模块编号，例如 M-B4 / M-C1 / M-A1 / M-E2")
    parser.add_argument("--params", default="{}", help="JSON 字符串或 .json 文件路径")
    parser.add_argument("--theme", choices=list(THEMES.keys()), help="可选单集配色主题")
    parser.add_argument("--out", help="输出 HTML 路径")
    parser.add_argument("--batch", help="批量分镜 JSON 文件路径，格式为 [{module, theme?, params, out}, ...]")
    args = parser.parse_args()

    if args.list:
        modules = discover_modules()
        summary = {}
        for mid, p in modules.items():
            summary[mid] = {
                "file": str(p.relative_to(BASE_DIR)),
                "params": extract_default_params(p.read_text(encoding="utf-8")),
            }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return

    if args.batch:
        batch_file = Path(args.batch)
        jobs = json.loads(batch_file.read_text(encoding="utf-8"))
        for job in jobs:
            out_p = Path(job["out"])
            if not out_p.is_absolute():
                out_p = batch_file.parent / out_p
            render_single(job["module"], job.get("params", {}), out_p, job.get("theme"))
        return

    if not args.module or not args.out:
        parser.print_help()
        sys.exit(1)

    p_arg = args.params.strip()
    if p_arg.endswith(".json") and Path(p_arg).exists():
        override = json.loads(Path(p_arg).read_text(encoding="utf-8"))
    else:
        override = json.loads(p_arg)

    render_single(args.module, override, Path(args.out), args.theme)


if __name__ == "__main__":
    main()

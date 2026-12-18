#!/usr/bin/env python3
"""
剪辑风格库工作台本地服务（零第三方依赖，支持 Python 3.10+ / 3.14）
功能：
  1. 静态文件服务（含 HTTP Range 206 支持，流畅拖拽预览 MP4）
  2. 上传参考帧 / 动效切片（自动生成封面图） / 动效模块 HTML
  3. 单条与批量删除 → 安全移入「风格库/_回收站/」，支持一键还原
  4. 在线编辑卡片标题、分组、标签、来源与备注
  5. 自动同步更新 工作台数据.json 及各风格的 清单.json / 动效清单.json
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import mimetypes
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

DATA_LOCK = threading.Lock()
ROOT_DIR: Path = Path(__file__).resolve().parent.parent
STYLE_DIR: Path = Path(__file__).resolve().parent
DATA_FILE: Path = STYLE_DIR / "工作台数据.json"
TRASH_DIR: Path = STYLE_DIR / "_回收站"

ALLOWED_EXTS = {
    "frame": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"},
    "clip": {".mp4", ".mov", ".webm", ".m4v"},
    "module": {".html", ".htm"},
    "poster": {".jpg", ".jpeg", ".png", ".webp"},
    "sfx": {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".webm"},
}


def today_str() -> str:
    return dt.date.today().isoformat()


def now_stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def sanitize_name(name: str) -> str:
    name = name.strip()
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", name)
    name = re.sub(r"\s+", " ", name)
    name = name.strip(" .")
    return name or "untitled"


def ensure_inside(base: Path, target: Path) -> Path:
    resolved_base = base.resolve()
    resolved_target = target.resolve()
    if resolved_target != resolved_base and not resolved_target.is_relative_to(resolved_base):
        raise ValueError("非法路径越界")
    return resolved_target


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_hub_data() -> dict[str, Any]:
    return read_json(DATA_FILE)


def save_hub_data(data: dict[str, Any]) -> None:
    data["updatedAt"] = today_str()
    write_json_atomic(DATA_FILE, data)


def unique_path(dest_dir: Path, filename: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem = Path(filename).stem
    ext = Path(filename).suffix
    i = 2
    while True:
        candidate = dest_dir / f"{stem}_{i}{ext}"
        if not candidate.exists():
            return candidate
        i += 1


def generate_video_poster(video_path: Path) -> Path | None:
    """使用 macOS 内置 qlmanage + sips 为视频生成 JPG 封面，无外部依赖。"""
    poster_path = video_path.with_suffix(".jpg")
    if poster_path.exists():
        return poster_path

    # 优先尝试 ffmpeg（如果系统恰好装了）
    ffmpeg = shutil.which("ffmpeg") or (
        "/opt/homebrew/bin/ffmpeg" if Path("/opt/homebrew/bin/ffmpeg").is_file() else None
    )
    if ffmpeg:
        try:
            subprocess.run(
                [ffmpeg, "-y", "-ss", "00:00:00.5", "-i", str(video_path), "-vframes", "1", "-q:v", "3", str(poster_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
            if poster_path.is_file() and poster_path.stat().st_size > 0:
                return poster_path
        except Exception:
            pass

    # macOS 原生 qlmanage + sips 方案
    qlmanage = shutil.which("qlmanage")
    sips = shutil.which("sips")
    if qlmanage:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                subprocess.run(
                    [qlmanage, "-t", "-s", "1080", "-o", tmpdir, str(video_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=False,
                )
                pngs = list(Path(tmpdir).glob("*.png"))
                if pngs:
                    if sips:
                        subprocess.run(
                            [sips, "-s", "format", "jpeg", "-s", "formatOptions", "85", str(pngs[0]), "--out", str(poster_path)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=10,
                            check=False,
                        )
                    else:
                        shutil.copy2(pngs[0], poster_path.with_suffix(".png"))
                        return poster_path.with_suffix(".png")
                    if poster_path.is_file() and poster_path.stat().st_size > 0:
                        return poster_path
        except Exception:
            pass
    return None


def sync_style_manifests(style_cfg: dict[str, Any]) -> None:
    """将工作台数据变更同步回各风格目录下的 清单.json 与 动效清单.json。"""
    sdir = STYLE_DIR / style_cfg["dir"]
    manifest_path = sdir / "清单.json"
    motion_path = sdir / "动效库" / "动效清单.json"

    frames = style_cfg.get("frames", [])
    clips = style_cfg.get("clips", [])
    modules = style_cfg.get("modules", [])

    active_frame_rels = {f"原片参考帧/{f['file']}" for f in frames}

    if manifest_path.is_file():
        try:
            m = read_json(manifest_path)
            m["updatedAt"] = today_str()
            m["approvedReferenceFramesCount"] = len(frames)
            m["approvedModulesCount"] = len(modules)
            if "approvedClipsCount" in m:
                m["approvedClipsCount"] = len(clips)

            # 清理已删除参考帧，并按分组补录新增参考帧（小Lin说结构）
            if isinstance(m.get("skins"), list):
                skin_map = {s.get("id"): s for s in m["skins"] if isinstance(s, dict)}
                for s in m["skins"]:
                    if isinstance(s.get("originalReferenceFrames"), list):
                        s["originalReferenceFrames"] = [
                            p for p in s["originalReferenceFrames"] if p in active_frame_rels
                        ]
                comp_map = {}
                if isinstance(m.get("components"), list):
                    for c in m["components"]:
                        if isinstance(c.get("originalReferenceFrames"), list):
                            c["originalReferenceFrames"] = [
                                p for p in c["originalReferenceFrames"] if p in active_frame_rels
                            ]
                        cid = c.get("id", "")
                        if cid.startswith("A"):
                            comp_map["A"] = c
                        elif cid.startswith("C"):
                            comp_map["C"] = c
                        elif cid.startswith("D"):
                            comp_map["D"] = c

                for f in frames:
                    rel = f"原片参考帧/{f['file']}"
                    grp = f.get("g", "")
                    if grp in skin_map:
                        arr = skin_map[grp].setdefault("originalReferenceFrames", [])
                        if rel not in arr:
                            arr.append(rel)
                    elif grp in comp_map:
                        arr = comp_map[grp].setdefault("originalReferenceFrames", [])
                        if rel not in arr:
                            arr.append(rel)

            # 温义飞 openingArchetypes 同步移除已删帧
            if isinstance(m.get("openingArchetypes"), list):
                for arch in m["openingArchetypes"]:
                    if isinstance(arch.get("frames"), list):
                        arch["frames"] = [p for p in arch["frames"] if p in active_frame_rels]

            write_json_atomic(manifest_path, m)
        except Exception as exc:
            print(f"[warn] sync manifest failed ({manifest_path}): {exc}", file=sys.stderr)

    if motion_path.is_file():
        try:
            mm = read_json(motion_path)
            mm["updatedAt"] = today_str()
            mm["approvedModulesCount"] = len(modules)
            mm["approvedClipsCount"] = len(clips)

            # 同步 approvedModules
            if isinstance(mm.get("approvedModules"), list):
                old_by_id = {x.get("id"): x for x in mm["approvedModules"] if isinstance(x, dict)}
                new_mods = []
                prefix = f"{style_cfg['dir']}/动效库/"
                for mod in modules:
                    rel_file = mod["file"]
                    if rel_file.startswith(prefix):
                        rel_file = rel_file[len(prefix):]
                    entry = dict(old_by_id.get(mod["id"], {}))
                    entry.update(
                        {
                            "id": mod["id"],
                            "tag": mod.get("tag", ""),
                            "name": mod.get("name", ""),
                            "file": rel_file,
                            "status": entry.get("status", "已入库"),
                        }
                    )
                    new_mods.append(entry)
                mm["approvedModules"] = new_mods

            # 同步 approvedClips（如果存在该字段）
            if isinstance(mm.get("approvedClips"), list):
                old_by_id = {x.get("id"): x for x in mm["approvedClips"] if isinstance(x, dict)}
                new_clips = []
                for c in clips:
                    entry = dict(old_by_id.get(c["id"], {}))
                    vfile = c["file"] if "." in c["file"] else f"{c['file']}.mp4"
                    pfile = c.get("poster") or (f"{c['file']}.jpg" if "." not in c["file"] else "")
                    entry.update(
                        {
                            "id": c["id"],
                            "tag": c.get("tag", ""),
                            "name": c.get("name", ""),
                            "source": c.get("src", ""),
                            "file": f"原片动效切片/{vfile}",
                            "breakdown": c.get("note", ""),
                        }
                    )
                    if pfile:
                        entry["poster"] = f"原片动效切片/{pfile}"
                    new_clips.append(entry)
                mm["approvedClips"] = new_clips

            write_json_atomic(motion_path, mm)
        except Exception as exc:
            print(f"[warn] sync motion manifest failed ({motion_path}): {exc}", file=sys.stderr)


def suggest_next_sfx_id(sfx_cfg: dict[str, Any]) -> str:
    nums = [int(m.group(1)) for it in sfx_cfg.get("items", []) if (m := re.search(r"(\d+)", str(it.get("id", ""))))]
    nxt = (max(nums) + 1) if nums else 1
    return f"SFX{nxt:02d}"


def sync_sfx_manifest(sfx_cfg: dict[str, Any]) -> None:
    manifest_path = STYLE_DIR / sfx_cfg.get("base", "音效库/") / "音效清单.json"
    try:
        m = read_json(manifest_path) if manifest_path.is_file() else {"name": "全局共享音效库", "version": "1.0"}
        m["updatedAt"] = today_str()
        m["count"] = len(sfx_cfg.get("items", []))
        m["items"] = sfx_cfg.get("items", [])
        write_json_atomic(manifest_path, m)
    except Exception as exc:
        print(f"[warn] sync sfx manifest failed ({manifest_path}): {exc}", file=sys.stderr)


def suggest_next_id(style_cfg: dict[str, Any], kind: str) -> str:
    if kind == "frame":
        nums = [int(m.group(1)) for it in style_cfg.get("frames", []) if (m := re.search(r"(\d+)", str(it.get("id", ""))))]
        nxt = (max(nums) + 1) if nums else 1
        return f"{nxt:02d}"
    if kind == "clip":
        prefix = "W" if style_cfg["key"] == "wenyifei" else "M"
        nums = [int(m.group(1)) for it in style_cfg.get("clips", []) if (m := re.search(r"(\d+)", str(it.get("id", ""))))]
        nxt = (max(nums) + 1) if nums else 1
        return f"{prefix}{nxt:02d}"
    # module
    prefix = "W-M" if style_cfg["key"] == "wenyifei" else "M-U"
    existing = {str(it.get("id", "")) for it in style_cfg.get("modules", [])}
    i = 1
    while f"{prefix}{i}" in existing:
        i += 1
    return f"{prefix}{i}"


def list_trash_entries() -> list[dict[str, Any]]:
    if not TRASH_DIR.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for entry_dir in sorted(TRASH_DIR.iterdir(), reverse=True):
        if not entry_dir.is_dir():
            continue
        meta_path = entry_dir / "meta.json"
        if not meta_path.is_file():
            continue
        try:
            meta = read_json(meta_path)
            meta["trashId"] = entry_dir.name
            # 附加可预览的相对 URL（相对 风格库/）
            preview_url = ""
            preview_type = "none"
            for f in meta.get("files", []):
                tname = f.get("trashName", "")
                ext = Path(tname).suffix.lower()
                if ext in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
                    preview_url = f"_回收站/{entry_dir.name}/{tname}"
                    preview_type = "image"
                    break
            if not preview_url:
                for f in meta.get("files", []):
                    tname = f.get("trashName", "")
                    ext = Path(tname).suffix.lower()
                    if ext in {".mp4", ".mov", ".webm"}:
                        preview_url = f"_回收站/{entry_dir.name}/{tname}"
                        preview_type = "video"
                        break
                    if ext in {".html", ".htm"}:
                        preview_url = f"_回收站/{entry_dir.name}/{tname}"
                        preview_type = "html"
                        break
                    if ext in {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}:
                        preview_url = f"_回收站/{entry_dir.name}/{tname}"
                        preview_type = "audio"
                        break
            meta["previewUrl"] = preview_url
            meta["previewType"] = preview_type
            items.append(meta)
        except Exception:
            continue
    return items


class StyleHubHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT_DIR), **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        # 简洁日志
        sys.stdout.write(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {self.command} {self.path} -> {fmt % args}\n")
        sys.stdout.flush()

    def send_json(self, payload: Any, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    # -------------------- API ROUTES --------------------

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/api/health":
            self.send_json({"ok": True, "mode": "style-hub-api", "version": "1.0", "trashDir": str(TRASH_DIR)})
            return
        if parsed.path == "/api/data":
            with DATA_LOCK:
                data = load_hub_data()
                trash = list_trash_entries()
            self.send_json({"ok": True, "data": data, "trashCount": len(trash)})
            return
        if parsed.path == "/api/trash":
            with DATA_LOCK:
                trash = list_trash_entries()
            self.send_json({"ok": True, "items": trash})
            return

        # 支持 HTTP Range 的静态文件传输（确保 MP4 拖拽/慢放流畅）
        self.serve_static_with_range()

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        try:
            if parsed.path == "/api/upload":
                self.handle_upload()
            elif parsed.path == "/api/upload-poster":
                self.handle_upload_poster()
            elif parsed.path == "/api/delete":
                self.handle_delete()
            elif parsed.path == "/api/update":
                self.handle_update()
            elif parsed.path == "/api/trash/restore":
                self.handle_trash_restore()
            else:
                self.send_json({"ok": False, "error": f"未知接口: {parsed.path}"}, status=404)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, status=400)

    def handle_upload(self) -> None:
        meta_b64 = self.headers.get("X-Upload-Meta", "")
        if not meta_b64:
            raise ValueError("缺少上传元数据 X-Upload-Meta")
        meta = json.loads(base64.b64decode(meta_b64).decode("utf-8"))

        style_key = str(meta.get("style", "")).strip()
        kind = str(meta.get("kind", "")).strip()
        orig_name = str(meta.get("filename", "")).strip()
        if kind not in ("frame", "clip", "module", "sfx"):
            raise ValueError("kind 必须是 frame、clip、module 或 sfx")

        ext = Path(orig_name).suffix.lower()
        if ext not in ALLOWED_EXTS[kind]:
            raise ValueError(f"不支持的文件格式 {ext or '(无后缀)'}，允许: {', '.join(sorted(ALLOWED_EXTS[kind]))}")

        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            raise ValueError("上传文件为空")

        with DATA_LOCK:
            data = load_hub_data()
            if kind == "sfx":
                sfx_cfg = data.setdefault("sfx", {"base": "音效库/", "filters": [], "hints": {}, "items": []})
                raw_id = str(meta.get("id", "")).strip()
                if not raw_id:
                    item_id = suggest_next_sfx_id(sfx_cfg)
                else:
                    item_id = sanitize_name(raw_id)
                    existing_ids = {str(x.get("id", "")) for x in sfx_cfg["items"]}
                    if item_id in existing_ids:
                        n = 2
                        while f"{item_id}-{n}" in existing_ids:
                            n += 1
                        item_id = f"{item_id}-{n}"

                title = str(meta.get("title") or meta.get("name") or Path(orig_name).stem).strip()
                group = str(meta.get("g", "")).strip() or "滑入转场"
                tag = str(meta.get("tag", "")).strip() or group
                src = str(meta.get("src", "")).strip() or f"音效上传 · {today_str()}"
                note = str(meta.get("note", "")).strip() or "全局共享音效"

                target_dir = ensure_inside(STYLE_DIR, STYLE_DIR / sfx_cfg.get("base", "音效库/"))
                safe_stem = sanitize_name(Path(orig_name).stem)
                final_filename = f"{safe_stem}{ext}" if safe_stem.startswith(item_id) else f"{item_id}_{safe_stem}{ext}"
                dest_path = ensure_inside(STYLE_DIR, unique_path(target_dir, final_filename))

                remaining = length
                with open(dest_path, "wb") as fp:
                    while remaining > 0:
                        chunk = self.rfile.read(min(remaining, 1024 * 256))
                        if not chunk:
                            break
                        fp.write(chunk)
                        remaining -= len(chunk)

                new_item = {
                    "id": item_id,
                    "g": group,
                    "tag": tag,
                    "name": title,
                    "file": dest_path.name,
                    "src": src,
                    "note": note,
                }
                sfx_cfg["items"].append(new_item)
                if not any(g[0] == group for g in sfx_cfg["filters"]):
                    sfx_cfg["filters"].append([group, group])
                save_hub_data(data)
                sync_sfx_manifest(sfx_cfg)
                self.send_json({"ok": True, "item": new_item, "savedTo": str(dest_path.relative_to(ROOT_DIR))})
                return

            if style_key not in data["styles"]:
                raise ValueError(f"未知风格: {style_key}")
            scfg = data["styles"][style_key]

            raw_id = str(meta.get("id", "")).strip()
            if not raw_id:
                item_id = suggest_next_id(scfg, kind)
            else:
                item_id = sanitize_name(raw_id)
                # 保证同类别内 ID 唯一
                list_key = {"frame": "frames", "clip": "clips", "module": "modules"}[kind]
                existing_ids = {str(x.get("id", "")) for x in scfg[list_key]}
                if item_id in existing_ids:
                    n = 2
                    while f"{item_id}-{n}" in existing_ids:
                        n += 1
                    item_id = f"{item_id}-{n}"

            title = str(meta.get("title") or meta.get("name") or Path(orig_name).stem).strip()
            group = str(meta.get("g", "")).strip() or "自定义"
            tag = str(meta.get("tag", "")).strip() or group
            src = str(meta.get("src", "")).strip() or f"手动上传 · {today_str()}"
            note = str(meta.get("note", "")).strip() or "用户通过风格库工作台上传入库"
            preview = str(meta.get("preview", "")).strip()

            base_rel = {
                "frame": scfg["frameBase"],
                "clip": scfg["clipBase"],
                "module": scfg["moduleBase"],
            }[kind]
            target_dir = ensure_inside(STYLE_DIR, STYLE_DIR / base_rel)

            safe_stem = sanitize_name(Path(orig_name).stem)
            if not safe_stem.startswith(item_id):
                final_filename = f"{item_id}_{safe_stem}{ext}"
            else:
                final_filename = f"{safe_stem}{ext}"
            dest_path = ensure_inside(STYLE_DIR, unique_path(target_dir, final_filename))

            # 流式写入文件，避免大视频占满内存
            remaining = length
            with open(dest_path, "wb") as fp:
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 1024 * 256))
                    if not chunk:
                        break
                    fp.write(chunk)
                    remaining -= len(chunk)

            if kind == "frame":
                new_item = {
                    "id": item_id,
                    "g": group,
                    "tag": tag,
                    "title": title,
                    "src": src,
                    "file": dest_path.name,
                    "note": note,
                }
                scfg["frames"].append(new_item)
                if not any(g[0] == group for g in scfg["fFilters"]):
                    scfg["fFilters"].append([group, group])

            elif kind == "clip":
                poster_path = generate_video_poster(dest_path)
                new_item = {
                    "id": item_id,
                    "g": group,
                    "tag": tag,
                    "name": title,
                    "src": src,
                    "file": dest_path.name,
                    "poster": poster_path.name if poster_path else "",
                    "note": note,
                }
                scfg["clips"].append(new_item)
                if not any(g[0] == group for g in scfg["mFilters"]):
                    scfg["mFilters"].append([group, group])

            else:  # module
                rel_from_style = dest_path.relative_to(STYLE_DIR).as_posix()
                new_item = {
                    "id": item_id,
                    "tag": tag,
                    "name": title,
                    "file": rel_from_style,
                    "preview": preview,
                    "src": src,
                    "note": note,
                }
                raw_mod_g = str(meta.get("g", "")).strip()
                if raw_mod_g:
                    new_item["g"] = raw_mod_g
                    if not any(g[0] == raw_mod_g for g in scfg["mFilters"]):
                        scfg["mFilters"].append([raw_mod_g, raw_mod_g])
                scfg["modules"].append(new_item)

            save_hub_data(data)
            sync_style_manifests(scfg)

        self.send_json({"ok": True, "item": new_item, "savedTo": str(dest_path.relative_to(ROOT_DIR))})

    def handle_upload_poster(self) -> None:
        meta_b64 = self.headers.get("X-Upload-Meta", "")
        if not meta_b64:
            raise ValueError("缺少元数据")
        meta = json.loads(base64.b64decode(meta_b64).decode("utf-8"))
        style_key = str(meta.get("style", "")).strip()
        clip_id = str(meta.get("id", "")).strip()
        orig_name = str(meta.get("filename", "")).strip()
        ext = Path(orig_name).suffix.lower()
        if ext not in ALLOWED_EXTS["poster"]:
            raise ValueError(f"不支持的封面格式: {ext}")

        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            raise ValueError("封面文件为空")

        with DATA_LOCK:
            data = load_hub_data()
            scfg = data["styles"][style_key]
            target_clip = next((c for c in scfg["clips"] if str(c["id"]) == clip_id), None)
            if not target_clip:
                raise ValueError(f"找不到动效切片 {clip_id}")

            clip_dir = ensure_inside(STYLE_DIR, STYLE_DIR / scfg["clipBase"])
            stem = Path(target_clip["file"]).stem
            poster_path = ensure_inside(STYLE_DIR, clip_dir / f"{stem}{ext}")
            remaining = length
            with open(poster_path, "wb") as fp:
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 1024 * 256))
                    if not chunk:
                        break
                    fp.write(chunk)
                    remaining -= len(chunk)

            target_clip["poster"] = poster_path.name
            save_hub_data(data)
            sync_style_manifests(scfg)

        self.send_json({"ok": True, "poster": poster_path.name})

    def handle_delete(self) -> None:
        body = self.read_json_body()
        style_key = str(body.get("style", "")).strip()
        kind = str(body.get("kind", "")).strip()
        ids = body.get("ids") or ([body["id"]] if body.get("id") else [])
        if kind not in ("frame", "clip", "module", "sfx") or not ids:
            raise ValueError("请指定要删除的条目")

        ids_set = {str(i) for i in ids}
        moved_records: list[dict[str, Any]] = []

        with DATA_LOCK:
            data = load_hub_data()
            if kind == "sfx":
                sfx_cfg = data.get("sfx") or {"base": "音效库/", "items": []}
                remaining_items = []
                for item in sfx_cfg.get("items", []):
                    if str(item.get("id")) not in ids_set:
                        remaining_items.append(item)
                        continue
                    TRASH_DIR.mkdir(parents=True, exist_ok=True)
                    folder_base = f"{now_stamp()}_global_sfx_{sanitize_name(str(item.get('id')))}"
                    trash_entry_dir = TRASH_DIR / folder_base
                    idx = 2
                    while trash_entry_dir.exists():
                        trash_entry_dir = TRASH_DIR / f"{folder_base}_{idx}"
                        idx += 1
                    trash_entry_dir.mkdir(parents=True, exist_ok=True)

                    moved_files_meta = []
                    fpath = STYLE_DIR / sfx_cfg.get("base", "音效库/") / item["file"]
                    try:
                        safe_src = ensure_inside(STYLE_DIR, fpath)
                        if safe_src.is_file():
                            dest_in_trash = trash_entry_dir / safe_src.name
                            shutil.move(str(safe_src), str(dest_in_trash))
                            moved_files_meta.append({
                                "relPath": safe_src.relative_to(STYLE_DIR).as_posix(),
                                "trashName": dest_in_trash.name,
                            })
                    except ValueError:
                        pass

                    meta_record = {
                        "trashId": trash_entry_dir.name,
                        "deletedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "style": "global",
                        "styleName": "全局音效库",
                        "kind": "sfx",
                        "item": item,
                        "files": moved_files_meta,
                    }
                    write_json_atomic(trash_entry_dir / "meta.json", meta_record)
                    moved_records.append(meta_record)

                if not moved_records:
                    raise ValueError("未找到对应的音效条目")
                sfx_cfg["items"] = remaining_items
                save_hub_data(data)
                sync_sfx_manifest(sfx_cfg)
                self.send_json({"ok": True, "deletedCount": len(moved_records), "trash": moved_records})
                return

            list_key = {"frame": "frames", "clip": "clips", "module": "modules"}[kind]
            if style_key not in data["styles"]:
                raise ValueError(f"未知风格: {style_key}")
            scfg = data["styles"][style_key]
            remaining_items = []

            for item in scfg[list_key]:
                if str(item.get("id")) not in ids_set:
                    remaining_items.append(item)
                    continue

                # 构造回收站子目录
                TRASH_DIR.mkdir(parents=True, exist_ok=True)
                folder_base = f"{now_stamp()}_{style_key}_{kind}_{sanitize_name(str(item.get('id')))}"
                trash_entry_dir = TRASH_DIR / folder_base
                idx = 2
                while trash_entry_dir.exists():
                    trash_entry_dir = TRASH_DIR / f"{folder_base}_{idx}"
                    idx += 1
                trash_entry_dir.mkdir(parents=True, exist_ok=True)

                files_to_move: list[Path] = []
                if kind == "frame":
                    files_to_move.append(STYLE_DIR / scfg["frameBase"] / item["file"])
                elif kind == "clip":
                    vname = item["file"] if "." in item["file"] else f"{item['file']}.mp4"
                    files_to_move.append(STYLE_DIR / scfg["clipBase"] / vname)
                    pname = item.get("poster") or (f"{item['file']}.jpg" if "." not in item["file"] else "")
                    if pname:
                        files_to_move.append(STYLE_DIR / scfg["clipBase"] / pname)
                else:  # module
                    files_to_move.append(STYLE_DIR / item["file"])

                moved_files_meta = []
                for fpath in files_to_move:
                    try:
                        safe_src = ensure_inside(STYLE_DIR, fpath)
                    except ValueError:
                        continue
                    if safe_src.is_file():
                        dest_in_trash = trash_entry_dir / safe_src.name
                        shutil.move(str(safe_src), str(dest_in_trash))
                        moved_files_meta.append(
                            {
                                "relPath": safe_src.relative_to(STYLE_DIR).as_posix(),
                                "trashName": dest_in_trash.name,
                            }
                        )

                meta_record = {
                    "trashId": trash_entry_dir.name,
                    "deletedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "style": style_key,
                    "styleName": scfg["name"],
                    "kind": kind,
                    "item": item,
                    "files": moved_files_meta,
                }
                write_json_atomic(trash_entry_dir / "meta.json", meta_record)
                moved_records.append(meta_record)

            if not moved_records:
                raise ValueError("未找到对应的条目")

            scfg[list_key] = remaining_items
            save_hub_data(data)
            sync_style_manifests(scfg)

        self.send_json({"ok": True, "deletedCount": len(moved_records), "trash": moved_records})

    def handle_update(self) -> None:
        body = self.read_json_body()
        style_key = str(body.get("style", "")).strip()
        kind = str(body.get("kind", "")).strip()
        item_id = str(body.get("id", "")).strip()
        patch = body.get("patch") or {}
        if kind not in ("frame", "clip", "module", "sfx"):
            raise ValueError("无效的类别")

        with DATA_LOCK:
            data = load_hub_data()
            if kind == "sfx":
                sfx_cfg = data.get("sfx") or {"base": "音效库/", "filters": [], "items": []}
                target = next((x for x in sfx_cfg.get("items", []) if str(x.get("id")) == item_id), None)
                if not target:
                    raise ValueError(f"找不到音效条目 {item_id}")
                for k, v in patch.items():
                    if k in {"name", "g", "tag", "src", "note"} and isinstance(v, str):
                        target[k] = v.strip()
                if target.get("g") and not any(g[0] == target["g"] for g in sfx_cfg.get("filters", [])):
                    sfx_cfg["filters"].append([target["g"], target["g"]])
                save_hub_data(data)
                sync_sfx_manifest(sfx_cfg)
                self.send_json({"ok": True, "item": target})
                return

            list_key = {"frame": "frames", "clip": "clips", "module": "modules"}[kind]
            scfg = data["styles"][style_key]
            target = next((x for x in scfg[list_key] if str(x.get("id")) == item_id), None)
            if not target:
                raise ValueError(f"找不到条目 {item_id}")

            allowed_fields = {
                "frame": {"title", "g", "tag", "src", "note"},
                "clip": {"name", "g", "tag", "src", "note"},
                "module": {"name", "g", "tag", "src", "note", "preview"},
            }[kind]

            for k, v in patch.items():
                if k in allowed_fields and isinstance(v, str):
                    target[k] = v.strip()

            if kind == "frame" and target.get("g"):
                if not any(g[0] == target["g"] for g in scfg["fFilters"]):
                    scfg["fFilters"].append([target["g"], target["g"]])
            if kind in ("clip", "module") and target.get("g"):
                if not any(g[0] == target["g"] for g in scfg["mFilters"]):
                    scfg["mFilters"].append([target["g"], target["g"]])

            save_hub_data(data)
            sync_style_manifests(scfg)

        self.send_json({"ok": True, "item": target})

    def handle_trash_restore(self) -> None:
        body = self.read_json_body()
        trash_ids = body.get("trashIds") or ([body["trashId"]] if body.get("trashId") else [])
        if not trash_ids:
            raise ValueError("请指定要还原的回收站条目")

        restored: list[str] = []
        with DATA_LOCK:
            data = load_hub_data()
            touched_styles = set()
            touched_sfx = False

            for tid in trash_ids:
                tdir = ensure_inside(TRASH_DIR, TRASH_DIR / str(tid))
                meta_path = tdir / "meta.json"
                if not meta_path.is_file():
                    continue
                meta = read_json(meta_path)
                style_key = meta["style"]
                kind = meta["kind"]
                item = dict(meta["item"])

                if kind == "sfx":
                    sfx_cfg = data.setdefault("sfx", {"base": "音效库/", "filters": [], "hints": {}, "items": []})
                    for f in meta.get("files", []):
                        src_in_trash = ensure_inside(TRASH_DIR, tdir / f["trashName"])
                        orig_dest = ensure_inside(STYLE_DIR, STYLE_DIR / f["relPath"])
                        if src_in_trash.is_file():
                            orig_dest.parent.mkdir(parents=True, exist_ok=True)
                            actual_dest = orig_dest if not orig_dest.exists() else unique_path(orig_dest.parent, orig_dest.name)
                            shutil.move(str(src_in_trash), str(actual_dest))
                            if actual_dest.name != orig_dest.name:
                                item["file"] = actual_dest.name
                    existing_ids = {str(x.get("id")) for x in sfx_cfg["items"]}
                    if str(item.get("id")) in existing_ids:
                        n = 2
                        base_id = str(item.get("id"))
                        while f"{base_id}_r{n}" in existing_ids:
                            n += 1
                        item["id"] = f"{base_id}_r{n}"
                    sfx_cfg["items"].append(item)
                    if item.get("g") and not any(g[0] == item["g"] for g in sfx_cfg["filters"]):
                        sfx_cfg["filters"].append([item["g"], item["g"]])
                    shutil.rmtree(tdir, ignore_errors=True)
                    touched_sfx = True
                    restored.append(str(tid))
                    continue

                if style_key not in data["styles"]:
                    raise ValueError(f"风格 {style_key} 不存在，无法还原")
                scfg = data["styles"][style_key]

                for f in meta.get("files", []):
                    src_in_trash = ensure_inside(TRASH_DIR, tdir / f["trashName"])
                    orig_dest = ensure_inside(STYLE_DIR, STYLE_DIR / f["relPath"])
                    if src_in_trash.is_file():
                        orig_dest.parent.mkdir(parents=True, exist_ok=True)
                        actual_dest = orig_dest if not orig_dest.exists() else unique_path(orig_dest.parent, orig_dest.name)
                        shutil.move(str(src_in_trash), str(actual_dest))
                        # 如果还原时重名改名了，同步更新 item.file / poster
                        if actual_dest.name != orig_dest.name:
                            if kind == "frame":
                                item["file"] = actual_dest.name
                            elif kind == "module":
                                item["file"] = actual_dest.relative_to(STYLE_DIR).as_posix()
                            elif kind == "clip":
                                if actual_dest.suffix.lower() in ALLOWED_EXTS["clip"]:
                                    item["file"] = actual_dest.name
                                elif actual_dest.suffix.lower() in ALLOWED_EXTS["poster"]:
                                    item["poster"] = actual_dest.name

                list_key = {"frame": "frames", "clip": "clips", "module": "modules"}[kind]
                existing_ids = {str(x.get("id")) for x in scfg[list_key]}
                if str(item.get("id")) in existing_ids:
                    n = 2
                    base_id = str(item.get("id"))
                    while f"{base_id}_r{n}" in existing_ids:
                        n += 1
                    item["id"] = f"{base_id}_r{n}"

                scfg[list_key].append(item)
                if kind == "frame" and item.get("g") and not any(g[0] == item["g"] for g in scfg["fFilters"]):
                    scfg["fFilters"].append([item["g"], item["g"]])
                if kind == "clip" and item.get("g") and not any(g[0] == item["g"] for g in scfg["mFilters"]):
                    scfg["mFilters"].append([item["g"], item["g"]])

                shutil.rmtree(tdir, ignore_errors=True)
                touched_styles.add(style_key)
                restored.append(str(tid))

            if touched_styles or touched_sfx:
                save_hub_data(data)
                for sk in touched_styles:
                    sync_style_manifests(data["styles"][sk])
                if touched_sfx:
                    sync_sfx_manifest(data.get("sfx", {}))

        self.send_json({"ok": True, "restoredCount": len(restored), "restored": restored})

    # -------------------- RANGE-AWARE STATIC SERVING --------------------

    def serve_static_with_range(self) -> None:
        path_str = self.translate_path(self.path)
        fpath = Path(path_str)
        if fpath.is_dir():
            for idx_name in ("index.html", "index.htm"):
                idx_file = fpath / idx_name
                if idx_file.is_file():
                    fpath = idx_file
                    break
            else:
                super().do_GET()
                return

        if not fpath.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        file_size = fpath.stat().st_size
        ctype = self.guess_type(str(fpath))
        range_header = self.headers.get("Range")

        start = 0
        end = file_size - 1
        status = HTTPStatus.OK

        if range_header and range_header.startswith("bytes="):
            try:
                spec = range_header[6:].split(",")[0].strip()
                s_str, e_str = spec.split("-", 1)
                if s_str:
                    start = int(s_str)
                    end = int(e_str) if e_str else file_size - 1
                else:
                    suffix_len = int(e_str)
                    start = max(0, file_size - suffix_len)
                    end = file_size - 1
                if start >= file_size or start > end:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return
                end = min(end, file_size - 1)
                status = HTTPStatus.PARTIAL_CONTENT
            except Exception:
                start, end, status = 0, file_size - 1, HTTPStatus.OK

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        if fpath.suffix.lower() in {".html", ".json"}:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()

        try:
            with open(fpath, "rb") as fp:
                fp.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fp.read(min(remaining, 1024 * 256))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main() -> None:
    global ROOT_DIR
    parser = argparse.ArgumentParser(description="剪辑风格库工作台本地服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--root", default=str(ROOT_DIR))
    args = parser.parse_args()

    ROOT_DIR = Path(args.root).resolve()

    server = ThreadingHTTPServer((args.host, args.port), StyleHubHandler)
    print(f"剪辑风格库工作台服务已启动：http://{args.host}:{args.port}/%E9%A3%8E%E6%A0%BC%E5%BA%93/index.html")
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

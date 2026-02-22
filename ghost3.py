#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ghost - v55 (Windows / Ollama)
===========================================================
- 起動時にGUIフォルダ選択 → 選択フォルダ内のファイルをAIリネーム
- ファイルは移動せず、同じフォルダ内でリネームのみ行う
- 監視モード（--watch）を付ければ継続監視も可能
- Vision:    llava:7b
- Reasoning: deepseek-r1:14b
- Naming:    sam860/lfm2.5:1.2b-Q8_0
"""

from __future__ import annotations

import argparse
import io
import logging
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from threading import Thread
from typing import Optional

import ollama
from PIL import Image
from pypdf import PdfReader
from docx import Document
from watchdog.observers.polling import PollingObserver as Observer
from watchdog.events import FileSystemEventHandler

# HEIC対応（入ってなければ無視）
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:
    pass

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 設定
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ALLOWED_EXTS: frozenset[str] = frozenset({
    ".jpg", ".jpeg", ".png", ".webp", ".heic",
    ".pdf", ".txt", ".md", ".json",
    ".docx",
})

IMAGE_EXTS: frozenset[str] = frozenset({
    ".jpg", ".jpeg", ".png", ".webp", ".heic",
})

_RE_UNSAFE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1F]')
_RE_WHITESPACE = re.compile(r"\s+")
_RE_MULTI_UNDERSCORE = re.compile(r"_+")
_RE_THINK_TAG = re.compile(r"<think>.*?</think>", re.DOTALL)


@dataclass
class Config:
    """アプリケーション全体の設定"""
    target_dir: Path = field(default_factory=lambda: Path.home() / "Downloads")
    vision_model: str = "llava:7b"
    reasoning_model: str = "deepseek-r1:14b"
    naming_model: str = "sam860/lfm2.5:1.2b-Q8_0"
    ai_timeout: int = 600
    output_language: str = "Japanese"
    max_content_len: int = 3500
    max_pdf_pages: int = 3
    image_max_size: tuple[int, int] = (1920, 1920)
    file_ready_timeout: int = 30
    watch_mode: bool = False


os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GUIフォルダ選択（起動時に必ず呼ばれる）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def select_folder_gui(title: str, initial_dir: Path) -> Optional[Path]:
    """tkinter のフォルダ選択ダイアログを表示。キャンセル時は None。"""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        folder = filedialog.askdirectory(
            title=title,
            initialdir=str(initial_dir),
        )
        root.destroy()

        if folder:
            return Path(folder)
        return None
    except ImportError:
        log.warning("tkinter が利用できません。--folder 引数でフォルダを指定してください。")
        return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ユーティリティ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def clean_response(text: Optional[str]) -> str:
    """AIレスポンスからノイズを除去し、安全なファイル名を返す。"""
    if not text:
        return ""
    text = _RE_THINK_TAG.sub("", text)
    text = text.replace('"', "").replace("「", "").replace("」", "").strip()
    text = text.splitlines()[0].strip()
    text = _RE_UNSAFE_CHARS.sub("", text)
    text = _RE_WHITESPACE.sub("_", text)
    text = _RE_MULTI_UNDERSCORE.sub("_", text)
    return text.strip("._ ")


def unique_path(dest_dir: Path, filename: str) -> Path:
    """重複しないファイルパスを生成する。"""
    p = dest_dir / filename
    if not p.exists():
        return p
    stem = p.stem
    ext = p.suffix
    i = 1
    while True:
        candidate = dest_dir / f"{stem}_{i}{ext}"
        if not candidate.exists():
            return candidate
        i += 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# テキスト抽出
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def extract_text(filepath: Path, ext: str, cfg: Config) -> str:
    """ファイルからテキストを抽出する。"""
    try:
        if ext == ".pdf":
            reader = PdfReader(str(filepath))
            pages = reader.pages[: cfg.max_pdf_pages]
            return "\n".join(p.extract_text() or "" for p in pages)[: cfg.max_content_len]

        if ext == ".docx":
            doc = Document(str(filepath))
            return "\n".join(p.text for p in doc.paragraphs)[: cfg.max_content_len]

        if ext in (".txt", ".md", ".json"):
            return filepath.read_text(encoding="utf-8", errors="ignore")[: cfg.max_content_len]

    except Exception as e:
        log.warning(f"   ⚠️ テキスト抽出失敗: {e}")

    return ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Ollama 呼び出し
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def call_ollama(
    model: str,
    messages: list[dict],
    timeout: int,
    desc: str = "AI",
) -> Optional[str]:
    """Ollamaモデルを呼び出し、タイムアウト付きで結果を返す。"""
    result_container: list[Optional[str]] = [None]

    def _run() -> None:
        try:
            res = ollama.chat(model=model, messages=messages, keep_alive="10m")
            result_container[0] = res["message"]["content"]
        except Exception as e:
            log.error(f"Ollama Error ({model}): {e}")

    t = Thread(target=_run, daemon=True)
    t.start()

    print(f"   [{desc}] Thinking", end="", flush=True)
    start = time.time()
    while t.is_alive() and (time.time() - start) < timeout:
        t.join(timeout=0.5)
        if t.is_alive():
            print(".", end="", flush=True)

    if t.is_alive():
        print(" Timeout! ❌")
        return None

    print(" Done! ✨")
    return result_container[0]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# リネームハンドラ（移動なし・その場リネームのみ）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class GhostRenameHandler(FileSystemEventHandler):
    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.cfg = cfg
        self.processing: set[Path] = set()
        # リネーム済みファイルを記録（監視モードで二重処理を防ぐ）
        self.renamed_files: set[Path] = set()

    # ── ファイル安定待ち ──

    def _wait_for_file_ready(self, filepath: Path) -> bool:
        start = time.time()
        last_size = -1
        while (time.time() - start) < self.cfg.file_ready_timeout:
            try:
                if not filepath.exists():
                    time.sleep(0.3)
                    continue
                size = filepath.stat().st_size
                if size == last_size and size > 0:
                    return True
                last_size = size
                time.sleep(0.5)
            except OSError:
                time.sleep(0.2)
        return False

    # ── イベントハンドラ（監視モード用）──

    def on_created(self, event) -> None:
        if not event.is_directory:
            self._handle_event(Path(event.src_path), "New")

    def on_moved(self, event) -> None:
        if not event.is_directory:
            self._handle_event(Path(event.dest_path), "Moved")

    def _handle_event(self, filepath: Path, event_type: str) -> None:
        filepath = filepath.resolve()

        if filepath.name.startswith(".") or filepath.name == ".DS_Store":
            return
        if filepath in self.processing:
            return
        if filepath in self.renamed_files:
            return
        if not filepath.is_file():
            return

        ext = filepath.suffix.lower()
        if ext not in ALLOWED_EXTS:
            log.info(f"   ⏭️ 対象外(スキップ): {filepath.name}")
            return

        log.info(f"⚡️ 接触: {filepath.name} ({event_type})")

        if not self._wait_for_file_ready(filepath):
            log.warning(f"   ❌ 準備未完了(スキップ): {filepath.name}")
            return

        log.info(f"   ✅ ロックオン: {filepath.name}")
        self.processing.add(filepath)
        try:
            self._rename_file(filepath)
        except Exception as e:
            log.error(f"❌ 致命的エラー: {e}", exc_info=True)
        finally:
            self.processing.discard(filepath)

    # ── リネーム処理（同じフォルダ内でリネームのみ）──

    def _rename_file(self, filepath: Path) -> None:
        ext = filepath.suffix.lower()
        is_image = ext in IMAGE_EXTS
        cfg = self.cfg

        # 1) コンテンツ抽出
        if is_image:
            content_text = self._extract_image_content(filepath)
        else:
            content_text = extract_text(filepath, ext, cfg)

        if not content_text:
            log.warning(f"   ⚠️ コンテンツ不明。スキップ: {filepath.name}")
            return

        # 2) ファイル名生成
        new_filename = self._generate_filename(content_text, ext)

        # 2-1) ファイルの作成日時を取得して日付プレフィックスを付与
        # 例: 2026_02_22_ファイル名.pdf
        try:
            created_time = filepath.stat().st_ctime
            date_prefix = time.strftime("%Y_%m_%d", time.localtime(created_time))
            stem = Path(new_filename).stem
            new_filename = f"{date_prefix}_{stem}{ext}"
        except Exception as e:
            log.warning(f"   ⚠️ 日付取得失敗、プレフィックスなしで続行: {e}")

        # 3) 同じフォルダ内でリネーム
        parent_dir = filepath.parent
        new_path = unique_path(parent_dir, new_filename)

        # 同名なら何もしない
        if new_path.resolve() == filepath.resolve():
            log.info(f"   ℹ️ 同名のためスキップ: {filepath.name}")
            return

        filepath.rename(new_path)
        self.renamed_files.add(new_path.resolve())
        log.info(f"   🚀 リネーム完了: {filepath.name} → {new_path.name}")

    def _extract_image_content(self, filepath: Path) -> Optional[str]:
        """画像をLLaVAで解析してテキスト情報を取得する。"""
        buf = io.BytesIO()
        with Image.open(filepath) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail(self.cfg.image_max_size)
            rgb.save(buf, format="JPEG")

        messages = [
            {
                "role": "user",
                "content": (
                    "OCR this image. Extract all visible text. "
                    "Also provide a one-sentence context description."
                ),
                "images": [buf.getvalue()],
            }
        ]
        return call_ollama(
            self.cfg.vision_model, messages, self.cfg.ai_timeout, desc="LLaVA"
        )

    def _generate_filename(self, content_text: str, ext: str) -> str:
        """Qwen3 でファイル名を生成する。"""
        prompt = (
            "Generate a descriptive filename for this file.\n\n"
            f"Content:\n\"\"\"{content_text[:800]}\"\"\"\n\n"
            "Rules:\n"
            f"- Output language: {self.cfg.output_language}\n"
            f"- Format: Descriptive_Subject{ext}\n"
            "- 2-6 words (concise but clear)\n"
            "- Do NOT include a date prefix\n"
            "- Do NOT include the file extension in the name part\n"
            "- Output ONLY the filename string (with extension), nothing else.\n\n"
            "Output the filename:"
        )

        result = call_ollama(
            self.cfg.naming_model,
            [{"role": "user", "content": prompt}],
            self.cfg.ai_timeout,
            desc="LFM2.5 (Naming)",
        )

        name = clean_response(result) or "Untitled"
        # 拡張子の重複を防ぐ
        if name.lower().endswith(ext.lower()):
            pass
        else:
            name += ext
        return name


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 既存ファイルスキャン（一括リネーム）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scan_and_rename(handler: GhostRenameHandler, target_dir: Path) -> int:
    """対象フォルダ内の既存ファイルをスキャンしてリネームする。処理件数を返す。"""
    log.info(f"🔍 フォルダをスキャン中: {target_dir}")
    target_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    files = sorted(
        f for f in target_dir.iterdir()
        if f.is_file()
        and not f.name.startswith(".")
        and f.suffix.lower() in ALLOWED_EXTS
    )

    if not files:
        log.info("   📭 対象ファイルが見つかりませんでした。")
        return 0

    log.info(f"   📄 対象ファイル: {len(files)} 件")
    print()

    for f in files:
        log.info(f"── [{count + 1}/{len(files)}] {f.name} ──")
        handler._handle_event(f, "Existing")
        count += 1
        print()

    return count


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# エントリポイント
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ghost: 選択したフォルダ内のファイルをAIでリネームする"
    )
    parser.add_argument(
        "--folder", default=None,
        help="対象フォルダのパス（省略時はGUIで選択）",
    )
    parser.add_argument(
        "--watch", action="store_true",
        help="リネーム後もフォルダを監視し続ける（新規ファイルも自動リネーム）",
    )
    parser.add_argument("--vision", default="llava:7b", help="Vision model")
    parser.add_argument("--reasoning", default="deepseek-r1:14b", help="Reasoning model")
    parser.add_argument("--naming", default="sam860/lfm2.5:1.2b-Q8_0", help="Naming model")
    parser.add_argument("--timeout", type=int, default=600, help="AI timeout (秒)")
    args = parser.parse_args()

    cfg = Config(
        vision_model=args.vision,
        reasoning_model=args.reasoning,
        naming_model=args.naming,
        ai_timeout=args.timeout,
        watch_mode=args.watch,
    )

    # ── フォルダ決定: CLI引数 > GUIダイアログ ──
    if args.folder:
        target = Path(args.folder).expanduser().resolve()
        if not target.is_dir():
            print(f"❌ フォルダが存在しません: {target}")
            sys.exit(1)
        cfg.target_dir = target
    else:
        # GUI選択（引数なしなら必ずダイアログ表示）
        selected = select_folder_gui(
            "👻 Ghost - リネームするフォルダを選択してください",
            cfg.target_dir,
        )
        if selected is None:
            print("キャンセルされました。終了します。")
            sys.exit(0)
        cfg.target_dir = selected.resolve()

    # ── 起動バナー ──
    print(r"""
╔═══════════════════════════════════════════════════════════╗
║   👻 Ghost v55 - AI File Renamer                         ║
║   選択フォルダ内のファイルをAIでリネーム                  ║
╚═══════════════════════════════════════════════════════════╝
""")
    print(f"[*] Models:")
    print(f"    Vision:    {cfg.vision_model}")
    print(f"    Reasoning: {cfg.reasoning_model}")
    print(f"    Naming:    {cfg.naming_model}")
    print(f"\n[*] Target:  {cfg.target_dir}")
    print(f"[*] Watch:   {'ON (継続監視)' if cfg.watch_mode else 'OFF (一括処理のみ)'}")
    print(f"[*] Timeout: {cfg.ai_timeout}s")
    print(f"[*] Allowed: {', '.join(sorted(ALLOWED_EXTS))}")
    print()

    handler = GhostRenameHandler(cfg)

    # ── 既存ファイル一括リネーム ──
    processed = scan_and_rename(handler, cfg.target_dir)
    log.info(f"✅ 一括リネーム完了: {processed} 件処理")

    # ── 監視モード ──
    if cfg.watch_mode:
        observer = Observer()
        observer.schedule(handler, str(cfg.target_dir), recursive=False)
        observer.start()
        log.info(f"👀 監視開始: {cfg.target_dir}")
        log.info("   (Ctrl+C で終了)")

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            log.info("👋 終了します...")
            observer.stop()
        observer.join()
    else:
        print()
        log.info("👋 全ファイル処理完了。終了します。")


if __name__ == "__main__":
    main()
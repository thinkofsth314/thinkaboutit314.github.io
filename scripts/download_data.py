"""Download the public demonstration data with checksum, resume and clear paths.

Source used by the verified demo
--------------------------------
Sagyam Thapa, "Handwritten Math Symbols" (Kaggle)
https://www.kaggle.com/datasets/sagyamthapa/handwritten-math-symbols
Kaggle API metadata at build time: licenseName "GPL 2"; cite the author and
check the dataset page before redistributing. It is a separate upload, not MNIST.

Public API notes
----------------
The script uses Kaggle's public dataset download endpoint, which worked here
without an API token. If it is unavailable on your network, use the browser
button on the Kaggle page and copy the zip to the path printed below.

Usage:
    python scripts/download_data.py
    python scripts/download_data.py --with-mnist
    python scripts/download_data.py --check-only
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
KAGGLE_URL = "https://www.kaggle.com/api/v1/datasets/download/sagyamthapa/handwritten-math-symbols"
KAGGLE_ZIP = RAW / "downloads" / "sagyamthapa_handwritten_math_symbols.zip"
# Size and digest were measured on the complete file downloaded during verification.
KAGGLE_SIZE = 41296229
KAGGLE_SHA256 = "54f6710e5847d733ce039a0f940108ffeb671429cdca1ca2cb7c72c035a3c69d"
EXTRACT_PARENT = RAW / "handwritten_math_symbols"

# Optional extra experiment only; the demo models are trained on the symbols
# dataset alone so digits and operators come from the same handwriting source.
MNIST_BASE = "https://ossci-datasets.s3.amazonaws.com/mnist/"
MNIST_FILES = {
    "train-images-idx3-ubyte.gz": 9912422,
    "train-labels-idx1-ubyte.gz": 28881,
    "t10k-images-idx3-ubyte.gz": 1648877,
    "t10k-labels-idx1-ubyte.gz": 4542,
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_resumable(url: str, dest: Path, expected_size: int | None = None, expected_hash: str | None = None, max_attempts: int = 40) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, max_attempts + 1):
        pos = dest.stat().st_size if dest.exists() else 0
        if expected_size and pos == expected_size:
            break
        if expected_size and pos > expected_size:
            print(f"[warn] {dest.name} larger than expected; restart")
            dest.unlink()
            pos = 0
        headers = {"User-Agent": "MathScribe-course-data/1.0"}
        if pos:
            headers["Range"] = f"bytes={pos}-"
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=40) as r:
                status = r.status
                if pos and status != 206:
                    print("  server ignored Range; restarting from zero")
                    pos = 0
                mode = "ab" if pos else "wb"
                with dest.open(mode) as f:
                    last = time.time()
                    while True:
                        chunk = r.read(512 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        if time.time() - last > 12:
                            now = dest.stat().st_size
                            pct = f" / {expected_size/1e6:.1f} MB ({now/expected_size*100:.1f}%)" if expected_size else ""
                            print(f"  {now/1e6:.1f} MB{pct}", flush=True)
                            last = time.time()
            print(f"  attempt {attempt} ended at {dest.stat().st_size/1e6:.2f} MB", flush=True)
            if not expected_size or dest.stat().st_size >= expected_size:
                break
        except Exception as exc:
            print(f"  attempt {attempt}: {type(exc).__name__}: {str(exc)[:120]}; will resume", flush=True)
            time.sleep(min(8, attempt))
    if not dest.exists():
        raise SystemExit("下载失败：文件不存在")
    if expected_size and dest.stat().st_size != expected_size:
        raise SystemExit(f"下载不完整：{dest.name} 为 {dest.stat().st_size} 字节，应为 {expected_size}。请重跑本脚本继续断点续传。")
    if expected_hash:
        actual = sha256(dest)
        if actual != expected_hash:
            raise SystemExit(f"SHA-256 不匹配：{actual}；请删除 {dest} 后重试。")
        print(f"[OK] SHA-256 verified: {actual}")


def extract_symbols() -> Path:
    target_root = EXTRACT_PARENT
    dataset_dir = target_root / "dataset"
    if dataset_dir.is_dir() and any(dataset_dir.iterdir()):
        print(f"[skip] 已存在解压目录 {dataset_dir}")
        return dataset_dir
    with zipfile.ZipFile(KAGGLE_ZIP) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"zip 校验失败：{bad}")
        for info in z.infolist():
            # The archive contains only a top-level dataset/ tree; refuse traversal.
            target = (target_root / info.filename).resolve()
            if not str(target).startswith(str(target_root.resolve()) + "\\"):
                raise SystemExit(f"可疑 zip 路径：{info.filename}")
        z.extractall(target_root)
    print(f"[OK] 解压到 {target_root}")
    return dataset_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and verify MathScribe public datasets")
    parser.add_argument("--with-mnist", action="store_true", help="额外下载原始 MNIST 四个 idx.gz（默认不下载，演示不需要）")
    parser.add_argument("--check-only", action="store_true", help="只校验已有文件，不联网")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    print("公开符号数据：https://www.kaggle.com/datasets/sagyamthapa/handwritten-math-symbols")
    print(f"存放位置：{KAGGLE_ZIP}")
    if not args.check_only:
        download_resumable(KAGGLE_URL, KAGGLE_ZIP, KAGGLE_SIZE, KAGGLE_SHA256)
    elif not KAGGLE_ZIP.is_file():
        print("尚未下载，请去掉 --check-only")
    if KAGGLE_ZIP.is_file():
        actual = sha256(KAGGLE_ZIP)
        if actual == KAGGLE_SHA256 and KAGGLE_ZIP.stat().st_size == KAGGLE_SIZE:
            print("[OK] 符号数据 zip 完整且校验通过")
            target = extract_symbols()
            folders = sorted(p.name for p in target.iterdir() if p.is_dir())
            print(f"实际目录 {len(folders)} 个：{', '.join(folders)}")
            print("注意：说明页称 16 类，实测 19 个目录，多出 x/y/z；其中 add/sub/mul/div/eq/dec 是运算符简写。")
        else:
            print(f"[MISMATCH] size={KAGGLE_ZIP.stat().st_size} sha256={actual}")
            print("文件可能未下载完或已损坏；重新运行脚本可断点续传。")
    if args.with_mnist:
        print("\n可选：MNIST 原始文件（仅用于扩展实验，演示权重未使用）")
        for fn, size in MNIST_FILES.items():
            dest = RAW / "mnist" / fn
            if not args.check_only and not (dest.exists() and dest.stat().st_size == size):
                print(f"下载 {fn} ...")
                download_resumable(MNIST_BASE + fn, dest, size)
            if dest.exists() and dest.stat().st_size == size:
                import gzip
                try:
                    with gzip.open(dest, "rb") as g:
                        g.read(32)
                    print(f"[OK] {fn}: {size} 字节，可正常解压")
                except Exception as exc:
                    print(f"[BAD] {fn}: {exc}")
            else:
                print(f"[缺失/不完整] {fn}，请重跑下载")
        print("MNIST 许可参考：https://keras.io/api/datasets/mnist/ （CC BY-SA 3.0）")


if __name__ == "__main__":
    main()

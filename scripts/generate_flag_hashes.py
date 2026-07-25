"""static/flags/*.png から pHash (知覚的ハッシュ) を事前計算し、
data/flag_hashes.json に書き出す。

アプリ起動時に毎回全件のハッシュを再計算するコストを避けるため、
計算結果はビルド成果物ではなくコミット対象のデータとして扱う。
国旗データ・画像を追加/変更した際は再実行してコミットする。
例: uv run python scripts/generate_flag_hashes.py
"""

import json
from pathlib import Path

import imagehash
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
FLAGS_JSON_PATH = BASE_DIR / "data" / "flags.json"
PNG_DIR = BASE_DIR / "static" / "flags"
HASHES_JSON_PATH = BASE_DIR / "data" / "flag_hashes.json"


def main() -> None:
    codes = [item["code"] for item in json.loads(FLAGS_JSON_PATH.read_text(encoding="utf-8"))]
    hashes = {}
    for code in codes:
        with Image.open(PNG_DIR / f"{code}.png") as img:
            hashes[code] = str(imagehash.phash(img))
    HASHES_JSON_PATH.write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"generated {len(hashes)} hashes -> {HASHES_JSON_PATH}")


if __name__ == "__main__":
    main()

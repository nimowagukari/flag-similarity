"""static/flags-svg/*.svg から static/flags/*.png を生成する。

国旗データを追加・変更した際は、対象コードを指定して再実行する。
例: uv run python scripts/generate_flag_pngs.py jp us
引数を省略すると data/flags.json に載っている全コードを対象にする。
"""

import io
import sys
from pathlib import Path

import cairosvg
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
SVG_DIR = BASE_DIR / "static" / "flags-svg"
PNG_DIR = BASE_DIR / "static" / "flags"
OUTPUT_WIDTH = 800


def codes_from_flags_json() -> list[str]:
    import json

    data = json.loads((BASE_DIR / "data" / "flags.json").read_text(encoding="utf-8"))
    return [item["code"] for item in data]


def generate(code: str) -> None:
    svg_path = SVG_DIR / f"{code}.svg"
    if not svg_path.exists():
        raise FileNotFoundError(f"SVG not found for code={code}: {svg_path}")
    png_path = PNG_DIR / f"{code}.png"
    png_bytes = cairosvg.svg2png(url=str(svg_path), output_width=OUTPUT_WIDTH)
    Image.open(io.BytesIO(png_bytes)).save(png_path, optimize=True)


def main() -> None:
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    codes = sys.argv[1:] or codes_from_flags_json()
    for code in codes:
        generate(code)
        print(f"generated {code}.png")


if __name__ == "__main__":
    main()

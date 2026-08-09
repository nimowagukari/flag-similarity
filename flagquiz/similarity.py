import json
from pathlib import Path

import imagehash
from PIL import Image

from flagquiz.flags import Flag

BASE_DIR = Path(__file__).resolve().parent.parent
HASHES_JSON_PATH = BASE_DIR / "data" / "flag_hashes.json"


def compute_hashes(flags: list[Flag]) -> dict[str, imagehash.ImageHash]:
    hashes = {}
    for flag in flags:
        with Image.open(flag.image_path) as img:
            hashes[flag.code] = imagehash.phash(img)
    return hashes


def load_hashes(json_path: Path = HASHES_JSON_PATH) -> dict[str, imagehash.ImageHash]:
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    return {code: imagehash.hex_to_hash(hex_str) for code, hex_str in data.items()}


def distance(hash_a: imagehash.ImageHash, hash_b: imagehash.ImageHash) -> int:
    # ImageHash.__sub__はnumpy.int64を返すため、素のintに変換する。
    # (JSON化できずTursoHistoryStore.save_answerで例外になっていた。flagquiz/history.py参照)
    return int(hash_a - hash_b)


def ranked_by_similarity(code: str, hashes: dict[str, imagehash.ImageHash]) -> list[str]:
    target_hash = hashes[code]
    other_codes = [c for c in hashes if c != code]
    return sorted(other_codes, key=lambda c: distance(target_hash, hashes[c]))

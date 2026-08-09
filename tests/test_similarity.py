from flagquiz.flags import load_flags
from flagquiz.similarity import compute_hashes, distance, load_hashes, ranked_by_similarity


def test_distance_between_identical_image_is_zero():
    flags = load_flags()
    hashes = compute_hashes(flags)
    assert distance(hashes["jp"], hashes["jp"]) == 0


def test_distance_returns_a_native_int():
    # ImageHash.__sub__はnumpy.int64を返すため、distance()内でintに変換している。
    # json.dumps()できずTursoHistoryStore.save_answerでサイレントに失敗していた回帰テスト。
    flags = load_flags()
    hashes = compute_hashes(flags)
    assert type(distance(hashes["jp"], hashes["us"])) is int


def test_similar_flags_are_closer_than_dissimilar_flags():
    # id (Indonesia: 赤白の横二色旗) と pl (Poland: 白赤の横二色旗) は構図が近く、
    # sa (Saudi Arabia: 緑地に文字と剣) とは構図が大きく異なる。
    flags = load_flags()
    hashes = compute_hashes(flags)
    assert distance(hashes["id"], hashes["pl"]) < distance(hashes["id"], hashes["sa"])


def test_ranked_by_similarity_excludes_self_and_covers_all_others():
    flags = load_flags()
    hashes = compute_hashes(flags)
    ranked = ranked_by_similarity("jp", hashes)
    assert "jp" not in ranked
    assert len(ranked) == len(flags) - 1
    assert set(ranked) == {f.code for f in flags if f.code != "jp"}


def test_precomputed_hashes_are_not_stale():
    # data/flag_hashes.json はアプリ起動時の再計算を避けるための事前計算済みデータ。
    # 国旗データ/画像を変更した際に scripts/generate_flag_hashes.py の再実行を
    # 忘れると起動時のハッシュと乖離するため、ここで検知する。
    flags = load_flags()
    assert load_hashes() == compute_hashes(flags)

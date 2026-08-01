# 0003. MVP実装詳細の確定

- Status: Accepted（データ規模はADR-0014、画像ソースはADR-0013、pHash計算方式はADR-0019で変更）
- Date: 2026-07-11

## Context

ADR-0002で大枠の技術スタックは決まったが、Webフレームワーク・国旗データの管理方法・
画像の実際の入手元・pHash事前計算の仕組み・誤答選択肢選定アルゴリズム・ルーティング設計・
ディレクトリ構成・テスト方針・実装ステップ等、実装に必要な詳細が未決定のまま残っていた。

## Decision

| 観点 | 決定 |
| --- | --- |
| Webフレームワーク | Flask |
| 国旗データの管理方法 | JSONファイル（`data/flags.json`）。約50ヶ国（知名度の高い国に限定、全249国は見送り） |
| 国旗画像データの実際の入手元 | flag-icons はSVGのみ配布のためPNG化には不向きと判明。代わりに`gosquared/flags`（MITライセンス、PNG・ISO 3166-1 alpha-2ファイル名）をベンダリング |
| pHash事前計算の仕組み | アプリ起動時に`static/flags/*.png`から毎回計算しメモリ保持（ペアワイズ距離は事前計算せず、出題のたびにO(n)で計算） |
| 誤答選択肢選定アルゴリズム | 距離順位ベース。`hard`=上位0-2位、`normal`=上位3-14位、`easy`=15位以降からランダム抽出。国数が50弱のため「候補3件未満」のエッジケースは発生しない |
| ルーティング設計 | `GET /`（出題、`?difficulty=`で難易度指定、Flask sessionに正解を保持）、`POST /answer`（採点・結果表示） |
| ディレクトリ構成・依存ライブラリ | `requirements.txt`はFlask/Pillow/imagehashのみ |
| テスト方針 | pytestで`flagquiz/`配下（データロード・pHash距離・出題ロジック）とFlaskルーティング（test client）を単体〜結合テスト |
| 実装ステップ | 雛形→データ準備→flags.py→similarity.py→question.py→app.py/テンプレート→test_app.py→lint/手動確認、の順で1セッション内で実装 |

## Consequences

MVPのコア機能（4択クイズ＋pHash類似度による難易度調整）を実装。当時の構成:

```
flag-similarity/
├── requirements.txt
├── app.py
├── flagquiz/{flags,similarity,question}.py
├── data/flags.json          # 50ヶ国
├── static/flags/{code}.png  # gosquared/flags由来
├── templates/{base,quiz,result}.html
└── tests/test_{flags,similarity,question,app}.py
```

`pytest`（15件）・`ruff check .`はグリーン。`flask --app app run`での起動・curlでの
一連の動作確認済み。

以下は後続のADRで置き換えられた:

- 国データ規模（50ヶ国→255ヶ国）: ADR-0014
- 画像入手元（`gosquared/flags`→`hampusborgos/country-flags`）: ADR-0013
- pHash計算方式（起動時毎回計算→事前計算済みJSON読み込み）: ADR-0019

誤答選択肢選定アルゴリズム・ルーティング設計・テスト方針の基本方針は現在も有効。

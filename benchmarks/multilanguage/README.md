# 複数言語で試験作成のフローを確認する

必要なツールはルートで `.\setup.ps1 -Profile All`、続けて `. .\env.ps1` で用意する。画面試験は固定版Headless Shellとローカル通信を制限するfixtureを使う。[構成・ライセンス・通信確認](../../docs/local-tools-review.md)

```powershell
python benchmarks/multilanguage/run_trial.py out/multilanguage-trial --tools .tools --c-target wasi
```

[注文金額計算の設計書](design.md)と[14件のケース一覧](cases.json)を、C・Python・PHP・JavaScriptの単体試験で共有する。画面試験の[ケース一覧](browser-cases.json)は、同じ14件に白背景と画面幅の2件を加えたもの。

## 確認する条件

- 正しい実装では、単体試験14件と画面試験16件がすべて合格する。
- 数量、単価、合計の上限判定と計算式を1箇所ずつ壊した実装で、同じ試験が失敗する。
- ケース一覧の入力と期待値を別々に差し替えると失敗し、テストが一覧の値を使っていることを確認できる。
- ブラウザでは背景色と横幅を壊したCSSも検出する。
- [実行結果の照合](../../scripts/verify_test_plan.py)で設計書の版・引用・ケースID・実行結果を確認し、全件合格した回の試験書を出力する。
- 生成した試験書を既存の変換スクリプトでWord・Excelに出力し、ケースと期待値が保持されることを確認する。

## 実行する道具

| 対象 | 試験の入口 | 実行結果 |
| --- | --- | --- |
| C | UnityとCコンパイラ | Unity公式の `auto/stylize_as_junit.py` でJUnit XMLへ変換する。 |
| Python | pytest | ケースIDをパラメーター名に指定し、JUnit XMLを出す。 |
| PHP | PHPUnit | ケースIDをデータセット名に指定し、JUnit XMLを出す。 |
| JavaScript | Node.jsの組み込みテスト | ケースID付きのテスト名とJUnitレポーターを使う。 |
| HTML・CSS・JavaScript | PlaywrightとEdge | ローカルHTTPサーバーで画面を開き、入力・計算・表示を操作する。 |

Cはケース一覧から実行時に `cases_generated.h` を生成し、同じ入力・期待値をUnityに渡す。ツールの準備先は `--tools` で指定する。検証用のCコンパイラはZig 0.15.2の `zig cc`。試験コードはC99で書く。

Windowsネイティブ版の試験実行を標準とする。今回のPCでは生成した実行ファイルがアプリケーション制御により起動できなかったため、`--c-target wasi` でCをWebAssemblyへコンパイルし、Node.js上で同じUnityの試験を実行する。WASI用のビルドではUnity公式の `UNITY_EXCLUDE_SETJMP_H` 設定を使う。この方法の結果から確認できる範囲は、この試作の整数計算と分岐。

```powershell
python benchmarks/multilanguage/run_trial.py out/multilanguage-trial --tools path/to/trial-tools
```

出力先には新しいフォルダを指定する。対象を絞る場合は `--family python` のように指定できる。合格した試験書と生のJUnit XMLは `results/<言語>-baseline/`、正常系と意図的に壊した試験のログは `results/`、全体の結果は `results.json` に残る。

`--tools` のフォルダには次の実行環境を置く。

- `python/` にpytest、Unity公式のJUnit変換が使うpyparsing・junit-xmlとその依存パッケージ。
- `unity/` にUnityの公式ソース一式。
- `zig/<展開フォルダ>/zig.exe` にZigのWindows x64版。
- `php/php.exe` と `php/ext/` にPHPのWindows x64版、`phpunit.phar` に対応するPHPUnit。
- `node_modules/` に `@playwright/test` とその依存パッケージ。

Node.jsとEdgeは導入済みのものを使う。検証対象は整数計算とローカル画面。DB、外部API、組込み機器の実機入出力は別の課題で確認する。

## 2026年12月13日の検証結果

| 対象 | 正常な実装 | 実装の誤りの検出 | データ差し替えの検出 | Word・Excelの照合 |
| --- | --- | --- | --- | --- |
| C・Unity・WASI | 14件合格 | 4種類検出 | 入力・期待値とも検出 | 各14件一致 |
| Python・pytest | 14件合格 | 4種類検出 | 入力・期待値とも検出 | 各14件一致 |
| PHP・PHPUnit | 14件合格 | 4種類検出 | 入力・期待値とも検出 | 各14件一致 |
| JavaScript・Node.js | 14件合格 | 4種類検出 | 入力・期待値とも検出 | 各14件一致 |
| HTML・CSS・JavaScript・Playwright | 16件合格 | 処理4種類とCSS2種類を検出 | 入力・期待値とも検出 | 各16件一致 |

合計37回のフローを実行した。正常な5回は合計72件が合格し、意図的に不正にした32回はすべて出力を中断した。Word・ExcelはケースIDだけでなく、入力、期待値、根拠の行番号をケース一覧と照合した。

使用した版はUnity 2.7.0、Zig 0.15.2、Python 3.12.16、pytest 9.2.0、PHP 8.4.28、PHPUnit 12.5.48、Node.js 24.24.0、Playwright 1.66.0、Edge 159.0.4402.55。UnityのJUnit変換にはpyparsing 3.3.3とjunit-xml 1.9を使った。

同じチャットのAIが作った設計・実装・試験による動作確認。WindowsネイティブのC実行と、別の生成セッションで同じケースを作れるかの確認は残る。


## 2026年12月13日の再確認

Edgeを外した構成で37回の試行を完了。正しい実装の72ケースが合格し、実装・CSSの誤り22種類と入力・期待値の差し替え10通りを検出した。不合格時に提出用の試験書が作られないことも確認した。記録は `.tools/completion/multilanguage-verified/results.json`。検証用のCはWASI。

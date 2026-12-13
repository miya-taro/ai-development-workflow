---
name: write-design-from-reference
description: PDF・Word・Excelから取り込んだ参照用Markdownや既存仕様のMarkdownを根拠に、日本語の設計書Markdownを作成・更新する。Word・Excel共通の設計書テンプレートに仕様を整理するときに使用する。
license: MIT
---

# 参照資料から設計書を書く

1. ユーザーが指定した参照用Markdownを読み、根拠を確認するために必要な図や原資料も確認する。入力資料を指定できる文脈がなければ、対象の資料を確認する。
2. [設計書テンプレート](../../../../../templates/design/design.md)のうち依頼に必要な章を使い、[Markdown記述ルール](../../../../../templates/design/README.md)に従う。Mermaidは確認済みの記法で書き、既存の出力スクリプトでローカル画像化する。未対応の図には確認済みPNGを参照し、外部の描画サービスやブラウザーへ切り替えない。既存の設計書を更新するときは、変更範囲外の記述と章構成を保つ。
3. 資料で確認できた仕様には、該当箇所の近くに出典を記す。参照用ファイル名に加え、分かる範囲で元ページ、見出し、シート名・セルなどを示す。数値、単位、比較条件、必須・任意、先頭ゼロを含む識別子は原文の意味と表記を保つ。
4. 新しく考えた案は「提案」、根拠が足りない条件は「要確認」と明記する。資料が食い違う場合は値と出典を併記する。OCR由来の重要な数値や条件は、参照できる原資料で照合し、判読できない箇所は要確認にする。
5. 仕上げに、設計書の数値・条件・エラー処理を出典と突き合わせ、表と処理フローの記述が一致するか確認する。Word・Excelへの出力も依頼された場合は、Markdownを原本として[既存の生成手順](../../../../../templates/design/README.md#wordとexcelを生成する)を使う。
6. 実装・試験に使う設計書では、境界の含み方、文字数の数え方、空欄の扱い、エラーが重なった場合の優先順、失敗・再試行後の状態を対象機能に応じて確認する。資料から決まらない項目は、そのまま要確認事項として残す。

## 参照元

要件・制約・提案の書き分けは [create-specification](https://github.com/github/awesome-copilot/blob/main/skills/create-specification/SKILL.md)、根拠の明示と不明点の扱いは [acquire-codebase-knowledge](https://github.com/github/awesome-copilot/blob/main/skills/acquire-codebase-knowledge/SKILL.md) を参考にした。上流の著作権表示と許諾文は [LICENSE](LICENSE) に記載する。

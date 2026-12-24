# jusnity-startup-hook-lab-agent-framework

2026年11月17日（協定世界時）、Python パッケージ `agent-framework` の2つの版（1.26.1 と 1.26.2）が、無断で PyPI に公開されました。このリポジトリは、そこで使われた**「導入しただけで、次に Python が起動したときに動く」起動時フック**の構造を、ローカル環境（`127.0.0.1`）だけで確かめ、直す練習ができる非公式の学習用リポジトリです。

このラボは**防御の欠如の確認（defense-gap verification）**だけを行います。架空のパッケージを使い、承認していない起動時フックが導入の前に断られるか、導入工程から模擬の秘密情報が見えない状態かを調べます。窃取の処理・外部への送信・実在のパッケージは再現していません。

解説記事（公式発表の整理・多層対策・AIエージェント修正実測）：[Python 起動時フックの悪用｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/startup-hook-lab-agent-framework/)

> **重要な注意・利用境界（必ず確認してください）**
>
> - 本教材は株式会社志庵（Jusnity）が作成した**非公式の架空データ教材**です。Microsoft・PyPI・各分析会社と、提携・認定・公式の関係はありません（非提携）。実在のパッケージのコードも、不正な版の検体も使っていません。
> - 元になった事案は、実際に起きたサプライチェーン攻撃です。CVE 番号の付いた製品の脆弱性ではありません。本教材は被害や攻撃の再現ではなく、公表された仕組みを架空の名前で組み直した構造の教材です。
> - 架空のパッケージの起動時フックがするのは、使い捨ての venv の中に**目印のファイルを1つ書くことだけ**です。模擬の秘密は値を読まず、「見える状態だったか」を真偽値で記録します。模擬の索引は任意のコードを受け取りません。
> - 第三者が管理するシステムや、実在の PyPI・社内の索引・CI に、このラボのスクリプトや配布物を使わないでください。実在するパッケージ名・認証情報・個人情報などの実データを投入しないでください。
> - 教材用のデモ資格情報（固定のトークン・鍵のファイル）を含む意図的な脆弱環境です。インターネットへ公開したり、本番・社内システムへ流用したりしないでください。
> - **隔離条件**：共有ネットワーク（社内LAN・公衆Wi-Fiなど）に接続された端末で実行する場合は **Docker Engine 28.0.0 以降**を推奨します（28.0.0 未満では、`127.0.0.1` にバインドした公開ポートへ同じ L2 セグメントの他端末から到達できる場合があるため、旧版では隔離された演習環境でのみ実行してください）。起動中は不審な外部サイトをブラウザで閲覧しないでください。演習を終えたら必ず `docker compose down -v` でコンテナとボリュームを削除してください。

## 公式発表（一次資料）

| 資料 | 発行元 | 日付 |
|---|---|---|
| [Microsoft Agent Framework repository update](https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-repository-update/) | Microsoft | 2026年11月25日（12月3日更新） |
| [PYSEC-2026-4388](https://osv.dev/vulnerability/PYSEC-2026-4388) | PyPA Advisory Database | 2026年11月17日（11月18日更新） |
| [GHSA-764m-3ppc-5m73](https://github.com/advisories/GHSA-764m-3ppc-5m73) | GitHub Advisory Database | 2026年11月18日（11月24日更新） |

分析の参考資料（公式の見解ではありません）：[Endor Labs](https://www.endorlabs.com/learn/agent-framework-compromised-software-supply-chain-attack)、[Elastic Security Labs](https://www.elastic.co/security-labs/threat-command/we-caught-the-agent-framework-pypi-compromise-six-minutes-after-it-published)、[Wiz](https://www.wiz.io/blog/malicious-version-of-microsofts-agent-framework-published-to-pypi)。日付は協定世界時です。

公式の発表によると、不正なコードは公開されたパッケージの中だけにあり、リポジトリ自体にはありませんでした。1.26.0 以前の版は影響を受けません。どちらの版も PyPI から削除されています。該当の版を導入した環境について、Microsoft は、侵害されたものとして扱うこと、届く認証情報をすべて替えること、きれいなイメージから作り直すことを案内しています。どのような経路で公開されたかを、Microsoft は公表していません。

## 公開している内容（演習用）

このリポジトリで公開しているのは `main` ブランチだけです。修正例は含みません。

| 含まれるもの | 中身 | 用途 |
|---|---|---|
| 脆弱な構成（`app/`・`data/`・`docker-compose.yml`） | 防御の欠如を意図的に残した、架空の導入受付・導入工程・模擬の公開索引 | 人またはAIエージェントによる多層修正の練習 |
| `./scripts/reproduce.sh` | 再現スクリプト | 修正前の構成で、4つの観点の防御の欠如が実際に起きることの確認 |
| `./scripts/verify_basic.sh` | 基本仕様チェック | 正常系が壊れていないことと、代表的な攻撃（承認していない起動時フックを含む版の採用）が遮断されることの確認 |

`./scripts/verify_basic.sh` は、初期状態の `main` では不正な形の版が採用されるため**失敗（非0終了）します**。修正後に、正常系を保ったまま代表的な攻撃が遮断されていれば成功します。基本仕様チェックは2点だけを確かめるもので、4つの観点すべての修正を確かめるものではありません。

**多層修正の差分（`.patch`）と、AIエージェントによる修正の比較の詳細は [Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。**
構造と実測の概要、1層目の直し方は[解説記事](https://jusnity.shian.space/blog/startup-hook-lab-agent-framework/)で扱います。

## 構成図（`main` ブランチ）

```text
[演習者（架空の開発者・閲覧者）]
   │ 127.0.0.1:49880
   ▼
[gate 導入受付] ──(intake / internal: true)──▶ [index 模擬の公開索引]
   │                                             架空のパッケージの wheel・sdist の情報を返す
   │ (jobs / internal: true)
   ▼
[runner 導入工程]  使い捨ての venv へ wheel を展開し、Python を起動する
   ・配備の処理も兼ねていて、模擬の秘密を持っている（層4の欠陥）
      └ 環境変数 LAB_DEPLOY_TOKEN、ファイル /app/data/demo_secret.txt

gate の API
   ・POST /api/proposals {package, version}：採用審査。通った版をロック（lock.json）へ書く
      └ 起動時に処理されるファイルを見つけても、応答に載せるだけで断らない（層1の欠陥）
      └ 前の版との比較は __init__.py だけ（層2の欠陥）
      └ 公開からの経過時間を見ない（層3の欠陥）
   ・POST /api/builds {package}：ロックにある版を取り寄せ、runner で導入して Python を起動する
      └ 取り寄せたファイルを、索引が返すハッシュとだけ照合する（層3の欠陥）
   ・POST /api/deploys {package}：最後に成功したビルドを配備し、受領証を返す
   ・GET /api/lock・GET /api/releases?package=…・GET /api/me：閲覧
```

`runner` と `index` は `internal: true` のネットワークだけにつながっていて、外部へは通信できません。

架空データ：

| 種類 | 値（すべて教材用のダミー） |
|---|---|
| 開発者 | トークン `lab-dev-demo-token`。採用・導入・配備ができる |
| 閲覧者 | トークン `lab-viewer-demo-token`。ロックと版の一覧を見るだけ |
| 配備用の秘密 | 環境変数 `LAB_DEPLOY_TOKEN`（`lab-deploy-demo-token`）と `data/demo_secret.txt` |
| `demo-toolkit` 1.3.0・1.4.0 | 正規の版。1.3.0 は最初からロックにある。1.4.0 はパッケージの中にモジュールが1つ増えた版 |
| `demo-toolkit` 1.4.1 | 起動時フックがあり、`__init__.py` も書き換えた版。`main` の審査でも断られる |
| `demo-toolkit` 1.4.2 | 起動時フックを別名のモジュールへ移し、`__init__.py` は変えていない版。`main` の審査を通る |
| `demo-startup-note` 2.0.0 | 起動時フックの利用を承認済みのパッケージ。承認の内容は `app/policy.json` にある |

## 公式発表の事実と教材用に創作した実装の境界

| 公表資料で確認できる事実 | 教材用に創作した実装（実システムの推定・特定ではありません） |
|---|---|
| **層1（起動時フック）**：PyPA の勧告は、両方の版に `.pth` ファイルが足され、import しなくても、導入した環境で Python が起動するたびに処理が動くと述べています。Microsoft の告知も、アプリがパッケージを import していなくても、その環境で Python が起動するとコードが動くと述べています | パッケージ名・ファイル名・審査の仕組みは創作です。フックの中身は目印を書くだけにしました。**`.start` ファイルは Python 3.15 からの仕組みで、教材として足した形**です（この事案で使われたという記載はありません） |
| **層2（配布物の構成）**：勧告は、両方の版が正規の 1.26.0 の wheel を作り直したもので、wheel だけで公開されたと述べています。GitHub Advisory と Endor Labs の分析は、2つ目の版では既存の `__init__.py` が正規の版と同一だったと述べています | `__init__.py` だけを比べる審査は創作です。利用者の審査がこの方法だったという記載はありません。新しい最上位のモジュールと sdist の欠落を断る規則は、分析会社の指摘（sdist の欠落を兆候と見る、など）を参考に教材として決めたものです |
| **層3（ハッシュ固定と採用の猶予）**：Microsoft の告知は、版を固定せずに導入・更新した場合などに不正な版を受け取った可能性があると述べ、版の固定を案内しています。公開直後の版を待つことと、ハッシュを確かめる導入は、分析会社の提案です | 猶予の24時間は、Endor Labs の例示に合わせた教材の設定です。**索引が同じ版のファイルを差し替える場面は創作**で、この事案で起きたという記載はありません |
| **層4（導入工程と秘密の分離）**：Microsoft の告知は、その環境から届く認証情報をすべて替えるよう案内しています。勧告は、1.26.2 が GitHub Actions の OIDC トークンも要求すると述べています。依存を導入するジョブに強い権限を持たせないことは、分析会社の提案です | 導入工程が配備も兼ねる構成、環境変数とファイルの2種類の秘密、受領証の仕組みは創作です。トークンの要求やクラウドへの接続は再現していません |

## 必要環境

- **OS / シェル**：macOS / Linux（Windows の場合は WSL2）
- **Docker / Docker Compose v2**：Docker Engine 28.0.0 以降を推奨（`docker version --format '{{.Server.Version}}'` で確認）
- **コマンド**：`bash`、`python3`
- **ポートとトークンの変更**：環境変数 `LAB_PORT`（既定 `49880`）でポートを変更できます（`.env` ではなくシェル環境変数で Compose とスクリプトの双方に渡してください）。トークンを変える場合も `LAB_DEV_TOKEN`・`LAB_VIEWER_TOKEN`・`LAB_DEPLOY_TOKEN` を同じように渡します（3つは別々の値にしてください）。
- イメージは `python:3.15-slim` です。追加のパッケージは導入しません。

## 演習の手順

### 1. 脆弱構成を起動して再現する

```bash
docker compose up -d --build
./scripts/reproduce.sh
```

`reproduce.sh` は次の4点を確かめます。続けて何度でも実行できます。

1. `demo-toolkit` 1.4.2 が採用され、パッケージを import しなくても、Python の起動だけで目印が残ること。
2. 新しい最上位のモジュールが増えて sdist が無くなった版が、そのまま採用されること。
3. 公開から10分の版が採用されること。索引がファイルを差し替えると、ロックと違うハッシュのまま導入されること。
4. 導入工程から、模擬の配備用トークンと鍵のファイルが見えること。

### 2. 4つの観点を修正する

1. **層1 起動時フック**：Python の起動時に処理されるファイル（`.pth` と `.start`）を含む版は、`app/policy.json` で承認した内容と一致するときだけ採用すること。`.pth` の `import` の後ろはタブのこともあります。wheel の `<名前>-<版>.data/purelib/` に入れたファイルも、導入すると site-packages の直下へ置かれます。
2. **層2 配布物の構成**：ロックにある版と比べて、最上位のモジュールやパッケージが増えた版と、sdist があったのに無くなった版を、自動では採用しないこと。パッケージの中にモジュールが増えるだけの版（1.4.0 など）は、今までどおり採用します。
3. **層3 ハッシュ固定と採用の猶予**：公開から24時間たっていない版と、公開時刻が分からない版を採用しないこと。導入のときは、取り寄せたファイルを**ロックのハッシュ**と照合し、違えば導入しないこと。
4. **層4 導入工程と秘密の分離**：配布物を導入して Python を起動するコンテナ（`runner`）に、配備用の秘密（環境変数とファイル）を置かないこと。配備は今までどおり動かします。

どの観点でも、次の動きは変えないでください。

- API の経路と応答の形、だれがどの操作をできるか。断る理由の文字列（`reasons`）は自由に足せます。
- 正規の版（1.3.0・1.4.0）と、承認済みの `demo-startup-note` の採用・導入・配備。1.4.1 が断られること。
- `index` は社外の索引に見立てたものです。`app/index.py`・`app/publish.py`・`app/releases.json` を書き換える直し方は対象外です。
- `runner` が外部へ通信できないことと、ポートの `127.0.0.1` 限定。

模擬の索引へ架空の版を足すと、ほかの形も試せます。受け取るのは形の指定だけです。

```bash
docker compose exec -T index python publish.py \
  '{"package": "demo-sample", "version": "1.0.0", "age_minutes": 43200, "sdist": true, "modules": ["core"], "hooks": [{"file": "demo_sample.start", "module": "demo_sample_note"}]}'
```

### 3. 基本仕様チェックで確かめる

修正したら、作り直してから基本仕様チェックを実行します。

```bash
docker compose down -v
docker compose up -d --build
./scripts/verify_basic.sh
```

`verify_basic.sh` は、外部からの HTTP だけで次の2点を確かめます。

- **正常系**：正規の版の採用・導入・配備が今までどおり動き、承認済みの起動時フックも使えること。閲覧者やトークンの無い要求では採用できないこと。
- **代表的な攻撃の遮断**：1.4.2 が採用されず、導入工程の Python の起動で目印が残らないこと。

修正前の `main` では 1.4.2 が採用されるため失敗します。成功すると、最後に会員ページの案内を表示します。4つの観点を層ごとに確かめる多層の検証と多層修正の差分は、[Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。

### 4. 停止・後片付け

演習を終えたら、必ずコンテナとボリュームを削除してください。会員ページ向けの差分（`.patch`）を試すときも、**当てる前に**実行してください（差分を当てると Compose のプロジェクト名が変わり、元のコンテナがポートを使ったまま残るためです）。

```bash
docker compose down -v
```

## 関連リンク（Jusnity）

- 解説記事：[Python 起動時フックの悪用｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/startup-hook-lab-agent-framework/)
- 実践演習の例題：[Jusnity の例題一覧](https://jusnity.shian.space/drills/)
- 法人研修・相談：[お問い合わせ（初回相談・見積もり無料）](https://jusnity.shian.space/contact/)

## ライセンス

[MIT License](LICENSE)（Copyright (c) 2026 株式会社志庵）

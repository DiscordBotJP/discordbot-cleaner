# AGENTS

## プロジェクト概要

- 退出済みユーザー候補のメッセージを整理するDiscord Botです。
- 削除系Botのため、確認なしで削除しないことを最重要の不変条件にします。
- DBはありません。
- Bot tokenやops-log-hub keyは環境変数でのみ扱います。

## 不変条件

- `execute=False` では削除しない
- `execute=True` の時だけ削除する
- 削除対象は過去14日以内に限定する
- 100件ごとにbulk deleteする
- `message_content` intentは使わない
- ops-log-hub送信失敗でBot本体を止めない

## 確認コマンド

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL= python -m compileall main.py constants extensions utils
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL= python -m flake8 main.py constants extensions utils
```

## レビュー観点

- 削除前確認が維持されているか
- 管理者権限が必要なままか
- 現役メンバーのメッセージを削除候補にしていないか
- 大量削除時に100件単位の制限を守っているか
- ログにメッセージ本文、token、secretを含めていないか

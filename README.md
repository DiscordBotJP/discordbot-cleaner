# discordbot-cleaner

退出済みユーザーが残したメッセージを、管理者が確認してから削除するための単機能Discord Botです。

## できること

- テキストチャンネル内の退出済みユーザー候補メッセージを確認する
- ボイスチャンネル内のテキストチャットから退出済みユーザー候補メッセージを確認する
- `execute=True` の時だけ削除する
- 削除候補数、削除完了、エラーを ops-log-hub に送信する

## 安全設計

このBotは削除操作を行うため、初回実行は確認のみです。

- `execute=False`: 削除候補をスキャンし、件数と対象を表示する
- `execute=True`: スキャン後に削除を実行する

削除対象は、過去14日以内のメッセージに限定しています。Discordのbulk delete制約に合わせ、100件ずつ削除します。

## コマンド

| コマンド | 説明 |
| --- | --- |
| `/テキストチャンネルの整理 execute:false` | テキストチャンネル内の削除候補を確認する |
| `/テキストチャンネルの整理 execute:true` | テキストチャンネル内の削除候補を削除する |
| `/ボイスチャンネルを整理 execute:false` | ボイスチャンネル内テキストチャットの削除候補を確認する |
| `/ボイスチャンネルを整理 execute:true` | ボイスチャンネル内テキストチャットの削除候補を削除する |

## 必要権限

- Slash Commands
- View Channels
- Read Message History
- Manage Messages

コマンドは管理者権限を持つユーザーのみ実行できます。

## Gateway Intents

- `guilds`
- `guild_messages`

`message_content` は使いません。退出済みユーザー判定は、メッセージ本文ではなく投稿者IDをGuildへ問い合わせて行います。

## 環境変数

```txt
DISCORD_BOT_TOKEN=
OPS_LOG_HUB_URL=https://ops-log-hub.up.railway.app/api/ingest/discord-bot
OPS_LOG_HUB_KEY=
OPS_LOG_ENVIRONMENT=production
OPS_LOG_PROJECT=discordbot-cleaner
```

`OPS_LOG_HUB_URL` または `OPS_LOG_HUB_KEY` が空の場合、ops-log-hub送信は無効になります。

## Railway

- Python: `runtime.txt` で `python-3.11.8` を指定
- `mise.toml` でRailway/RailpackのPython attestation問題を回避
- 起動コマンド: `Procfile` の `web: python main.py`

## ops-log-hub に送信するイベント

- `startup`: Bot起動完了。safe details に `botUser`、`botUserId`、`guildCount` を含める
- `cleaner_scan_completed`: 削除候補スキャン完了
- `cleaner_delete_completed`: 削除完了
- `command_error`: コマンド実行エラー

## ローカル確認

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt flake8
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL= python -m compileall main.py constants extensions utils
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL= python -m flake8 main.py constants extensions utils
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL= python - <<'PY'
from main import build_intents
intents = build_intents()
print(intents.guilds, intents.guild_messages, intents.message_content)
PY
DISCORD_BOT_TOKEN=dummy OPS_LOG_HUB_URL=https://example.invalid OPS_LOG_HUB_KEY=dummy python - <<'PY'
import asyncio
from types import SimpleNamespace

import utils.ops_log as ops_log

captured = []
ops_log.post_event = captured.append

asyncio.run(ops_log.send_startup_log(SimpleNamespace(id=1067935503221002290), 3))
print(captured[0]["aiView"]["safeDetails"]["botUserId"])
PY
```

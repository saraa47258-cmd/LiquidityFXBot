# Forex Signal Bot

Production-grade Telegram bot that sends clean Forex trading signals with deterministic deduplication, validation, and rate-limiting.

## Supported Pairs

EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF

## Signal Format (Telegram Output)

```
EURUSD | BUY
Entry: 1.0845
SL: 1.0815
TP1: 1.0870
TP2: 1.0890
TP3: 1.0920
```

No emojis. No timestamps. No commentary.

## Architecture

```
config.py            - env vars & constants
parser.py            - parse & normalise raw signal data
validator.py         - directional price-logic rules
signal_id.py         - SHA-256 deterministic signal ID
deduplication.py     - anti-dup / cooldown / daily cap
storage.py           - SQLite persistence layer
telegram_sender.py   - async Telegram Bot API sender
main.py              - orchestration pipeline & CLI entry
examples.py          - 10 demo signals
tests/               - pytest unit tests
```

## Database Schema (SQLite)

```sql
CREATE TABLE signals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id   TEXT    NOT NULL UNIQUE,   -- SIG-<16 hex chars>
    pair        TEXT    NOT NULL,
    direction   TEXT    NOT NULL,
    entry       TEXT    NOT NULL,
    sl          TEXT    NOT NULL,
    tp1         TEXT    NOT NULL,
    tp2         TEXT    NOT NULL,
    tp3         TEXT    NOT NULL,
    created_utc TEXT    NOT NULL,
    sent        INTEGER NOT NULL DEFAULT 0
);
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `BOT_TOKEN` | *(required)* | Telegram bot token from @BotFather |
| `CHAT_ID` | *(required)* | Target chat/channel ID |
| `MAX_SIGNALS_PER_DAY` | 20 | Daily signal cap |
| `PAIR_COOLDOWN_MINUTES` | 10 | Min minutes between signals for same pair |
| `DUPLICATE_WINDOW_MINUTES` | 60 | Block same pair+dir+entry within N minutes |
| `DATABASE_PATH` | signals.db | SQLite file path |
| `LOG_LEVEL` | INFO | Python log level |

## Local Run

```bash
# 1. Clone and enter project
cd gold-bot

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and set BOT_TOKEN and CHAT_ID

# 5. Run demo (processes 1 example signal)
python main.py

# 6. Run all 10 examples
python examples.py

# 7. Run tests
python -m pytest tests/ -v
```

## VPS Deployment (Linux)

```bash
# 1. SSH into your VPS
ssh user@your-vps-ip

# 2. Install Python 3.11+
sudo apt update && sudo apt install -y python3.11 python3.11-venv git

# 3. Clone project
git clone <your-repo-url> /opt/forex-bot
cd /opt/forex-bot

# 4. Setup
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env   # set BOT_TOKEN and CHAT_ID

# 5. Run with systemd (create service file)
sudo tee /etc/systemd/system/forex-bot.service > /dev/null <<EOF
[Unit]
Description=Forex Signal Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/forex-bot
ExecStart=/opt/forex-bot/venv/bin/python -u main.py
Restart=always
RestartSec=10
EnvironmentFile=/opt/forex-bot/.env

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable forex-bot
sudo systemctl start forex-bot

# Check status
sudo systemctl status forex-bot
journalctl -u forex-bot -f
```

## Docker

```bash
# 1. Configure
cp .env.example .env
# Edit .env with your BOT_TOKEN and CHAT_ID

# 2. Build & run
docker compose up -d --build

# 3. Check logs
docker compose logs -f

# 4. Stop
docker compose down
```

## Tests

```bash
python -m pytest tests/ -v
```

## Security

- BOT_TOKEN is never logged or printed
- All secrets via environment variables only
- No financial guarantees or leverage advice

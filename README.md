# Trip expense & profit bot (MM/EN)

```
trip-bot/
  app/  main.py (FastAPI, webhook/polling)  bot.py (aiogram)  service.py (behaviour)
        llm.py  money.py (amount checks)  repo.py (all SQL)  schemas.py  i18n.py
        export.py (PDF/JPG)  config.py
  sql/schema.sql        schemas/*.json        tests/test_bot.py
  Dockerfile  docker-compose.yml  .env.example  requirements.txt
```

## Run
1. `cp .env.example .env`, then fill BOT_TOKEN, ANTHROPIC_API_KEY, ALLOWED_USER_IDS.
2. `docker compose up --build`  (polling mode; no public URL needed)
3. In Telegram: `/new_trip Hpa-An`, then `95 RON oil - 150,000ks`.

The database password in docker-compose.yml is for local use. Change it on a server.
Webhook mode: set WEBHOOK_URL (public HTTPS) and WEBHOOK_SECRET (letters, digits, _ -).

## Commands
/new_trip, /switch_trip, /lang mm|en, /summary, /export pdf|jpg, /undo, /help

## Money safety
- The LLM only classifies and extracts. SQL does all sums and net profit; Python does qty x price.
- An amount that is not literally in the message, or confidence below 0.75, is saved as
  `pending` and counted only after you press Confirm.
- Checks do not prove the category is right, and can accept the wrong one of several numbers
  in a message. Read the "Saved" reply and use /undo (removes the latest confirmed entry in the active trip).
- Net profit = revenue - all expenses, including stock bought but not yet sold.

## Limits (MVP)
Private chats only. Editing a Telegram message does not update the entry. Q&A covers totals,
profit, category filters, entry lists, today/yesterday, one trip or all trips.
The list shows the latest 30 entries. Message text is sent to the Anthropic API.

## Tests
`TEST_DSN=postgresql://... python -m pytest tests`  (throwaway database only: it truncates tables)
# trip-bot

---
name: Check OpenRouter Usage
description: Check OpenRouter API usage and remaining credits for the key used by claude-code-router (ccr)
---

Check OpenRouter API usage/credits for the key used by claude-code-router (ccr).

Instructions:
1. Extract the OpenRouter key from the ccr proxy config and query the key endpoint (single command, NEVER print the key itself):

```bash
KEY=$(jq -r '.Providers[] | select(.name=="openrouter") | .api_key' ~/.claude-code-router/config.json)
curl -s --max-time 10 https://openrouter.ai/api/v1/auth/key -H "Authorization: Bearer $KEY" \
  | jq '.data | {limit, remaining: .limit_remaining, used_total: .usage,
                 used_today: .usage_daily, used_week: .usage_weekly, used_month: .usage_monthly,
                 free_tier: .is_free_tier}'
```

2. Optionally (account-level totals) also:

```bash
curl -s --max-time 10 https://openrouter.ai/api/v1/credits -H "Authorization: Bearer $KEY" | jq .data
```

3. Report one compact line, dollars rounded to cents, e.g.:
   `openrouter: $24.93 of $25.00 left - used $0.06 today / $0.07 this week / $0.07 this month`
   Flag if remaining < $2 or if the API returns an error (key may be rotated/expired).

Notes:
- config lives at `~/.claude-code-router/config.json` (not in stow - it carries the key). If jq finds no key, say so instead of guessing.
- all values are USD credits, `limit_remaining` = what's left on the key.

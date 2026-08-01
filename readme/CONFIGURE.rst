Go to *CRM > Configuration > AI Providers* (Sales / Administrator group) and
create one provider per company:

* **base_url**: the root of an OpenAI-compatible API, e.g.
  ``https://api.openai.com/v1`` or the address of a local Ollama/vLLM
  instance such as ``http://localhost:11434/v1``. Pointing this at a local
  model keeps lead data off the network entirely — this is a real privacy
  option, not a footnote.
* **api_key**: only visible and editable by users in *Settings /
  Technical Features* (``base.group_system``); regular salespeople cannot
  read it even with access to the provider record.
* **model**, **timeout**, **max_retries**, **max_tokens**,
  **temperature**: standard LLM call parameters.
* **anonymize_pii**: when enabled, the lead's ``contact_name`` and
  ``email_from`` are replaced with placeholders (``[NOMBRE]``, ``[EMAIL]``)
  before the request is sent. ``name``, ``partner_name``, ``function`` and
  the description (as plain text, HTML stripped) are always sent as-is —
  these are exactly the fields sent, nothing else.
* **auto_apply_score_threshold**: when the suggested score is at or above
  this value, it is written to the lead automatically without waiting for
  manual acceptance. 0 (the default) disables this. **Suggested tags are
  never auto-applied**, no matter this setting — see ``DESIGN.md`` section
  4 for why.
* **log_retention_days**: how long ``ai.request.log`` entries are kept
  before a daily cron purges them (default 90 days). Logs may contain
  personal data indirectly through ``res_id`` references, so keep this as
  low as your auditing needs allow.
* **price_per_1k_input** / **price_per_1k_output**: used to estimate the
  cost shown in the request log.
* **system_prompt**: the instructions sent as the model's ``system``
  message. Editable per provider from the UI (translatable) without
  touching any code.

Analyzing a lead requires the *Sales / User* group; reviewing cost and logs
requires *Sales / Administrator*.

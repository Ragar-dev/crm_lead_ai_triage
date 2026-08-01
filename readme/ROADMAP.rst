* ``18.0.1.1.0``: batch processing with a scheduled cron, so leads can be
  triaged without a manual click.
* ``18.0.1.2.0``: let the batch cron auto-apply the score above its own
  explicit, opt-in threshold. Suggested tags are never auto-applied by any
  release — that stays a hard rule, not a configuration.
* Store the raw prompt/response, truncated and behind a retention policy,
  as an opt-in debugging aid.

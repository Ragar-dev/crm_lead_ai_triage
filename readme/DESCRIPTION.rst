Leads arriving through the web form, email or an import land unqualified:
free text, any language, no industry, no sign of purchase intent. The
salesperson loses time reading each one before deciding which deserve a
call.

This module asks a language model for a summary, the detected language, the
estimated industry, a purchase-intent signal and a proposed set of tags and
score. All of it as a **reviewable suggestion** — tags are never written to
the lead without a human accepting them.

This is not a thin wrapper around an API call. The engineering is in what
surrounds it:

* **Provider abstraction.** A single OpenAI-compatible implementation
  (``code = 'openai_compatible'``, dispatched like ``payment.provider``
  dispatches its own providers) covers OpenAI, Ollama, vLLM, LM Studio, Groq
  and Together — they all expose ``/v1/chat/completions``; only
  ``base_url`` changes. Point it at a local model and no lead data leaves
  your network.
* **Resilience.** Explicit timeouts, retries with exponential backoff and
  jitter only for recoverable errors (timeout, 429, 5xx — never 400 or
  401), and ``Retry-After`` is honored when the provider sends it. A
  failure never aborts the whole batch, never leaves the lead half-written,
  and never shows a raw traceback to the user.
* **Output validation.** The model's JSON is never trusted. Every field is
  checked for type, allowed values and length in Python, and any unexpected
  key discards the whole response — no suggestion is created from an
  invalid payload.
* **Prompt-injection defense.** Lead content is untrusted text from a public
  form. It is sent as a clearly delimited ``user`` message, explicitly
  labeled as data to analyze rather than instructions. Output is restricted
  to the schema, so the worst an injected instruction can achieve is a
  valid-looking field value — never an action. Suggested tags are
  cross-checked against existing ``crm.tag`` records; the module never
  creates new tags from model output. And **tags are never applied to a
  lead without a human accepting the suggestion**, regardless of any
  auto-apply configuration for the numeric score. See ``DESIGN.md`` section
  4 for the full threat model.
* **Observability.** Every request — successful, invalid or failed — is
  logged with tokens, estimated cost, duration and error, with list and
  pivot views to track spend by provider and model over time.
* **Tests without network.** All tests mock the provider's HTTP call with
  ``unittest.mock``; the CI never makes a real request.

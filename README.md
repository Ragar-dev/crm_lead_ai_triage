# CRM Lead AI Triage

[![License: AGPL-3](https://img.shields.io/badge/license-AGPL--3-blue.svg)](http://www.gnu.org/licenses/agpl-3.0-standalone.html)

Sends incoming CRM leads to an LLM to get a summary, language, sector,
purchase-intent signal and suggested tags/score — always as a reviewable
suggestion, never applied automatically to what matters.

**Odoo version:** 18.0 · **License:** AGPL-3

## What problem does it solve?

Leads coming in through web forms, email or import arrive unqualified: free
text, in any language, with no sector or purchase-intent indication. Sales
reps waste time reading them one by one to decide which ones deserve a call.
This module asks a language model for a summary, the language, the
estimated sector, an intent signal and a proposed set of tags and score —
always as a reviewable suggestion.

## Features

### 1. AI provider configuration (*CRM > Configuration > AI Providers*)

One `ai.provider` record per company, compatible with any API implementing
`/v1/chat/completions` (OpenAI, Ollama, vLLM, LM Studio, Groq, Together...).
The API key is only visible to *Technical Settings*
(`base.group_system`), so not even a user with access to the provider record
can read it unless they belong to that group.

Includes optional redaction of personal data (`anonymize_pii`), an
auto-apply score threshold (`auto_apply_score_threshold`, 0 = disabled) and
configurable log retention (`log_retention_days`, purged by a daily cron).

Requires the *Sales / Administrator* group.

### 2. "Analyze with AI" button on the lead

On the form view of any lead or opportunity. Makes a synchronous call to the
provider configured for the lead's company — it's a network request, it can
take a few seconds. The result appears as a new suggestion in the **AI
Triage** tab and on the *AI Suggestions* smart button.

If the call fails (timeout, provider error, invalid response), the lead is
left untouched, a clear error message is shown and the failure is logged —
never a raw stack trace.

Requires the *Sales / User* group.

### 3. Reviewing suggestions: accept or discard

Each suggestion shows the summary, detected language, sector, intent (with
a reason), proposed tags and score (`ai_score`, a dedicated field,
independent of Odoo's native predictive `probability`).

- **Accept**: applies the proposed tags (matched against existing
  `crm.tag` records; the module never creates new tags) and the score to
  the lead.
- **Discard**: the suggestion is marked as discarded, the lead is left
  untouched.

Re-analyzing a lead does not replace earlier suggestions: they accumulate
as history.

### 4. Auto-applying the score by threshold

If `auto_apply_score_threshold` is enabled and the suggested score exceeds
it, `ai_score` is written to the lead without waiting for manual
acceptance. **Tags are never auto-applied**, threshold or not — this is the
main mitigation against prompt injection: even if a malicious lead tries to
manipulate the model into inflating its own priority, the worst it can
achieve is an inflated internal number; it can never trigger a
tag-based automation on its own, since tags always require a human to
review and accept the suggestion first.

### 5. Request log (*CRM > Configuration > AI Request Logs*)

One row per call — success, invalid response or error — with provider,
model, duration, tokens, estimated cost and number of attempts. List and
pivot views to see spend by month and by model.

Requires the *Sales / Administrator* group.

## Permissions

| Group | Can |
| --- | --- |
| Sales / User | Analyze leads, accept or discard suggestions |
| Sales / Administrator | Also configure providers and view the request/cost log |
| Technical Settings | Also read and edit the API key |

## Example flow

1. An administrator configures an `ai.provider` for their company (URL,
   key, model).
2. A sales rep opens a newly arrived lead and clicks **Analyze with AI**.
3. They review the suggestion: summary, sector, intent, tags and score.
4. If convinced, they click **Accept**: the tags and score are written to
   the lead. If not, **Discard**.
5. The administrator periodically reviews *AI Request Logs* to monitor
   spend and spot recurring failures from a provider.

## Known limitations

See [`readme/ROADMAP.rst`](readme/ROADMAP.rst): for now triggering is
always manual (batch processing via cron lands in `18.0.1.1.0`), and
neither the prompt nor the raw response is stored for debugging.

Open any lead or opportunity and click **Analyze with AI** in the header.
This makes a synchronous call to the configured provider — expect a few
seconds' wait, since it is a network request. When it returns, a new entry
appears under the **AI Triage** tab (and in the *AI Suggestions* smart
button) with the summary, detected language, industry, intent and score.

Review the suggestion and click **Accept** to apply the suggested tags (and
the score, if it wasn't already auto-applied) to the lead, or **Discard**
to dismiss it. Leads can be reanalyzed at any time; previous suggestions
are kept as history rather than overwritten, so you can see how the
assessment changed as the lead was updated.

If the call fails — timeout, provider error, invalid response — the lead is
left untouched and a clear error message is shown; nothing partial is
written. The failure is always recorded in *CRM > Configuration > AI
Request Logs* for troubleshooting.

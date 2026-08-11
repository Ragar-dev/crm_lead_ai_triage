# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
{
    "name": "CRM Lead AI Triage",
    "summary": "Suggests a summary, language, industry, intent and score for "
    "CRM leads using an OpenAI-compatible LLM, always reviewable "
    "by a human before it touches the lead",
    "version": "18.0.1.0.0",
    "category": "Sales/CRM",
    "author": "Raúl García Delgado",
    "website": "https://github.com/Ragar-dev/crm_lead_ai_triage",
    "license": "AGPL-3",
    "development_status": "Beta",
    "depends": ["crm"],
    "data": [
        "security/ai_security.xml",
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "views/ai_provider_views.xml",
        "views/ai_request_log_views.xml",
        "views/crm_lead_ai_suggestion_views.xml",
        "views/crm_lead_views.xml",
    ],
    "installable": True,
    "application": False,
}

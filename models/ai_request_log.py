# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

from dateutil.relativedelta import relativedelta

from odoo import fields, models


class AiRequestLog(models.Model):
    _name = "ai.request.log"
    _description = "AI Request Log"
    _order = "create_date desc"

    provider_id = fields.Many2one(
        "ai.provider", required=True, index=True, ondelete="cascade"
    )
    company_id = fields.Many2one(
        related="provider_id.company_id", store=True, index=True
    )
    model = fields.Char(help="LLM model name used for this request.")
    res_model = fields.Char(required=True, index=True)
    res_id = fields.Many2oneReference(
        model_field="res_model", required=True, index=True
    )
    state = fields.Selection(
        selection=[
            ("success", "Success"),
            ("invalid", "Invalid Response"),
            ("error", "Error"),
        ],
        required=True,
    )
    duration_ms = fields.Integer(string="Duration (ms)")
    input_tokens = fields.Integer()
    output_tokens = fields.Integer()
    cost = fields.Float(digits=(16, 6))
    error_message = fields.Char()
    attempt_count = fields.Integer(default=1)

    def _cron_purge_old_logs(self):
        providers = self.env["ai.provider"].with_context(active_test=False).search([])
        for provider in providers:
            deadline = fields.Datetime.now() - relativedelta(
                days=provider.log_retention_days
            )
            self.search(
                [
                    ("provider_id", "=", provider.id),
                    ("create_date", "<", deadline),
                ]
            ).unlink()

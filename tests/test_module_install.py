# Copyright 2026 Raúl García Delgado <ragardelo2000@gmail.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestModuleInstall(TransactionCase):
    """Smoke test: checks that the module ends up installed."""

    def test_module_is_installed(self):
        module = self.env["ir.module.module"].search(
            [("name", "=", "crm_lead_ai_triage")], limit=1
        )
        self.assertTrue(module, "The module does not appear in the module list")
        self.assertEqual(module.state, "installed")

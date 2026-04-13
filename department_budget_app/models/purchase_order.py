from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    department_budget_line_ids = fields.Many2many(
        "department.budget.line",
        "department_budget_line_purchase_order_rel",
        "purchase_order_id",
        "line_id",
        string="Department Budget Lines",
    )

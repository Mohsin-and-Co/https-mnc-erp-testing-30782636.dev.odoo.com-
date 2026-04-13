from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    department_budget_line_ids = fields.Many2many(
        "department.budget.line",
        "department_budget_line_sale_order_rel",
        "sale_order_id",
        "line_id",
        string="Department Budget Lines",
    )

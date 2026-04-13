from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


DEPARTMENT_SELECTION = [
    ("it", "IT Department"),
    ("hr", "HR Department"),
    ("cpdrc", "CPDRC"),
    ("admin", "Administration Department"),
    ("finance", "Accounts & Finance Department"),
]


class DepartmentBudget(models.Model):
    _name = "department.budget"
    _description = "Department Budget"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fiscal_year desc, id desc"

    name = fields.Char(
        string="Budget Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    department_code = fields.Selection(
        DEPARTMENT_SELECTION,
        string="Department",
        required=True,
        tracking=True,
    )
    fiscal_year = fields.Char(
        string="Fiscal Year",
        required=True,
        default=lambda self: str(fields.Date.today().year),
        tracking=True,
    )
    date_from = fields.Date(string="Start Date", required=True)
    date_to = fields.Date(string="End Date", required=True)
    prepared_by_id = fields.Many2one(
        "res.users",
        string="Prepared By",
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
    )
    approved_by_id = fields.Many2one(
        "res.users",
        string="Approved By",
        readonly=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    line_ids = fields.One2many(
        "department.budget.line",
        "budget_id",
        string="Budget Lines",
        copy=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted to Accounts"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        tracking=True,
    )
    submission_date = fields.Date(string="Submission Date", readonly=True)
    approval_date = fields.Date(string="Approval Date", readonly=True)
    total_planned_amount = fields.Monetary(
        string="Total Planned",
        compute="_compute_amounts",
        store=True,
    )
    total_actual_amount = fields.Monetary(
        string="Total Actual",
        compute="_compute_amounts",
        store=True,
    )
    total_variance_amount = fields.Monetary(
        string="Total Variance",
        compute="_compute_amounts",
        store=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    purchase_order_ids = fields.Many2many(
        "purchase.order",
        compute="_compute_related_orders",
        string="Related Purchase Orders",
    )
    sale_order_ids = fields.Many2many(
        "sale.order",
        compute="_compute_related_orders",
        string="Related Sale Orders",
    )
    purchase_order_count = fields.Integer(
        string="Purchase Orders",
        compute="_compute_order_counts",
    )
    sale_order_count = fields.Integer(
        string="Sale Orders",
        compute="_compute_order_counts",
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        (
            "department_fiscal_year_unique",
            "unique(department_code, fiscal_year, company_id)",
            "A budget already exists for this department, fiscal year, and company.",
        )
    ]

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for budget in self:
            if budget.date_from and budget.date_to and budget.date_from > budget.date_to:
                raise ValidationError(_("Start Date must be earlier than End Date."))

    @api.depends("line_ids.planned_amount", "line_ids.actual_amount")
    def _compute_amounts(self):
        for budget in self:
            planned = sum(budget.line_ids.mapped("planned_amount"))
            actual = sum(budget.line_ids.mapped("actual_amount"))
            budget.total_planned_amount = planned
            budget.total_actual_amount = actual
            budget.total_variance_amount = planned - actual

    @api.depends("line_ids.purchase_order_ids", "line_ids.sale_order_ids")
    def _compute_related_orders(self):
        for budget in self:
            budget.purchase_order_ids = budget.line_ids.mapped("purchase_order_ids")
            budget.sale_order_ids = budget.line_ids.mapped("sale_order_ids")

    @api.depends("purchase_order_ids", "sale_order_ids")
    def _compute_order_counts(self):
        for budget in self:
            budget.purchase_order_count = len(budget.purchase_order_ids)
            budget.sale_order_count = len(budget.sale_order_ids)

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = sequence.next_by_code("department.budget") or _("New")
        return super().create(vals_list)

    def _validate_lines_for_submission(self):
        for budget in self:
            if not budget.line_ids:
                raise UserError(_("Please add at least one budget line before submission."))
            if all(line.planned_amount <= 0 for line in budget.line_ids):
                raise UserError(
                    _(
                        "All planned amounts are zero. Set at least one line with a positive planned amount."
                    )
                )

    def action_submit(self):
        for budget in self:
            if budget.state != "draft":
                continue
            budget._validate_lines_for_submission()
            budget.write(
                {
                    "state": "submitted",
                    "submission_date": fields.Date.context_today(self),
                }
            )

    def action_approve(self):
        if not self.env.user.has_group(
            "department_budget_app.group_department_budget_accounts_approver"
        ):
            raise UserError(_("Only Accounts approvers can approve budgets."))
        for budget in self:
            if budget.state != "submitted":
                continue
            budget.write(
                {
                    "state": "approved",
                    "approved_by_id": self.env.user.id,
                    "approval_date": fields.Date.context_today(self),
                }
            )

    def action_reject(self):
        if not self.env.user.has_group(
            "department_budget_app.group_department_budget_accounts_approver"
        ):
            raise UserError(_("Only Accounts approvers can reject budgets."))
        for budget in self:
            if budget.state != "submitted":
                continue
            budget.write({"state": "rejected"})

    def action_reset_to_draft(self):
        for budget in self:
            budget.write(
                {
                    "state": "draft",
                    "approved_by_id": False,
                    "approval_date": False,
                }
            )

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Purchase Orders"),
            "res_model": "purchase.order",
            "view_mode": "tree,form",
            "domain": [("id", "in", self.purchase_order_ids.ids)],
            "context": dict(self.env.context),
        }

    def action_view_sale_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Sale Orders"),
            "res_model": "sale.order",
            "view_mode": "tree,form",
            "domain": [("id", "in", self.sale_order_ids.ids)],
            "context": dict(self.env.context),
        }


class DepartmentBudgetLine(models.Model):
    _name = "department.budget.line"
    _description = "Department Budget Line"
    _order = "id asc"

    budget_id = fields.Many2one(
        "department.budget",
        string="Budget",
        required=True,
        ondelete="cascade",
    )
    department_code = fields.Selection(
        related="budget_id.department_code",
        string="Department",
        store=True,
        readonly=True,
    )
    name = fields.Char(string="Budget Item", required=True)
    account_id = fields.Many2one(
        "account.account",
        string="Account",
        required=True,
        domain="[('deprecated', '=', False)]",
    )
    analytic_account_id = fields.Many2one(
        "account.analytic.account",
        string="Analytic Account",
    )
    planned_amount = fields.Monetary(
        string="Planned Amount",
        required=True,
        default=0.0,
    )
    actual_amount = fields.Monetary(
        string="Actual Amount",
        default=0.0,
    )
    variance_amount = fields.Monetary(
        string="Variance",
        compute="_compute_variance_amount",
        store=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="budget_id.currency_id",
        store=True,
        readonly=True,
    )
    purchase_order_ids = fields.Many2many(
        "purchase.order",
        "department_budget_line_purchase_order_rel",
        "line_id",
        "purchase_order_id",
        string="Linked Purchase Orders",
    )
    sale_order_ids = fields.Many2many(
        "sale.order",
        "department_budget_line_sale_order_rel",
        "line_id",
        "sale_order_id",
        string="Linked Sale Orders",
    )
    notes = fields.Char(string="Line Notes")

    @api.depends("planned_amount", "actual_amount")
    def _compute_variance_amount(self):
        for line in self:
            line.variance_amount = line.planned_amount - line.actual_amount

    @api.constrains("planned_amount", "actual_amount")
    def _check_non_negative_amounts(self):
        for line in self:
            if line.planned_amount < 0 or line.actual_amount < 0:
                raise ValidationError(_("Planned and Actual amounts cannot be negative."))

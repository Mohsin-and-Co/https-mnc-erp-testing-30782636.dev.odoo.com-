{
    "name": "Department Budget Management",
    "version": "17.0.1.0.0",
    "summary": "Department wise budget planning with accounts approval",
    "description": """
Department Budget Management
============================

This module creates a dedicated budget planning app for:
- IT Department
- HR Department
- CPDRC
- Administration Department
- Accounts & Finance Department

Each department can prepare and submit its budget to Accounts for approval.
Budgets are linked with Purchase Orders and Sales Orders for operational
tracking.
    """,
    "category": "Accounting",
    "author": "Mohsin and Co",
    "license": "LGPL-3",
    "depends": [
        "base",
        "mail",
        "account",
        "purchase",
        "sale_management",
    ],
    "data": [
        "security/department_budget_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/department_budget_views.xml",
        "views/purchase_order_views.xml",
        "views/sale_order_views.xml",
    ],
    "application": True,
    "installable": True,
}

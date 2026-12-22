"""Approved plan scope, with delivery status kept explicit for customers."""

PLAN_COMPARISON = (
    {
        "area": "Internal users",
        "basic": "Up to 3, including the owner",
        "pro": "Up to 10, including the owner",
        "status": "Configured plan limits",
    },
    {
        "area": "Invoice limits",
        "basic": "Unlimited; existing limits unchanged",
        "pro": "Unlimited; existing limits unchanged",
        "status": "Implemented",
    },
    {
        "area": "Finance, invoicing and payments",
        "basic": "Included",
        "pro": "Included",
        "status": "Available",
    },
    {
        "area": "Inventory, sales orders and purchasing",
        "basic": "One warehouse, stock counts, receipts, dispatches and purchasing",
        "pro": "All Basic workflows plus multiple warehouses",
        "status": "Available",
    },
    {
        "area": "Roles and permissions",
        "basic": "Owner and Admin",
        "pro": "Owner, Admin, Manager, Staff and Viewer",
        "status": ("Existing roles implemented; department-specific roles planned"),
    },
    {
        "area": "Advanced stock and procurement",
        "basic": "Not included",
        "pro": "Stock transfers, reorder alerts and quick reorder",
        "status": "Stock tools available. Procurement approvals planned",
    },
    {
        "area": "Manufacturing and job costing",
        "basic": "Not included",
        "pro": "Optional, subject to market fit",
        "status": "Planned; optional",
    },
    {
        "area": "Approval workflows",
        "basic": "Handled manually outside the app",
        "pro": "Purchase, discount, expense and document approvals",
        "status": "Workflow engine planned",
    },
    {
        "area": "Notifications and automation",
        "basic": "Existing account and team notifications",
        "pro": "Recurring documents, reminders and status-based workflows",
        "status": "Notifications implemented; automation planned",
    },
    {
        "area": "Reporting",
        "basic": "Standard financial and receivables reports",
        "pro": (
            "Standard reports plus custom dashboards, profitability, "
            "stock aging and operations"
        ),
        "status": "Standard and advanced reports available",
    },
    {
        "area": "Integrations",
        "basic": "Essential integrations",
        "pro": (
            "Accounting, e-commerce, customer payments, shipping "
            "and spreadsheet/BI integrations"
        ),
        "status": "Razorpay subscription setup available; other integrations planned",
    },
    {
        "area": "Data access",
        "basic": "Standard export",
        "pro": "Advanced export, audit explorer and scheduled reports",
        "status": (
            "Standard exports available to both. Advanced report exports on Pro. "
            "Scheduled reports planned"
        ),
    },
    {
        "area": "Support",
        "basic": "Email support",
        "pro": "Priority support and onboarding assistance",
        "status": "Support contact and response policy to be configured",
    },
)

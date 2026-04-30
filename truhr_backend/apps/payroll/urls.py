from django.urls import path

from . import views

app_name = "payroll"

urlpatterns = [
    # Payroll Configuration
    path(
        "configs/",
        views.PayrollConfigListCreateView.as_view(),
        name="config-list",
    ),
    path(
        "configs/<uuid:pk>/",
        views.PayrollConfigDetailView.as_view(),
        name="config-detail",
    ),
    # Tax Brackets
    path(
        "configs/<uuid:config_pk>/tax-brackets/",
        views.TaxBracketListCreateView.as_view(),
        name="tax-bracket-list",
    ),
    path(
        "tax-brackets/<uuid:pk>/",
        views.TaxBracketDetailView.as_view(),
        name="tax-bracket-detail",
    ),
    path(
        "configs/<uuid:config_pk>/seed-ghana-brackets/",
        views.SeedGhanaTaxBracketsView.as_view(),
        name="seed-ghana-brackets",
    ),
    # Salary Structures
    path(
        "salary-structures/",
        views.SalaryStructureListCreateView.as_view(),
        name="salary-structure-list",
    ),
    path(
        "salary-structures/<uuid:pk>/",
        views.SalaryStructureDetailView.as_view(),
        name="salary-structure-detail",
    ),
    # Payroll Runs
    path(
        "runs/",
        views.PayrollRunListCreateView.as_view(),
        name="run-list",
    ),
    path(
        "runs/<uuid:pk>/",
        views.PayrollRunDetailView.as_view(),
        name="run-detail",
    ),
    path(
        "runs/<uuid:pk>/process/",
        views.PayrollRunProcessView.as_view(),
        name="run-process",
    ),
    path(
        "runs/<uuid:pk>/approve/",
        views.PayrollRunApproveView.as_view(),
        name="run-approve",
    ),
    path(
        "runs/<uuid:pk>/mark-paid/",
        views.PayrollRunMarkPaidView.as_view(),
        name="run-mark-paid",
    ),
    path(
        "runs/<uuid:pk>/compliance-export/",
        views.PayrollComplianceExportView.as_view(),
        name="run-compliance-export",
    ),
    # Payslips (admin)
    path(
        "runs/<uuid:run_pk>/payslips/",
        views.PayslipListView.as_view(),
        name="payslip-list",
    ),
    path(
        "payslips/<uuid:pk>/",
        views.PayslipDetailView.as_view(),
        name="payslip-detail",
    ),
    path(
        "payslips/<uuid:pk>/download/",
        views.PayslipDownloadView.as_view(),
        name="payslip-download",
    ),
    # My Payslips (employee self-service)
    path(
        "my-payslips/",
        views.MyPayslipsView.as_view(),
        name="my-payslips",
    ),
    path(
        "my-payslips/<uuid:pk>/",
        views.MyPayslipDetailView.as_view(),
        name="my-payslip-detail",
    ),
    path(
        "my-payslips/<uuid:pk>/download/",
        views.MyPayslipDownloadView.as_view(),
        name="my-payslip-download",
    ),
    # Payroll Calendar
    path(
        "calendar/",
        views.PayrollCalendarListCreateView.as_view(),
        name="calendar-list",
    ),
    path(
        "calendar/<uuid:pk>/",
        views.PayrollCalendarDetailView.as_view(),
        name="calendar-detail",
    ),
    # Bank Details
    path(
        "bank-details/",
        views.BankDetailListCreateView.as_view(),
        name="bank-detail-list",
    ),
    path(
        "bank-details/<uuid:pk>/",
        views.BankDetailDetailView.as_view(),
        name="bank-detail-detail",
    ),
    path(
        "my-bank-details/",
        views.MyBankDetailView.as_view(),
        name="my-bank-detail",
    ),
    # Analytics
    path(
        "analytics/",
        views.PayrollAnalyticsView.as_view(),
        name="analytics",
    ),
]

from django.contrib import admin

from .models import (
    BankDetail,
    Payslip,
    PayrollCalendar,
    PayrollConfig,
    PayrollRun,
    SalaryStructure,
    TaxBracket,
)


class TaxBracketInline(admin.TabularInline):
    model = TaxBracket
    extra = 1
    fields = ["order", "lower_limit", "upper_limit", "rate"]


@admin.register(PayrollConfig)
class PayrollConfigAdmin(admin.ModelAdmin):
    list_display = [
        "name", "currency", "pay_frequency", "pay_day",
        "jurisdiction", "is_active", "organization",
    ]
    list_filter = ["pay_frequency", "jurisdiction", "is_active", "organization"]
    inlines = [TaxBracketInline]


@admin.register(TaxBracket)
class TaxBracketAdmin(admin.ModelAdmin):
    list_display = ["config", "order", "lower_limit", "upper_limit", "rate"]
    list_filter = ["config"]
    ordering = ["config", "order"]


@admin.register(SalaryStructure)
class SalaryStructureAdmin(admin.ModelAdmin):
    list_display = [
        "employee", "basic_salary", "currency",
        "is_ssnit_contributor", "is_tier2_contributor",
        "effective_date", "is_active",
    ]
    list_filter = ["is_active", "config", "organization"]
    search_fields = ["employee__user__first_name", "employee__user__last_name"]


class PayslipInline(admin.TabularInline):
    model = Payslip
    extra = 0
    fields = [
        "employee", "gross_salary", "total_deductions",
        "net_salary", "is_published",
    ]
    readonly_fields = ["gross_salary", "total_deductions", "net_salary"]
    show_change_link = True


@admin.register(PayrollRun)
class PayrollRunAdmin(admin.ModelAdmin):
    list_display = [
        "name", "status", "period_start", "period_end",
        "pay_date", "employee_count", "total_net",
        "processed_by", "organization",
    ]
    list_filter = ["status", "organization"]
    search_fields = ["name"]
    inlines = [PayslipInline]


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = [
        "employee", "payroll_run", "period_start", "period_end",
        "gross_salary", "paye_tax", "total_deductions",
        "net_salary", "is_published",
    ]
    list_filter = ["is_published", "payroll_run", "organization"]
    search_fields = ["employee__user__first_name", "employee__user__last_name"]


@admin.register(PayrollCalendar)
class PayrollCalendarAdmin(admin.ModelAdmin):
    list_display = [
        "label", "period_start", "period_end",
        "pay_date", "is_processed", "config",
    ]
    list_filter = ["is_processed", "config"]


@admin.register(BankDetail)
class BankDetailAdmin(admin.ModelAdmin):
    list_display = [
        "employee", "bank_name", "account_name",
        "account_number", "is_primary",
    ]
    list_filter = ["bank_name", "organization"]
    search_fields = [
        "employee__user__first_name",
        "employee__user__last_name",
        "account_name",
    ]

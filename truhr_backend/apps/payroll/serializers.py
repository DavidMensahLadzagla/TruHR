from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer

from .models import (
    BankDetail,
    Payslip,
    PayrollCalendar,
    PayrollConfig,
    PayrollRun,
    SalaryStructure,
    TaxBracket,
)


# --- Payroll Configuration ---


class TaxBracketSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxBracket
        fields = [
            "id",
            "lower_limit",
            "upper_limit",
            "rate",
            "order",
        ]
        read_only_fields = ["id"]


class PayrollConfigSerializer(serializers.ModelSerializer):
    tax_brackets = TaxBracketSerializer(many=True, read_only=True)

    class Meta:
        model = PayrollConfig
        fields = [
            "id",
            "name",
            "currency",
            "pay_frequency",
            "pay_day",
            "jurisdiction",
            "employer_ssnit_rate",
            "employee_ssnit_rate",
            "employer_tier2_rate",
            "employee_tier2_rate",
            "employer_tier3_rate",
            "employee_tier3_rate",
            "is_active",
            "tax_brackets",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


# --- Salary Structure ---


class SalaryStructureSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    gross_salary = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = SalaryStructure
        fields = [
            "id",
            "employee",
            "employee_name",
            "config",
            "basic_salary",
            "currency",
            "housing_allowance",
            "transport_allowance",
            "meal_allowance",
            "utility_allowance",
            "additional_allowances",
            "additional_deductions",
            "is_ssnit_contributor",
            "is_tier2_contributor",
            "is_tier3_contributor",
            "gross_salary",
            "effective_date",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


# --- Payroll Runs ---


class PayrollRunSerializer(serializers.ModelSerializer):
    processed_by_detail = UserListSerializer(source="processed_by", read_only=True)
    approved_by_detail = UserListSerializer(source="approved_by", read_only=True)

    class Meta:
        model = PayrollRun
        fields = [
            "id",
            "config",
            "name",
            "period_start",
            "period_end",
            "pay_date",
            "status",
            "total_gross",
            "total_net",
            "total_tax",
            "total_employer_cost",
            "employee_count",
            "processed_by",
            "processed_by_detail",
            "processed_at",
            "approved_by",
            "approved_by_detail",
            "approved_at",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "total_gross",
            "total_net",
            "total_tax",
            "total_employer_cost",
            "employee_count",
            "processed_by",
            "processed_at",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        ]


class PayrollRunListSerializer(serializers.ModelSerializer):
    """Lightweight for list views."""

    class Meta:
        model = PayrollRun
        fields = [
            "id",
            "name",
            "period_start",
            "period_end",
            "pay_date",
            "status",
            "total_gross",
            "total_net",
            "employee_count",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


# --- Payslips ---


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    employee_id_str = serializers.CharField(
        source="employee.employee_id", read_only=True
    )

    class Meta:
        model = Payslip
        fields = [
            "id",
            "payroll_run",
            "employee",
            "employee_name",
            "employee_id_str",
            "period_start",
            "period_end",
            "basic_salary",
            "housing_allowance",
            "transport_allowance",
            "meal_allowance",
            "utility_allowance",
            "other_allowances",
            "gross_salary",
            "employee_ssnit",
            "employee_tier2",
            "employee_tier3",
            "taxable_income",
            "paye_tax",
            "other_deductions",
            "total_deductions",
            "net_salary",
            "employer_ssnit",
            "employer_tier2",
            "employer_tier3",
            "total_employer_cost",
            "document_url",
            "currency",
            "is_published",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "basic_salary",
            "housing_allowance",
            "transport_allowance",
            "meal_allowance",
            "utility_allowance",
            "other_allowances",
            "gross_salary",
            "employee_ssnit",
            "employee_tier2",
            "employee_tier3",
            "taxable_income",
            "paye_tax",
            "other_deductions",
            "total_deductions",
            "net_salary",
            "employer_ssnit",
            "employer_tier2",
            "employer_tier3",
            "total_employer_cost",
            "currency",
            "created_at",
        ]


class PayslipListSerializer(serializers.ModelSerializer):
    """Lightweight for list views."""

    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )

    class Meta:
        model = Payslip
        fields = [
            "id",
            "employee",
            "employee_name",
            "period_start",
            "period_end",
            "gross_salary",
            "net_salary",
            "currency",
            "is_published",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


# --- Payroll Calendar ---


class PayrollCalendarSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollCalendar
        fields = [
            "id",
            "config",
            "period_start",
            "period_end",
            "pay_date",
            "label",
            "is_processed",
            "payroll_run",
            "created_at",
        ]
        read_only_fields = ["id", "is_processed", "payroll_run", "created_at"]


# --- Bank Details ---


class BankDetailSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )

    class Meta:
        model = BankDetail
        fields = [
            "id",
            "employee",
            "employee_name",
            "bank_name",
            "branch_name",
            "account_number",
            "account_name",
            "swift_code",
            "mobile_money_provider",
            "mobile_money_number",
            "is_primary",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


# --- Analytics ---


class PayrollAnalyticsSerializer(serializers.Serializer):
    """Serializer for payroll analytics endpoint."""

    total_payroll_runs = serializers.IntegerField()
    total_paid = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_tax_collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_employer_contributions = serializers.DecimalField(max_digits=14, decimal_places=2)
    average_salary = serializers.DecimalField(
        max_digits=12, decimal_places=2, allow_null=True
    )
    employee_count = serializers.IntegerField()
    latest_run = PayrollRunListSerializer(allow_null=True)

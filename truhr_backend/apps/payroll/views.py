import csv
import logging
from decimal import Decimal

from django.db.models import Avg, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager, IsOwnerOrHRAdmin

from .models import (
    BankDetail,
    Payslip,
    PayrollCalendar,
    PayrollConfig,
    PayrollRun,
    SalaryStructure,
    TaxBracket,
)
from .serializers import (
    BankDetailSerializer,
    PayrollAnalyticsSerializer,
    PayrollCalendarSerializer,
    PayrollConfigSerializer,
    PayrollRunListSerializer,
    PayrollRunSerializer,
    PayslipListSerializer,
    PayslipSerializer,
    SalaryStructureSerializer,
    TaxBracketSerializer,
)


# =====================================================================
# Payroll Configuration
# =====================================================================


class PayrollConfigListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PayrollConfig.objects.prefetch_related("tax_brackets").all()
    serializer_class = PayrollConfigSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class PayrollConfigDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = PayrollConfig.objects.prefetch_related("tax_brackets").all()
    serializer_class = PayrollConfigSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# =====================================================================
# Tax Brackets
# =====================================================================


class TaxBracketListCreateView(generics.ListCreateAPIView):
    serializer_class = TaxBracketSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        return TaxBracket.objects.filter(
            config_id=self.kwargs["config_pk"],
            organization=self.request.user.organization,
        )

    def perform_create(self, serializer):
        config = PayrollConfig.objects.get(
            pk=self.kwargs["config_pk"],
            organization=self.request.user.organization,
        )
        serializer.save(organization=self.request.user.organization, config=config)


class TaxBracketDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = TaxBracket.objects.all()
    serializer_class = TaxBracketSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class SeedGhanaTaxBracketsView(APIView):
    """Seed Ghana GRA PAYE tax brackets for a payroll config."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, config_pk):
        org = request.user.organization

        try:
            config = PayrollConfig.objects.get(pk=config_pk, organization=org)
        except PayrollConfig.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payroll config not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Ghana GRA PAYE monthly brackets (2024/2025)
        ghana_brackets = [
            {"lower_limit": 0, "upper_limit": 490, "rate": 0, "order": 1},
            {"lower_limit": 490, "upper_limit": 600, "rate": 5, "order": 2},
            {"lower_limit": 600, "upper_limit": 730, "rate": 10, "order": 3},
            {"lower_limit": 730, "upper_limit": 3896.67, "rate": 17.5, "order": 4},
            {"lower_limit": 3896.67, "upper_limit": 19896.67, "rate": 25, "order": 5},
            {"lower_limit": 19896.67, "upper_limit": 53896.67, "rate": 30, "order": 6},
            {"lower_limit": 53896.67, "upper_limit": None, "rate": 35, "order": 7},
        ]

        # Clear existing brackets for this config
        TaxBracket.objects.filter(config=config).delete()

        brackets = []
        for b in ghana_brackets:
            brackets.append(
                TaxBracket(
                    organization=org,
                    config=config,
                    lower_limit=b["lower_limit"],
                    upper_limit=b["upper_limit"],
                    rate=b["rate"],
                    order=b["order"],
                )
            )
        TaxBracket.objects.bulk_create(brackets)

        return Response(
            {"message": f"Created {len(brackets)} Ghana GRA PAYE tax brackets."},
            status=status.HTTP_201_CREATED,
        )


# =====================================================================
# Salary Structures
# =====================================================================


class SalaryStructureListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = SalaryStructure.objects.select_related(
        "employee__user", "config"
    ).all()
    serializer_class = SalaryStructureSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["employee", "config", "is_active"]


class SalaryStructureDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = SalaryStructure.objects.select_related(
        "employee__user", "config"
    ).all()
    serializer_class = SalaryStructureSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# =====================================================================
# Payroll Runs
# =====================================================================


class PayrollRunListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PayrollRun.objects.select_related(
        "config", "processed_by", "approved_by"
    ).all()
    filterset_fields = ["status", "config"]
    ordering_fields = ["period_start", "created_at"]
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return PayrollRunListSerializer
        return PayrollRunSerializer


class PayrollRunDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = PayrollRun.objects.select_related(
        "config", "processed_by", "approved_by"
    ).all()
    serializer_class = PayrollRunSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


def _calculate_paye(taxable_income, brackets):
    """Calculate Ghana GRA PAYE tax using progressive brackets."""
    tax = Decimal("0.00")
    remaining = taxable_income

    for bracket in brackets:
        if remaining <= 0:
            break

        lower = bracket.lower_limit
        upper = bracket.upper_limit
        rate = bracket.rate / Decimal("100")

        if upper is not None:
            band_width = upper - lower
        else:
            band_width = remaining  # Top bracket — no limit

        taxable_in_band = min(remaining, band_width)
        if taxable_in_band > 0:
            tax += taxable_in_band * rate

        remaining -= band_width if upper else remaining

    return tax.quantize(Decimal("0.01"))


class PayrollRunProcessView(APIView):
    """
    Process a payroll run: calculate all payslips for employees
    with active salary structures under this config.
    """

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        org = request.user.organization

        try:
            run = PayrollRun.objects.get(pk=pk, organization=org)
        except PayrollRun.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payroll run not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if run.status not in ("draft", "processing"):
            return Response(
                {"error": True, "detail": "Only draft payroll runs can be processed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        run.status = "processing"
        run.save(update_fields=["status", "updated_at"])

        config = run.config
        brackets = list(
            TaxBracket.objects.filter(config=config).order_by("order")
        )

        structures = SalaryStructure.objects.filter(
            organization=org,
            config=config,
            is_active=True,
            employee__user__is_active=True,
        ).select_related("employee__user")

        # Delete existing payslips for this run (re-processing)
        Payslip.objects.filter(payroll_run=run).delete()

        total_gross = Decimal("0")
        total_net = Decimal("0")
        total_tax = Decimal("0")
        total_employer_cost = Decimal("0")
        payslips = []

        for structure in structures:
            gross = structure.gross_salary

            # Employee statutory deductions
            emp_ssnit = Decimal("0")
            emp_tier2 = Decimal("0")
            emp_tier3 = Decimal("0")

            if structure.is_ssnit_contributor:
                emp_ssnit = (structure.basic_salary * config.employee_ssnit_rate / 100).quantize(Decimal("0.01"))
            if structure.is_tier2_contributor:
                emp_tier2 = (structure.basic_salary * config.employee_tier2_rate / 100).quantize(Decimal("0.01"))
            if structure.is_tier3_contributor:
                emp_tier3 = (structure.basic_salary * config.employee_tier3_rate / 100).quantize(Decimal("0.01"))

            # Taxable income = gross - employee pension contributions
            taxable = gross - emp_ssnit - emp_tier2 - emp_tier3

            # PAYE
            paye = _calculate_paye(taxable, brackets)

            # Other deductions from salary structure
            other_ded = []
            total_other_ded = Decimal("0")
            for item in (structure.additional_deductions or []):
                amt = Decimal(str(item.get("amount", 0)))
                other_ded.append(item)
                total_other_ded += amt

            total_deductions = emp_ssnit + emp_tier2 + emp_tier3 + paye + total_other_ded
            net = gross - total_deductions

            # Employer contributions
            er_ssnit = Decimal("0")
            er_tier2 = Decimal("0")
            er_tier3 = Decimal("0")

            if structure.is_ssnit_contributor:
                er_ssnit = (structure.basic_salary * config.employer_ssnit_rate / 100).quantize(Decimal("0.01"))
            if structure.is_tier2_contributor:
                er_tier2 = (structure.basic_salary * config.employer_tier2_rate / 100).quantize(Decimal("0.01"))
            if structure.is_tier3_contributor:
                er_tier3 = (structure.basic_salary * config.employer_tier3_rate / 100).quantize(Decimal("0.01"))

            employer_cost = gross + er_ssnit + er_tier2 + er_tier3

            payslips.append(Payslip(
                organization=org,
                payroll_run=run,
                employee=structure.employee,
                period_start=run.period_start,
                period_end=run.period_end,
                basic_salary=structure.basic_salary,
                housing_allowance=structure.housing_allowance,
                transport_allowance=structure.transport_allowance,
                meal_allowance=structure.meal_allowance,
                utility_allowance=structure.utility_allowance,
                other_allowances=structure.additional_allowances or [],
                gross_salary=gross,
                employee_ssnit=emp_ssnit,
                employee_tier2=emp_tier2,
                employee_tier3=emp_tier3,
                taxable_income=taxable,
                paye_tax=paye,
                other_deductions=other_ded,
                total_deductions=total_deductions,
                net_salary=net,
                employer_ssnit=er_ssnit,
                employer_tier2=er_tier2,
                employer_tier3=er_tier3,
                total_employer_cost=employer_cost,
                currency=structure.currency,
            ))

            total_gross += gross
            total_net += net
            total_tax += paye
            total_employer_cost += employer_cost

        Payslip.objects.bulk_create(payslips)

        run.status = "completed"
        run.total_gross = total_gross
        run.total_net = total_net
        run.total_tax = total_tax
        run.total_employer_cost = total_employer_cost
        run.employee_count = len(payslips)
        run.processed_by = request.user
        run.processed_at = timezone.now()
        run.save()

        return Response(PayrollRunSerializer(run).data)


class PayrollRunApproveView(APIView):
    """Approve a completed payroll run."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        org = request.user.organization

        try:
            run = PayrollRun.objects.get(pk=pk, organization=org)
        except PayrollRun.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payroll run not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if run.status != "completed":
            return Response(
                {"error": True, "detail": "Only completed runs can be approved."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        run.status = "approved"
        run.approved_by = request.user
        run.approved_at = timezone.now()
        run.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        return Response(PayrollRunSerializer(run).data)


class PayrollRunMarkPaidView(APIView):
    """Mark an approved payroll run as paid."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        org = request.user.organization

        try:
            run = PayrollRun.objects.get(pk=pk, organization=org)
        except PayrollRun.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payroll run not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if run.status != "approved":
            return Response(
                {"error": True, "detail": "Only approved runs can be marked as paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        run.status = "paid"
        run.save(update_fields=["status", "updated_at"])

        # Publish all payslips so employees can view them
        Payslip.objects.filter(payroll_run=run).update(is_published=True)

        return Response(PayrollRunSerializer(run).data)


# =====================================================================
# Payslips
# =====================================================================


class PayslipListView(generics.ListAPIView):
    """List payslips for a payroll run."""

    serializer_class = PayslipListSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["employee"]

    def get_queryset(self):
        return Payslip.objects.filter(
            payroll_run_id=self.kwargs["run_pk"],
            organization=self.request.user.organization,
        ).select_related("employee__user")


class PayslipDetailView(TenantQuerySetMixin, generics.RetrieveAPIView):
    queryset = Payslip.objects.select_related(
        "employee__user", "payroll_run"
    ).all()
    serializer_class = PayslipSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]


class MyPayslipsView(generics.ListAPIView):
    """List published payslips for the current user."""

    serializer_class = PayslipListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Payslip.objects.filter(
            employee__user=self.request.user,
            organization=self.request.user.organization,
            is_published=True,
        ).select_related("employee__user").order_by("-period_start")


class MyPayslipDetailView(generics.RetrieveAPIView):
    """View a single published payslip (employee's own)."""

    serializer_class = PayslipSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Payslip.objects.filter(
            employee__user=self.request.user,
            organization=self.request.user.organization,
            is_published=True,
        ).select_related("employee__user", "payroll_run")


# =====================================================================
# Payroll Calendar
# =====================================================================


class PayrollCalendarListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PayrollCalendar.objects.select_related("config", "payroll_run").all()
    serializer_class = PayrollCalendarSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["config", "is_processed"]
    ordering_fields = ["period_start"]


class PayrollCalendarDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = PayrollCalendar.objects.select_related("config").all()
    serializer_class = PayrollCalendarSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# =====================================================================
# Bank Details
# =====================================================================


class BankDetailListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = BankDetail.objects.select_related("employee__user").all()
    serializer_class = BankDetailSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["employee"]


class BankDetailDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = BankDetail.objects.select_related("employee__user").all()
    serializer_class = BankDetailSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class MyBankDetailView(APIView):
    """View/update own bank details."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        try:
            detail = BankDetail.objects.select_related("employee__user").get(
                employee__user=request.user,
                organization=request.user.organization,
            )
        except BankDetail.DoesNotExist:
            return Response(
                {"error": True, "detail": "No bank details found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(BankDetailSerializer(detail).data)


# =====================================================================
# Payroll Analytics
# =====================================================================


class PayrollAnalyticsView(APIView):
    """Payroll analytics dashboard."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get(self, request):
        org = request.user.organization

        paid_runs = PayrollRun.objects.filter(organization=org, status="paid")
        total_runs = paid_runs.count()
        totals = paid_runs.aggregate(
            total_paid=Sum("total_net"),
            total_tax=Sum("total_tax"),
            total_employer=Sum("total_employer_cost"),
        )

        avg_salary = SalaryStructure.objects.filter(
            organization=org, is_active=True
        ).aggregate(avg=Avg("basic_salary"))["avg"]

        employee_count = SalaryStructure.objects.filter(
            organization=org, is_active=True
        ).count()

        latest_run = PayrollRun.objects.filter(
            organization=org
        ).order_by("-period_start").first()

        data = {
            "total_payroll_runs": total_runs,
            "total_paid": totals["total_paid"] or 0,
            "total_tax_collected": totals["total_tax"] or 0,
            "total_employer_contributions": totals["total_employer"] or 0,
            "average_salary": avg_salary,
            "employee_count": employee_count,
            "latest_run": latest_run,
        }

        serializer = PayrollAnalyticsSerializer(data)
        return Response(serializer.data)


# =====================================================================
# Payslip PDF Download
# =====================================================================


class PayslipDownloadView(APIView):
    """
    Download a payslip as a PDF (admin / manager access).
    GET /api/v1/payroll/payslips/{pk}/download/
    """

    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get(self, request, pk):
        from .utils import generate_payslip_pdf

        org = request.user.organization
        try:
            payslip = (
                Payslip.objects.select_related(
                    "employee__user",
                    "employee__department",
                    "organization",
                    "payroll_run",
                )
                .get(pk=pk, organization=org)
            )
        except Payslip.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payslip not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            pdf_bytes = generate_payslip_pdf(payslip)
        except Exception:
            logger.exception("Failed to generate payslip PDF for payslip %s", pk)
            return Response(
                {"error": True, "detail": "PDF generation failed."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        filename = (
            f"payslip_{payslip.employee.employee_id or payslip.employee_id}"
            f"_{payslip.period_start.strftime('%Y-%m')}.pdf"
        )
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class MyPayslipDownloadView(APIView):
    """
    Download the current employee's own payslip as a PDF.
    GET /api/v1/payroll/my-payslips/{pk}/download/
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        from .utils import generate_payslip_pdf

        try:
            payslip = (
                Payslip.objects.select_related(
                    "employee__user",
                    "employee__department",
                    "organization",
                    "payroll_run",
                )
                .get(
                    pk=pk,
                    employee__user=request.user,
                    organization=request.user.organization,
                    is_published=True,
                )
            )
        except Payslip.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payslip not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            pdf_bytes = generate_payslip_pdf(payslip)
        except Exception:
            logger.exception("Failed to generate payslip PDF for payslip %s", pk)
            return Response(
                {"error": True, "detail": "PDF generation failed."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        filename = (
            f"payslip_{payslip.period_start.strftime('%Y-%m')}.pdf"
        )
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


# =====================================================================
# Payroll Compliance Export (CSV)
# =====================================================================


class PayrollComplianceExportView(APIView):
    """
    Export a payroll run's payslip data as a CSV file for statutory
    reporting (SSNIT, PAYE, Tier 2/3 returns).
    GET /api/v1/payroll/runs/{pk}/compliance-export/
    """

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get(self, request, pk):
        import io

        org = request.user.organization
        try:
            run = PayrollRun.objects.get(pk=pk, organization=org)
        except PayrollRun.DoesNotExist:
            return Response(
                {"error": True, "detail": "Payroll run not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if run.status not in ("completed", "approved", "paid"):
            return Response(
                {
                    "error": True,
                    "detail": "Compliance export is only available for completed, approved, or paid runs.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        payslips = (
            Payslip.objects.filter(payroll_run=run, organization=org)
            .select_related("employee__user", "employee__department")
            .order_by("employee__employee_id")
        )

        output = io.StringIO()
        writer = csv.writer(output)

        # Header row
        writer.writerow([
            "Employee ID",
            "Employee Name",
            "Department",
            "Currency",
            "Basic Salary",
            "Housing Allowance",
            "Transport Allowance",
            "Meal Allowance",
            "Utility Allowance",
            "Gross Salary",
            "Employee SSNIT (Tier 1)",
            "Employer SSNIT (Tier 1)",
            "Employee Tier 2",
            "Employer Tier 2",
            "Employee Tier 3",
            "Employer Tier 3",
            "Taxable Income",
            "PAYE Tax",
            "Total Deductions",
            "Net Salary",
            "Total Employer Cost",
        ])

        for ps in payslips:
            employee = ps.employee
            user = employee.user
            dept = employee.department.name if employee.department else ""
            writer.writerow([
                employee.employee_id,
                user.get_full_name() or str(user),
                dept,
                ps.currency,
                ps.basic_salary,
                ps.housing_allowance,
                ps.transport_allowance,
                ps.meal_allowance,
                ps.utility_allowance,
                ps.gross_salary,
                ps.employee_ssnit,
                ps.employer_ssnit,
                ps.employee_tier2,
                ps.employer_tier2,
                ps.employee_tier3,
                ps.employer_tier3,
                ps.taxable_income,
                ps.paye_tax,
                ps.total_deductions,
                ps.net_salary,
                ps.total_employer_cost,
            ])

        filename = (
            f"compliance_{run.name.replace(' ', '_')}_{run.period_start}.csv"
        )
        response = HttpResponse(output.getvalue(), content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

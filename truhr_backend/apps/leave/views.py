from datetime import date

from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager

from .models import (
    AttendanceRecord,
    Holiday,
    LeaveApproval,
    LeaveBalance,
    LeavePolicy,
    LeaveRequest,
    LeaveType,
)
from .serializers import (
    AttendanceRecordSerializer,
    HolidaySerializer,
    LeaveApprovalActionSerializer,
    LeaveBalanceSerializer,
    LeavePolicySerializer,
    LeaveRequestCreateSerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
    TeamCalendarSerializer,
)


# --- Leave Types ---


class LeaveTypeListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    filterset_fields = ["is_active", "is_paid"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class LeaveTypeDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Leave Policies ---


class LeavePolicyListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = LeavePolicy.objects.select_related("leave_type").all()
    serializer_class = LeavePolicySerializer
    filterset_fields = ["is_active", "leave_type"]
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class LeavePolicyDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = LeavePolicy.objects.select_related("leave_type").all()
    serializer_class = LeavePolicySerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Leave Balances ---


class LeaveBalanceListView(generics.ListAPIView):
    """List leave balances for a specific employee or the current user."""

    serializer_class = LeaveBalanceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        org = self.request.user.organization
        employee_id = self.request.query_params.get("employee_id")
        year = self.request.query_params.get("year", date.today().year)

        qs = LeaveBalance.objects.filter(organization=org, year=year).select_related(
            "leave_type"
        )

        if employee_id:
            # HR can view any employee's balance
            if self.request.user.role in ("super_admin", "hr_admin"):
                return qs.filter(employee__id=employee_id)
            # Others can only view their own
            return qs.filter(employee__user=self.request.user)

        # Default: return current user's balances
        return qs.filter(employee__user=self.request.user)


# --- Leave Requests ---


class LeaveRequestListView(TenantQuerySetMixin, generics.ListAPIView):
    """List leave requests. Employees see their own; managers see their team's; HR sees all."""

    queryset = LeaveRequest.objects.select_related(
        "employee__user", "leave_type", "approved_by"
    ).prefetch_related("approvals__approver").all()
    serializer_class = LeaveRequestSerializer
    filterset_fields = ["status", "leave_type", "employee"]
    ordering_fields = ["start_date", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user

        if user.role in ("super_admin", "hr_admin"):
            return qs
        elif user.role == "manager":
            # Manager sees own + direct reports' requests
            return qs.filter(
                Q(employee__user=user) | Q(employee__reports_to=user)
            )
        else:
            # Employee sees only own requests
            return qs.filter(employee__user=user)


class LeaveRequestCreateView(APIView):
    """Submit a new leave request."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = LeaveRequestCreateSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        from apps.employees.models import EmployeeProfile

        try:
            employee = EmployeeProfile.objects.get(
                user=request.user,
                organization=request.user.organization,
            )
        except EmployeeProfile.DoesNotExist:
            return Response(
                {"error": True, "detail": "Employee profile not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        leave_request = LeaveRequest.objects.create(
            organization=request.user.organization,
            employee=employee,
            **serializer.validated_data,
        )

        # Create approval chain — first level is direct manager
        if employee.reports_to:
            LeaveApproval.objects.create(
                organization=request.user.organization,
                leave_request=leave_request,
                approver=employee.reports_to,
                level=1,
            )

        # Update pending days on balance
        try:
            balance = LeaveBalance.objects.get(
                employee=employee,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
            )
            balance.pending_days += leave_request.days_requested
            balance.save(update_fields=["pending_days", "updated_at"])
        except LeaveBalance.DoesNotExist:
            pass

        return Response(
            LeaveRequestSerializer(leave_request).data,
            status=status.HTTP_201_CREATED,
        )


class LeaveRequestDetailView(TenantQuerySetMixin, generics.RetrieveAPIView):
    queryset = LeaveRequest.objects.select_related(
        "employee__user", "leave_type", "approved_by"
    ).prefetch_related("approvals__approver").all()
    serializer_class = LeaveRequestSerializer


class LeaveRequestApproveView(APIView):
    """Approve a leave request."""

    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        serializer = LeaveApprovalActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequest.objects.get(
                pk=pk,
                organization=request.user.organization,
                status="pending",
            )
        except LeaveRequest.DoesNotExist:
            return Response(
                {"error": True, "detail": "Leave request not found or not pending."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Find the pending approval for this approver
        try:
            approval = LeaveApproval.objects.get(
                leave_request=leave_request,
                approver=request.user,
                status="pending",
            )
        except LeaveApproval.DoesNotExist:
            return Response(
                {"error": True, "detail": "You are not an approver for this request."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Approve
        approval.status = "approved"
        approval.comments = serializer.validated_data.get("comments", "")
        approval.decided_at = timezone.now()
        approval.save()

        # Check if all levels are approved
        pending_approvals = leave_request.approvals.filter(status="pending").count()
        if pending_approvals == 0:
            leave_request.status = "approved"
            leave_request.approved_by = request.user
            leave_request.approved_at = timezone.now()
            leave_request.save()

            # Update balance: move from pending to used
            try:
                balance = LeaveBalance.objects.get(
                    employee=leave_request.employee,
                    leave_type=leave_request.leave_type,
                    year=leave_request.start_date.year,
                )
                balance.pending_days -= leave_request.days_requested
                balance.used_days += leave_request.days_requested
                balance.save(update_fields=["pending_days", "used_days", "updated_at"])
            except LeaveBalance.DoesNotExist:
                pass

        return Response(LeaveRequestSerializer(leave_request).data)


class LeaveRequestRejectView(APIView):
    """Reject a leave request."""

    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        serializer = LeaveApprovalActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequest.objects.get(
                pk=pk,
                organization=request.user.organization,
                status="pending",
            )
        except LeaveRequest.DoesNotExist:
            return Response(
                {"error": True, "detail": "Leave request not found or not pending."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            approval = LeaveApproval.objects.get(
                leave_request=leave_request,
                approver=request.user,
                status="pending",
            )
        except LeaveApproval.DoesNotExist:
            return Response(
                {"error": True, "detail": "You are not an approver for this request."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Reject
        approval.status = "rejected"
        approval.comments = serializer.validated_data.get("comments", "")
        approval.decided_at = timezone.now()
        approval.save()

        leave_request.status = "rejected"
        leave_request.rejection_reason = serializer.validated_data.get(
            "rejection_reason", ""
        )
        leave_request.save()

        # Return pending days to balance
        try:
            balance = LeaveBalance.objects.get(
                employee=leave_request.employee,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
            )
            balance.pending_days -= leave_request.days_requested
            balance.save(update_fields=["pending_days", "updated_at"])
        except LeaveBalance.DoesNotExist:
            pass

        return Response(LeaveRequestSerializer(leave_request).data)


class LeaveRequestCancelView(APIView):
    """Cancel own leave request (employee only, while still pending)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            leave_request = LeaveRequest.objects.get(
                pk=pk,
                employee__user=request.user,
                organization=request.user.organization,
            )
        except LeaveRequest.DoesNotExist:
            return Response(
                {"error": True, "detail": "Leave request not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if leave_request.status not in ("pending", "approved"):
            return Response(
                {"error": True, "detail": "Only pending or approved requests can be cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_status = leave_request.status
        leave_request.status = "cancelled"
        leave_request.save()

        # Return days to balance
        try:
            balance = LeaveBalance.objects.get(
                employee=leave_request.employee,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
            )
            if old_status == "pending":
                balance.pending_days -= leave_request.days_requested
            elif old_status == "approved":
                balance.used_days -= leave_request.days_requested
            balance.save(update_fields=["pending_days", "used_days", "updated_at"])
        except LeaveBalance.DoesNotExist:
            pass

        return Response(LeaveRequestSerializer(leave_request).data)


# --- Team Calendar ---


class TeamCalendarView(APIView):
    """Returns leave events for a team calendar view."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        org = request.user.organization
        month = request.query_params.get("month")  # Format: YYYY-MM
        if not month:
            month = date.today().strftime("%Y-%m")

        year, m = month.split("-")
        start = date(int(year), int(m), 1)
        if int(m) == 12:
            end = date(int(year) + 1, 1, 1)
        else:
            end = date(int(year), int(m) + 1, 1)

        requests = LeaveRequest.objects.filter(
            organization=org,
            status__in=["approved", "pending"],
            start_date__lt=end,
            end_date__gte=start,
        ).select_related("employee__user", "leave_type")

        events = []
        for lr in requests:
            events.append(
                {
                    "employee_id": lr.employee.id,
                    "employee_name": lr.employee.user.full_name,
                    "avatar_url": lr.employee.avatar_url,
                    "leave_type": lr.leave_type.name,
                    "leave_type_color": lr.leave_type.color,
                    "start_date": lr.start_date,
                    "end_date": lr.end_date,
                    "status": lr.status,
                }
            )

        serializer = TeamCalendarSerializer(events, many=True)
        return Response(serializer.data)


# --- Holidays ---


class HolidayListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
    filterset_fields = ["is_active", "location"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class HolidayDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Holiday.objects.all()
    serializer_class = HolidaySerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# --- Attendance ---


class AttendanceRecordListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = AttendanceRecord.objects.select_related("employee__user").all()
    serializer_class = AttendanceRecordSerializer
    filterset_fields = ["status", "date", "employee"]
    ordering_fields = ["date"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        from apps.employees.models import EmployeeProfile

        employee = EmployeeProfile.objects.get(
            user=self.request.user,
            organization=self.request.user.organization,
        )
        serializer.save(
            organization=self.request.user.organization,
            employee=employee,
        )


class AttendanceRecordDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = AttendanceRecord.objects.select_related("employee__user").all()
    serializer_class = AttendanceRecordSerializer
    permission_classes = [permissions.IsAuthenticated]


class ClockInView(APIView):
    """Clock in for today."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        from apps.employees.models import EmployeeProfile

        try:
            employee = EmployeeProfile.objects.get(
                user=request.user,
                organization=request.user.organization,
            )
        except EmployeeProfile.DoesNotExist:
            return Response(
                {"error": True, "detail": "Employee profile not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        today = date.today()
        record, created = AttendanceRecord.objects.get_or_create(
            employee=employee,
            date=today,
            organization=request.user.organization,
            defaults={"clock_in": timezone.now(), "status": "present"},
        )

        if not created and record.clock_in:
            return Response(
                {"error": True, "detail": "Already clocked in today."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        elif not created:
            record.clock_in = timezone.now()
            record.status = "present"
            record.save(update_fields=["clock_in", "status", "updated_at"])

        return Response(AttendanceRecordSerializer(record).data)


class ClockOutView(APIView):
    """Clock out for today."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        from apps.employees.models import EmployeeProfile

        try:
            employee = EmployeeProfile.objects.get(
                user=request.user,
                organization=request.user.organization,
            )
        except EmployeeProfile.DoesNotExist:
            return Response(
                {"error": True, "detail": "Employee profile not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        today = date.today()
        try:
            record = AttendanceRecord.objects.get(
                employee=employee,
                date=today,
                organization=request.user.organization,
            )
        except AttendanceRecord.DoesNotExist:
            return Response(
                {"error": True, "detail": "No clock-in record for today."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if record.clock_out:
            return Response(
                {"error": True, "detail": "Already clocked out today."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        record.clock_out = timezone.now()
        record.save(update_fields=["clock_out", "updated_at"])
        return Response(AttendanceRecordSerializer(record).data)

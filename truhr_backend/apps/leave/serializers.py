from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer

from .models import (
    AttendanceRecord,
    Holiday,
    LeaveApproval,
    LeaveBalance,
    LeavePolicy,
    LeaveRequest,
    LeaveType,
)


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = [
            "id",
            "name",
            "code",
            "description",
            "color",
            "is_paid",
            "requires_approval",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class LeavePolicySerializer(serializers.ModelSerializer):
    leave_type_detail = LeaveTypeSerializer(source="leave_type", read_only=True)

    class Meta:
        model = LeavePolicy
        fields = [
            "id",
            "leave_type",
            "leave_type_detail",
            "name",
            "days_per_year",
            "accrual_frequency",
            "max_consecutive_days",
            "min_days_per_request",
            "advance_notice_days",
            "carry_over_policy",
            "max_carry_over_days",
            "applicable_employment_types",
            "applicable_departments",
            "waiting_period_days",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_detail = LeaveTypeSerializer(source="leave_type", read_only=True)
    available_days = serializers.DecimalField(
        max_digits=5, decimal_places=1, read_only=True
    )

    class Meta:
        model = LeaveBalance
        fields = [
            "id",
            "leave_type",
            "leave_type_detail",
            "year",
            "entitled_days",
            "accrued_days",
            "used_days",
            "pending_days",
            "carried_over_days",
            "available_days",
        ]
        read_only_fields = ["id"]


class LeaveApprovalSerializer(serializers.ModelSerializer):
    approver_detail = UserListSerializer(source="approver", read_only=True)

    class Meta:
        model = LeaveApproval
        fields = [
            "id",
            "approver",
            "approver_detail",
            "level",
            "status",
            "comments",
            "decided_at",
        ]
        read_only_fields = ["id", "decided_at"]


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    leave_type_detail = LeaveTypeSerializer(source="leave_type", read_only=True)
    approved_by_detail = UserListSerializer(source="approved_by", read_only=True)
    approvals = LeaveApprovalSerializer(many=True, read_only=True)

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "employee",
            "employee_name",
            "leave_type",
            "leave_type_detail",
            "start_date",
            "end_date",
            "days_requested",
            "is_half_day",
            "half_day_period",
            "reason",
            "status",
            "approved_by",
            "approved_by_detail",
            "approved_at",
            "rejection_reason",
            "attachment_url",
            "approvals",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "approved_by",
            "approved_at",
            "rejection_reason",
            "created_at",
            "updated_at",
        ]


class LeaveRequestCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a leave request with comprehensive validation."""

    class Meta:
        model = LeaveRequest
        fields = [
            "leave_type",
            "start_date",
            "end_date",
            "days_requested",
            "is_half_day",
            "half_day_period",
            "reason",
            "attachment_url",
        ]

    def validate(self, data):
        from datetime import date, timedelta

        from apps.employees.models import EmployeeProfile

        request = self.context.get("request")

        if data["start_date"] > data["end_date"]:
            raise serializers.ValidationError(
                {"end_date": "End date must be after start date."}
            )
        if data.get("is_half_day") and data["days_requested"] != 0.5:
            raise serializers.ValidationError(
                {"days_requested": "Half-day requests must be 0.5 days."}
            )

        if not request:
            return data

        user = request.user

        try:
            employee = EmployeeProfile.objects.get(
                user=user, organization=user.organization
            )
        except EmployeeProfile.DoesNotExist:
            raise serializers.ValidationError(
                {"non_field_errors": ["Employee profile not found."]}
            )

        leave_type = data["leave_type"]

        # --- Check for overlapping leave requests ---
        overlapping = LeaveRequest.objects.filter(
            employee=employee,
            status__in=["pending", "approved"],
            start_date__lte=data["end_date"],
            end_date__gte=data["start_date"],
        ).exists()
        if overlapping:
            raise serializers.ValidationError(
                {"non_field_errors": ["You already have a leave request overlapping these dates."]}
            )

        # --- Check policy rules ---
        policy = LeavePolicy.objects.filter(
            organization=user.organization,
            leave_type=leave_type,
            is_active=True,
        ).first()

        if policy:
            # Advance notice check
            if policy.advance_notice_days > 0:
                days_until_start = (data["start_date"] - date.today()).days
                if days_until_start < policy.advance_notice_days:
                    raise serializers.ValidationError(
                        {"start_date": f"This leave type requires at least {policy.advance_notice_days} days advance notice."}
                    )

            # Max consecutive days check
            if policy.max_consecutive_days and data["days_requested"] > policy.max_consecutive_days:
                raise serializers.ValidationError(
                    {"days_requested": f"Maximum {policy.max_consecutive_days} consecutive days allowed for this leave type."}
                )

            # Min days per request check
            if data["days_requested"] < float(policy.min_days_per_request):
                raise serializers.ValidationError(
                    {"days_requested": f"Minimum {policy.min_days_per_request} days per request for this leave type."}
                )

            # Waiting period check
            if policy.waiting_period_days > 0 and employee.hire_date:
                days_employed = (date.today() - employee.hire_date).days
                if days_employed < policy.waiting_period_days:
                    remaining = policy.waiting_period_days - days_employed
                    raise serializers.ValidationError(
                        {"non_field_errors": [f"You must complete a {policy.waiting_period_days}-day waiting period before using this leave type. {remaining} days remaining."]}
                    )

        # --- Check sufficient balance ---
        try:
            balance = LeaveBalance.objects.get(
                employee=employee,
                leave_type=leave_type,
                year=data["start_date"].year,
            )
            if balance.available_days < data["days_requested"]:
                raise serializers.ValidationError(
                    {"days_requested": f"Insufficient leave balance. Available: {balance.available_days} days."}
                )
        except LeaveBalance.DoesNotExist:
            raise serializers.ValidationError(
                {"leave_type": "No leave balance found for this leave type and year. Contact HR."}
            )

        return data


class LeaveApprovalActionSerializer(serializers.Serializer):
    """Serializer for approve/reject actions."""

    comments = serializers.CharField(required=False, default="")
    rejection_reason = serializers.CharField(required=False, default="")


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = [
            "id",
            "name",
            "date",
            "is_recurring",
            "location",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    total_hours = serializers.DecimalField(
        max_digits=5, decimal_places=2, read_only=True
    )

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "employee",
            "employee_name",
            "date",
            "status",
            "clock_in",
            "clock_out",
            "break_duration_minutes",
            "overtime_hours",
            "overtime_approved",
            "overtime_approved_by",
            "notes",
            "total_hours",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class TeamCalendarSerializer(serializers.Serializer):
    """Serializer for the team calendar view (who's out)."""

    employee_id = serializers.UUIDField()
    employee_name = serializers.CharField()
    avatar_url = serializers.URLField(allow_blank=True)
    leave_type = serializers.CharField()
    leave_type_color = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    status = serializers.CharField()

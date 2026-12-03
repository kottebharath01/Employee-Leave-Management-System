from django.contrib import admin

from approvals.models import ApprovalHistory


@admin.register(ApprovalHistory)
class ApprovalHistoryAdmin(admin.ModelAdmin):
    list_display = ("leave_request", "approver", "action", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("approver__email", "leave_request__employee__email", "comment")
    readonly_fields = ("leave_request", "approver", "action", "comment", "created_at")
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

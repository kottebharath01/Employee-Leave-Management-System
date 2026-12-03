from accounts.models import EmployeeRole

HR_VIEW_ALL_ROLES = frozenset(
    {
        EmployeeRole.HR_ASSOCIATE,
        EmployeeRole.HR_EXECUTIVE,
        EmployeeRole.HR_MANAGER,
        EmployeeRole.HR_DIRECTOR,
        EmployeeRole.ADMIN,
    }
)

OUT_OF_TEAM_APPROVER_ROLES = frozenset(
    {
        EmployeeRole.HR_DIRECTOR,
        EmployeeRole.ADMIN,
    }
)

ADMIN_ROLES = frozenset(
    {
        EmployeeRole.ADMIN,
    }
)

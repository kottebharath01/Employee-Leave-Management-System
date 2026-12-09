import { useAuth } from '../context/AuthContext';

export default function DashboardPage() {
  const { user } = useAuth();
  const fullName = `${user.first_name} ${user.last_name}`;
  const managerName = user.manager ? user.manager.name : 'None';

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Welcome back, {fullName}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          {user.role} &middot; {user.department} &middot; Manager: {managerName}
        </p>
      </div>

      <div className="bg-white rounded-card border border-slate-200 p-6 space-y-4">
        <h2 className="text-base font-semibold text-slate-900">
          Dashboard placeholder
        </h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
          <div>
            <dt className="text-slate-500">Name</dt>
            <dd className="mt-0.5 font-medium text-slate-900">{fullName}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Employee code</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {user.employee_code}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Role</dt>
            <dd className="mt-0.5 font-medium text-slate-900">{user.role}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Department</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {user.department}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Manager</dt>
            <dd className="mt-0.5 font-medium text-slate-900">{managerName}</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}

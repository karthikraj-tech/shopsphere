import { NavLink, Outlet } from "react-router-dom";

const ADMIN_LINKS = [
  { to: "/admin", label: "Products", end: true },
  { to: "/admin/categories", label: "Categories" },
  { to: "/admin/low-stock", label: "Low Stock" },
  { to: "/admin/orders", label: "Orders" },
  { to: "/admin/audit-logs", label: "Audit Log" },
];

export default function AdminLayout() {
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-slate-200 pb-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Panel</h1>
          <p className="text-sm text-slate-600">
            Manage catalog, inventory, customer orders, and audit history.
          </p>
        </div>

        <nav
          aria-label="Admin sections"
          className="flex flex-wrap gap-2"
        >
          {ADMIN_LINKS.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
      </div>

      <Outlet />
    </div>
  );
}

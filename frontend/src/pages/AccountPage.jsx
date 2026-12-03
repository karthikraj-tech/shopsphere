import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function AccountPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const [checking, setChecking] = useState(false);

  async function handleVerifySession() {
    setChecking(true);
    try {
      const updated = await refreshUser();
      if (updated) {
        showToast("Session is valid.", "success");
      }
    } finally {
      setChecking(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-semibold text-slate-900">My Account</h1>
        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex justify-between border-b border-slate-100 pb-2">
            <dt className="text-slate-500">Name</dt>
            <dd className="font-medium text-slate-900">{user.name}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-100 pb-2">
            <dt className="text-slate-500">Email</dt>
            <dd className="font-medium text-slate-900">{user.email}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-100 pb-2">
            <dt className="text-slate-500">Role</dt>
            <dd className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-800">
              {user.role}
            </dd>
          </div>
        </dl>

        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            to="/orders"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            My Orders
          </Link>
          <Link
            to="/account/addresses"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            Saved Addresses
          </Link>
          <button
            type="button"
            disabled={checking}
            onClick={handleVerifySession}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-60"
          >
            {checking ? "Verifying..." : "Verify Session"}
          </button>
        </div>
      </div>
    </div>
  );
}

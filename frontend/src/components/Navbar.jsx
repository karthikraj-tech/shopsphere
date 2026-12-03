import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";

export default function Navbar() {
  const { user, isAuthenticated, isAdmin, logout } = useAuth();
  const { itemCount } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  async function handleLogout() {
    await logout();
    setMenuOpen(false);
    showToast("Signed out.", "info");
    navigate("/login");
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-3">
        <Link
          to="/"
          className="text-xl font-bold tracking-tight text-indigo-600"
          onClick={() => setMenuOpen(false)}
        >
          ShopSphere
        </Link>

        <div className="flex items-center gap-2 sm:hidden">
          <Link
            to="/cart"
            onClick={() => setMenuOpen(false)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-slate-700"
          >
            Cart
            {itemCount > 0 && (
              <span className="rounded-full bg-indigo-600 px-1.5 py-0.5 text-xs font-semibold text-white">
                {itemCount}
              </span>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            aria-expanded={menuOpen}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700"
          >
            {menuOpen ? "Close" : "Menu"}
          </button>
        </div>

        <nav className="hidden items-center gap-4 text-sm sm:flex">
          <Link to="/products" className="font-medium text-slate-700 hover:text-indigo-600">
            Catalog
          </Link>
          <Link
            to="/cart"
            className="inline-flex items-center gap-1.5 font-medium text-slate-700 hover:text-indigo-600"
          >
            <span>Cart</span>
            {itemCount > 0 && (
              <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-xs font-semibold text-white">
                {itemCount}
              </span>
            )}
          </Link>

          {isAuthenticated ? (
            <>
              <Link to="/orders" className="font-medium text-slate-700 hover:text-indigo-600">
                My Orders
              </Link>
              <Link to="/account" className="font-medium text-slate-700 hover:text-indigo-600">
                {user.name}
              </Link>
              {isAdmin && (
                <Link
                  to="/admin"
                  className="rounded-lg bg-indigo-50 px-2.5 py-1 font-medium text-indigo-700 hover:bg-indigo-100"
                >
                  Admin
                </Link>
              )}
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-100"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="font-medium text-slate-700 hover:text-indigo-600">
                Login
              </Link>
              <Link
                to="/register"
                className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700"
              >
                Register
              </Link>
            </>
          )}
        </nav>
      </div>

      {menuOpen && (
        <nav className="flex flex-col gap-2 border-t border-slate-200 bg-white px-4 py-3 text-sm sm:hidden">
          <Link
            to="/products"
            onClick={() => setMenuOpen(false)}
            className="rounded-md py-1.5 font-medium text-slate-700"
          >
            Catalog
          </Link>
          {isAuthenticated ? (
            <>
              <Link
                to="/orders"
                onClick={() => setMenuOpen(false)}
                className="rounded-md py-1.5 font-medium text-slate-700"
              >
                My Orders
              </Link>
              <Link
                to="/account/addresses"
                onClick={() => setMenuOpen(false)}
                className="rounded-md py-1.5 font-medium text-slate-700"
              >
                Saved Addresses
              </Link>
              <Link
                to="/account"
                onClick={() => setMenuOpen(false)}
                className="rounded-md py-1.5 font-medium text-slate-700"
              >
                Account ({user.name})
              </Link>
              {isAdmin && (
                <Link
                  to="/admin"
                  onClick={() => setMenuOpen(false)}
                  className="rounded-md py-1.5 font-medium text-indigo-700"
                >
                  Admin Panel
                </Link>
              )}
              <button
                type="button"
                onClick={handleLogout}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-left font-medium text-slate-700"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                onClick={() => setMenuOpen(false)}
                className="rounded-md py-1.5 font-medium text-slate-700"
              >
                Login
              </Link>
              <Link
                to="/register"
                onClick={() => setMenuOpen(false)}
                className="rounded-lg bg-indigo-600 px-3 py-2 text-center font-medium text-white"
              >
                Register
              </Link>
            </>
          )}
        </nav>
      )}
    </header>
  );
}

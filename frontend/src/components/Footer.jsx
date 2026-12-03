import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-slate-600 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="font-semibold text-slate-900">ShopSphere</span> — Simple,
          reliable online shopping.
        </div>
        <div className="flex flex-wrap gap-4">
          <Link to="/products" className="hover:text-indigo-600">
            Catalog
          </Link>
          <Link to="/cart" className="hover:text-indigo-600">
            Cart
          </Link>
          <Link to="/orders" className="hover:text-indigo-600">
            My Orders
          </Link>
        </div>
      </div>
    </footer>
  );
}

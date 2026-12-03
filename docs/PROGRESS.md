# ShopSphere Progress

## What Is Done

- **Planning & Rules:** Finalized `AGENTS.md`, `docs/PLAN.md`, and `docs/API.md`.
- **Phase 1 — Foundation and Database:** Flask app factory, config, extensions, 10 SQLAlchemy models, initial Alembic migration, and Vite + React + Tailwind CSS skeleton.
- **Phase 2 — Authentication and Role-Based Access:** Auth endpoints, `HttpOnly` JWT + CSRF cookies, rate limits, `@admin_required`, `create-admin` CLI, and Axios CSRF client + `AuthContext`.
- **Phase 3 — Catalog and Admin Product API:** Public search/filter/sort/pagination, admin category/product/stock/low-stock/audit-log APIs, image URL validation, and `seed-demo` CLI.
- **Phase 4 — Cart, Address, Checkout, and Order APIs:** Persistent cart + idempotent merge, user-scoped addresses, transactional COD checkout with `Idempotency-Key` and price-change protection, order history/cancel, admin status transitions, SQLite tests, and PostgreSQL concurrency tests.
- **Phase 5 — Responsive React Interface:**
  - Customer storefront: `HomePage`, `ProductsPage` (URL-synced filters + mobile filter drawer), `ProductDetailPage`, `CartPage` (`CartContext` guest `localStorage` cart + idempotent merge on login), `AddressesPage`, `CheckoutPage` (one `Idempotency-Key` per attempt reused on retry, button disabled while sending), `OrderSuccessPage`, `OrdersPage`, `OrderDetailPage` (timeline, courier/tracking, conditional cancel button, 30s auto-refresh while visible and active), and `NotFoundPage`.
  - Admin Panel: `AdminLayout`, `AdminProductsPage`, `AdminProductFormPage` (never overwrites stock on edit), `StockAdjustModal`, `AdminCategoriesPage`, `AdminLowStockPage`, `AdminOrdersPage`, `AdminOrderDetailPage` (valid next statuses only, courier/tracking for `shipped`), and `AdminAuditLogPage`.
  - UX & 360px responsiveness: single indigo accent color, `formatPaise()` ₹ formatting, `ProductImage` fallback, visible `focus-visible` states, loading skeletons, empty/error states, toasts, `ConfirmModal` for delete/deactivate/cancel, and mobile cards replacing desktop tables below `md`.

## What Is Unfinished

- **Phase 6:** First deployment on Render (`Dockerfile`, production migrations, live verification).
- **Phase 7:** Extras (7A Razorpay test mode, 7B Admin sales dashboard, 7C Reviews, wishlist, and dark mode).
- **Phase 8:** Testing, security review, and CI.

## Known Problems

- PostgreSQL concurrency tests in `backend/tests/test_phase4_concurrency_pg.py` require a separate disposable `TEST_DATABASE_URL` environment variable (distinct from `DATABASE_URL` in `backend/.env`); otherwise they skip safely.
- Browser end-to-end visual verification at 360px and desktop should be run locally with `python run.py` and `npm run dev`.

## Next Step

- Test the full storefront, checkout, order tracking, and admin panel flows in your browser (`http://localhost:5173`), and start **Phase 6: First Deployment on Render** when ready.

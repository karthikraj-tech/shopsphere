# ShopSphere Plan

This document is the source of truth for ShopSphere's architecture, database design, API contract, allowed order/payment status transitions, security rules, and 8-phase build order.

---

## 1. Folder Structure

```text
shopsphere/
├── AGENTS.md
├── .env.example                  # Placeholder env vars only (never real secrets)
├── .gitignore                    # Includes .env, venv/, node_modules/, frontend/dist/
├── Dockerfile                    # Phase 6: builds React frontend + runs Flask via Gunicorn
├── docs/
│   ├── PLAN.md                   # Finalized plan & allowed status transitions
│   └── PROGRESS.md               # Updated after every phase
├── backend/
│   ├── wsgi.py                   # Gunicorn entry point (Phase 6)
│   ├── requirements.txt
│   ├── migrations/               # Flask-Migrate (Alembic) database migrations
│   ├── app/
│   │   ├── __init__.py           # create_app() factory, Blueprints, error handlers, static SPA serving
│   │   ├── config.py             # Single config file: DB, JWT, shipping (4900 / 49900 paise), cart item limit, low-stock threshold (5), reservation timeout
│   │   ├── extensions.py         # db, migrate, jwt, limiter
│   │   ├── cli.py                # `flask create-admin` CLI command (+ optional demo seed)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── category.py
│   │   │   ├── product.py
│   │   │   ├── address.py
│   │   │   ├── cart.py           # CartItem, CartMerge
│   │   │   ├── order.py          # Order, OrderItem, OrderStatusHistory
│   │   │   ├── audit_log.py
│   │   │   ├── review.py         # Phase 7C
│   │   │   └── wishlist.py       # Phase 7C
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── health.py
│   │   │   ├── auth.py
│   │   │   ├── catalog.py
│   │   │   ├── cart.py
│   │   │   ├── addresses.py
│   │   │   ├── orders.py
│   │   │   ├── admin.py
│   │   │   ├── payments.py       # Phase 7A (Razorpay test mode)
│   │   │   ├── reviews.py        # Phase 7C
│   │   │   └── wishlist.py       # Phase 7C
│   │   ├── services/
│   │   │   ├── auth_service.py
│   │   │   ├── cart_service.py
│   │   │   ├── checkout_service.py
│   │   │   ├── order_service.py
│   │   │   ├── audit_service.py
│   │   │   └── payment_service.py # Phase 7A
│   │   └── utils/
│   │       ├── decorators.py     # @admin_required
│   │       ├── errors.py         # Consistent JSON error responses
│   │       └── validators.py     # Input & image URL validation (https:// or /images/)
│   └── tests/
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_catalog.py
│       ├── test_cart.py
│       ├── test_checkout.py
│       ├── test_orders.py
│       ├── test_admin.py
│       └── test_concurrency_pg.py # Real PostgreSQL row-locking & idempotency tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js            # Dev proxy `/api` -> Flask localhost:5000
    ├── tailwind.config.js
    ├── public/
    │   └── images/               # Static product images committed with frontend (served at /images/...)
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── api/
        │   ├── client.js         # Axios withCredentials + CSRF header interceptor
        │   ├── auth.js
        │   ├── catalog.js
        │   ├── cart.js
        │   ├── addresses.js
        │   ├── orders.js
        │   ├── admin.js
        │   └── extras.js         # Phase 7 (Razorpay, reviews, wishlist)
        ├── context/
        │   ├── AuthContext.jsx
        │   ├── CartContext.jsx   # Guest localStorage cart + idempotent merge on login
        │   ├── ToastContext.jsx
        │   └── ThemeContext.jsx  # Phase 7C (dark mode)
        ├── components/
        │   ├── Navbar.jsx
        │   ├── Footer.jsx
        │   ├── ProductCard.jsx
        │   ├── Pagination.jsx
        │   ├── OrderTimeline.jsx
        │   ├── ProtectedRoute.jsx
        │   ├── AdminRoute.jsx
        │   ├── ToastContainer.jsx
        │   └── StatusStates.jsx  # Loading, Empty, Error reusable components
        └── pages/
            ├── HomePage.jsx
            ├── ProductsPage.jsx
            ├── ProductDetailPage.jsx
            ├── CartPage.jsx
            ├── CheckoutPage.jsx
            ├── LoginPage.jsx
            ├── RegisterPage.jsx
            ├── AddressesPage.jsx
            ├── OrdersPage.jsx
            ├── OrderDetailPage.jsx
            ├── WishlistPage.jsx  # Phase 7C
            └── admin/
                ├── AdminLayout.jsx
                ├── AdminProductsPage.jsx
                ├── AdminCategoriesPage.jsx
                ├── AdminOrdersPage.jsx
                ├── AdminOrderDetailPage.jsx
                ├── AdminLowStockPage.jsx
                ├── AdminAuditLogPage.jsx
                └── AdminDashboardPage.jsx # Phase 7B
```

---

## 2. Database Tables, Relationships, Constraints & Indexes

All money columns use `INTEGER` in **paise** (₹1.00 = `100` paise). All timestamps use `TIMESTAMPTZ` (UTC).

### Core Tables (Phases 1–6)

1. **`users`**
   - Columns: `id` (PK), `name` (VARCHAR 120, NOT NULL), `email` (VARCHAR 255, NOT NULL), `password_hash` (VARCHAR 255, NOT NULL), `role` (VARCHAR 20, NOT NULL, DEFAULT `'user'`), `is_active` (BOOLEAN, NOT NULL, DEFAULT `true`), `created_at`.
   - Constraints: `UNIQUE(email)`, `CHECK (role IN ('user', 'admin'))`.
   - Indexes: unique index on `email` (stored lowercased).

2. **`categories`**
   - Columns: `id` (PK), `name` (VARCHAR 100, NOT NULL), `slug` (VARCHAR 120, NOT NULL), `description` (TEXT), `is_active` (BOOLEAN, NOT NULL, DEFAULT `true`), `created_at`.
   - Constraints: `UNIQUE(name)`, `UNIQUE(slug)`.
   - Indexes: unique on `slug`, index on `is_active`.

3. **`products`**
   - Columns: `id` (PK), `category_id` (FK -> `categories.id`, ON DELETE RESTRICT), `name` (VARCHAR 200, NOT NULL), `slug` (VARCHAR 220, NOT NULL), `description` (TEXT, NOT NULL), `sku` (VARCHAR 64, NOT NULL), `price_paise` (INTEGER, NOT NULL), `stock` (INTEGER, NOT NULL, DEFAULT `0`), `image_url` (VARCHAR 500), `is_active` (BOOLEAN, NOT NULL, DEFAULT `true`), `created_at`, `updated_at`.
   - Constraints: `UNIQUE(slug)`, `UNIQUE(sku)`, `CHECK (price_paise >= 0)`, `CHECK (stock >= 0)`.
   - Indexes: unique on `slug` and `sku`; composite indexes on `(is_active, category_id)` and `(is_active, price_paise)`; index on `stock` (for global low-stock queries).

4. **`addresses`**
   - Columns: `id` (PK), `user_id` (FK -> `users.id`, ON DELETE CASCADE), `full_name` (VARCHAR 120, NOT NULL), `phone` (VARCHAR 20, NOT NULL), `line1` (VARCHAR 255, NOT NULL), `line2` (VARCHAR 255), `city` (VARCHAR 100, NOT NULL), `state` (VARCHAR 100, NOT NULL), `postal_code` (VARCHAR 20, NOT NULL), `country` (VARCHAR 60, NOT NULL, DEFAULT `'India'`), `is_default` (BOOLEAN, NOT NULL, DEFAULT `false`), `created_at`.
   - Indexes: `idx_addresses_user_id` on `user_id`.

5. **`cart_items`**
   - Columns: `id` (PK), `user_id` (FK -> `users.id`, ON DELETE CASCADE), `product_id` (FK -> `products.id`, ON DELETE CASCADE), `quantity` (INTEGER, NOT NULL), `updated_at`.
   - Constraints: `UNIQUE(user_id, product_id)`, `CHECK (quantity > 0)`.
   - Indexes: `idx_cart_items_user_id` on `user_id`.

6. **`cart_merges`**
   - Columns: `id` (PK), `user_id` (FK -> `users.id`, ON DELETE CASCADE), `merge_key` (VARCHAR 64, NOT NULL), `created_at`.
   - Constraints: `UNIQUE(user_id, merge_key)` — guarantees `POST /api/cart/merge` is idempotent on retries and never doubles quantities.

7. **`orders`**
   - Columns: `id` (PK), `order_number` (VARCHAR 32, NOT NULL), `user_id` (FK -> `users.id`, ON DELETE RESTRICT), `idempotency_key` (VARCHAR 64, NOT NULL), `status` (VARCHAR 30, NOT NULL), `payment_method` (VARCHAR 20, NOT NULL), `payment_status` (VARCHAR 20, NOT NULL), `subtotal_paise` (INTEGER, NOT NULL), `shipping_paise` (INTEGER, NOT NULL, DEFAULT `0`), `discount_paise` (INTEGER, NOT NULL, DEFAULT `0`), `total_paise` (INTEGER, NOT NULL), address snapshot (`shipping_name`, `shipping_phone`, `shipping_line1`, `shipping_line2`, `shipping_city`, `shipping_state`, `shipping_postal_code`, `shipping_country`), `courier_name` (VARCHAR 100), `tracking_number` (VARCHAR 100), `stock_restored` (BOOLEAN, NOT NULL, DEFAULT `false`), `payment_expires_at` (TIMESTAMPTZ, NULL — set for `pending_payment` online orders), `razorpay_order_id` (VARCHAR 100, NULL — Phase 7A), `razorpay_payment_id` (VARCHAR 100, NULL — Phase 7A), `created_at`, `updated_at`.
   - Constraints:
     - `UNIQUE(order_number)`
     - `UNIQUE(user_id, idempotency_key)`
     - `UNIQUE(razorpay_order_id)`
     - `CHECK (status IN ('pending_payment','placed','confirmed','packed','shipped','delivered','cancelled'))`
     - `CHECK (payment_method IN ('cod','razorpay'))`
     - `CHECK (payment_status IN ('unpaid','paid','failed','refund_review'))`
     - `CHECK (subtotal_paise >= 0 AND shipping_paise >= 0 AND discount_paise >= 0 AND total_paise >= 0)`
   - Indexes: `(user_id, created_at DESC)`, `(status, created_at DESC)`, `(status, payment_expires_at)` (for releasing expired reservations), `payment_status`.

8. **`order_items`**
   - Columns: `id` (PK), `order_id` (FK -> `orders.id`, ON DELETE CASCADE), `product_id` (FK -> `products.id`, ON DELETE RESTRICT), `product_name` (VARCHAR 200, NOT NULL), `product_sku` (VARCHAR 64, NOT NULL), `unit_price_paise` (INTEGER, NOT NULL), `quantity` (INTEGER, NOT NULL), `line_total_paise` (INTEGER, NOT NULL).
   - Constraints: `CHECK (unit_price_paise >= 0)`, `CHECK (quantity > 0)`, `CHECK (line_total_paise >= 0)`.
   - Indexes: `order_id`, `product_id`.

9. **`order_status_history`**
   - Columns: `id` (PK), `order_id` (FK -> `orders.id`, ON DELETE CASCADE), `from_status` (VARCHAR 30, NULL), `to_status` (VARCHAR 30, NOT NULL), `changed_by_user_id` (FK -> `users.id`, ON DELETE SET NULL), `note` (VARCHAR 500), `created_at`.
   - Indexes: `(order_id, created_at ASC)`.

10. **`audit_logs`**
    - Columns: `id` (PK), `actor_user_id` (FK -> `users.id`, ON DELETE SET NULL), `action` (VARCHAR 80, NOT NULL), `entity_type` (VARCHAR 50, NOT NULL), `entity_id` (INTEGER), `details` (JSON/JSONB), `ip_address` (VARCHAR 45), `created_at`.
    - Indexes: `(entity_type, entity_id)`, `(actor_user_id, created_at DESC)`, `created_at DESC`.

### Phase 7C Tables

11. **`reviews`**
    - Columns: `id` (PK), `user_id` (FK -> `users.id`, ON DELETE CASCADE), `product_id` (FK -> `products.id`, ON DELETE CASCADE), `rating` (INTEGER, NOT NULL), `title` (VARCHAR 150), `comment` (TEXT), `created_at`, `updated_at`.
    - Constraints: `UNIQUE(user_id, product_id)`, `CHECK (rating BETWEEN 1 AND 5)`.
    - Indexes: `(product_id, created_at DESC)`.

12. **`wishlist_items`**
    - Columns: `id` (PK), `user_id` (FK -> `users.id`, ON DELETE CASCADE), `product_id` (FK -> `products.id`, ON DELETE CASCADE), `created_at`.
    - Constraints: `UNIQUE(user_id, product_id)`.
    - Indexes: `user_id`.

### Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ addresses : "owns"
    users ||--o{ cart_items : "has"
    users ||--o{ cart_merges : "records"
    users ||--o{ orders : "places"
    users ||--o{ order_status_history : "changes"
    users ||--o{ audit_logs : "performs"
    users ||--o{ reviews : "writes"
    users ||--o{ wishlist_items : "saves"

    categories ||--o{ products : "contains"

    products ||--o{ cart_items : "in"
    products ||--o{ order_items : "ordered_as"
    products ||--o{ reviews : "receives"
    products ||--o{ wishlist_items : "saved_in"

    orders ||--|{ order_items : "contains"
    orders ||--|{ order_status_history : "tracks"

    users {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        boolean is_active
        datetime created_at
    }
    categories {
        int id PK
        string name UK
        string slug UK
        boolean is_active
    }
    products {
        int id PK
        int category_id FK
        string name
        string slug UK
        string sku UK
        int price_paise
        int stock
        string image_url
        boolean is_active
    }
    cart_merges {
        int id PK
        int user_id FK
        string merge_key
        datetime created_at
    }
    orders {
        int id PK
        string order_number UK
        int user_id FK
        string idempotency_key
        string status
        string payment_method
        string payment_status
        int shipping_paise
        int total_paise
        boolean stock_restored
        datetime payment_expires_at
        string courier_name
        string tracking_number
    }
    order_items {
        int id PK
        int order_id FK
        int product_id FK
        string product_name
        int unit_price_paise
        int quantity
        int line_total_paise
    }
    order_status_history {
        int id PK
        int order_id FK
        string from_status
        string to_status
        int changed_by_user_id FK
        string note
        datetime created_at
    }
    audit_logs {
        int id PK
        int actor_user_id FK
        string action
        string entity_type
        int entity_id
        json details
        datetime created_at
    }
```

---

## 3. REST API Specification

All endpoints live under `/api`. Authenticated endpoints expect an `HttpOnly` JWT cookie; state-changing requests (`POST`, `PATCH`, `DELETE`) also require the `X-CSRF-TOKEN` header matching the `csrf_access_token` cookie.

| Method | URL | Request Body / Query | Response (`2xx`) | Allowed Roles | Error Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | — | `200` `{ status, db }` | Public | `503` |
| `POST` | `/api/auth/register` | `{ name, email, password }` | `201` `{ user }` + sets JWT/CSRF cookies | Public | `400`, `409`, `429` |
| `POST` | `/api/auth/login` | `{ email, password }` | `200` `{ user }` + sets JWT/CSRF cookies | Public | `400`, `401`, `429` |
| `POST` | `/api/auth/logout` | — | `200` `{ message }` + clears cookies | User, Admin | `401` |
| `GET` | `/api/auth/me` | — | `200` `{ user }` | User, Admin | `401` |
| `GET` | `/api/categories` | — | `200` `{ categories }` (active only) | Public | — |
| `GET` | `/api/products` | Query: `q`, `category`, `min_price`, `max_price`, `in_stock`, `sort`, `page`, `per_page` | `200` `{ items, page, per_page, total, total_pages }` | Public | `400` |
| `GET` | `/api/products/<slug>` | — | `200` `{ product }` (active only) | Public | `404` |
| `GET` | `/api/cart` | — | `200` `{ items, subtotal_paise, shipping_paise, free_shipping_threshold_paise, estimated_total_paise, item_count }` | User, Admin | `401` |
| `POST` | `/api/cart/items` | `{ product_id, quantity }` | `201` `{ cart }` | User, Admin | `400`, `401`, `404`, `409` |
| `PATCH` | `/api/cart/items/<product_id>` | `{ quantity }` (`0` removes) | `200` `{ cart }` | User, Admin | `400`, `401`, `404`, `409` |
| `DELETE` | `/api/cart/items/<product_id>` | — | `200` `{ cart }` | User, Admin | `401`, `404` |
| `POST` | `/api/cart/merge` | `{ merge_key, items: [{ product_id, quantity }] }` | `200` `{ cart, warnings, merged }` (idempotent via `merge_key`) | User, Admin | `400`, `401` |
| `GET` | `/api/addresses` | — | `200` `{ addresses }` | User, Admin (own) | `401` |
| `POST` | `/api/addresses` | `{ full_name, phone, line1, line2, city, state, postal_code, country, is_default }` | `201` `{ address }` | User, Admin (own) | `400`, `401` |
| `PATCH` | `/api/addresses/<id>` | Partial address fields | `200` `{ address }` | User, Admin (own) | `400`, `401`, `403`, `404` |
| `DELETE` | `/api/addresses/<id>` | — | `200` `{ message }` | User, Admin (own) | `401`, `403`, `404` |
| `POST` | `/api/orders/checkout` | `{ address_id, payment_method, idempotency_key }` | `201` (or `200` if replay) `{ order }` | User, Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/orders` | Query: `page`, `per_page`, `status` | `200` `{ items, page, total, total_pages }` | User, Admin (own) | `401` |
| `GET` | `/api/orders/<order_number>` | — | `200` `{ order, items, history }` | User (own), Admin | `401`, `403`, `404` |
| `POST` | `/api/orders/<order_number>/cancel` | `{ note? }` | `200` `{ order, history }` | User (own), Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/admin/categories` | — | `200` `{ categories }` (all) | Admin | `401`, `403` |
| `POST` | `/api/admin/categories` | `{ name, slug?, description?, is_active? }` | `201` `{ category }` | Admin | `400`, `401`, `403`, `409` |
| `PATCH` | `/api/admin/categories/<id>` | Partial category fields | `200` `{ category }` | Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/admin/products` | Query: `q`, `category`, `is_active`, `page`, `per_page` | `200` `{ items, page, total, total_pages }` | Admin | `401`, `403` |
| `POST` | `/api/admin/products` | `{ category_id, name, slug?, sku, price_paise, stock, image_url, description, is_active? }` | `201` `{ product }` | Admin | `400`, `401`, `403`, `409` |
| `PATCH` | `/api/admin/products/<id>` | Partial product fields (use `/stock` for stock changes) | `200` `{ product }` | Admin | `400`, `401`, `403`, `404`, `409` |
| `POST` | `/api/admin/products/<id>/stock` | `{ delta, reason }` | `200` `{ product }` | Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/admin/products/low-stock` | Query: `threshold` (default `5` from config) | `200` `{ items, threshold }` | Admin | `400`, `401`, `403` |
| `GET` | `/api/admin/orders` | Query: `status`, `payment_status`, `q`, `page`, `per_page` | `200` `{ items, page, total, total_pages }` | Admin | `401`, `403` |
| `GET` | `/api/admin/orders/<order_number>` | — | `200` `{ order, items, history }` | Admin | `401`, `403`, `404` |
| `PATCH` | `/api/admin/orders/<order_number>/status` | `{ status, note?, courier_name?, tracking_number? }` | `200` `{ order, history }` | Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/admin/audit-logs` | Query: `entity_type`, `action`, `page`, `per_page` | `200` `{ items, page, total, total_pages }` | Admin | `401`, `403` |

### Phase 7 Extras Endpoints

| Method | URL | Request | Response | Allowed Roles | Error Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/payments/razorpay/create-order` | `{ order_number }` | `200` `{ razorpay_order_id, amount_paise, currency, key_id, payment_expires_at }` (uses `order.total_paise` including shipping) | User (own) | `400`, `401`, `403`, `404`, `409` |
| `POST` | `/api/payments/razorpay/verify` | `{ order_number, razorpay_order_id, razorpay_payment_id, razorpay_signature }` | `200` `{ order }` | User (own) | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/admin/dashboard` | Query: `days` (default `30`) | `200` `{ revenue_paise, order_counts, daily_sales, top_products }` | Admin | `401`, `403` |
| `GET` | `/api/products/<slug>/reviews` | Query: `page` | `200` `{ items, avg_rating, count }` | Public | `404` |
| `POST` | `/api/products/<slug>/reviews` | `{ rating, title?, comment? }` | `201` `{ review }` (verified buyer only) | User, Admin | `400`, `401`, `403`, `404`, `409` |
| `GET` | `/api/wishlist` | — | `200` `{ items }` | User, Admin | `401` |
| `POST` | `/api/wishlist/<product_id>` | — | `201` `{ item }` | User, Admin | `401`, `404`, `409` |
| `DELETE` | `/api/wishlist/<product_id>` | — | `200` `{ message }` | User, Admin | `401`, `404` |

---

## 4. Allowed Order & Payment Status Transitions

All transitions are enforced on the server inside a database transaction and recorded in `order_status_history`.

### Order Status Transitions

| From Status | To Status | Who Can Trigger | Conditions & Side Effects |
| :--- | :--- | :--- | :--- |
| *(new)* | `placed` | Server (at COD checkout) | Stock decremented; `shipping_paise` & `total_paise` calculated on server; `payment_status = 'unpaid'`. |
| *(new)* | `pending_payment` | Server (at Razorpay checkout, Phase 7A) | Stock reserved (decremented); `payment_expires_at` set; `payment_status = 'unpaid'`. |
| `pending_payment` | `placed` | Server (Razorpay signature verified, Phase 7A) | Only while reservation is not expired; `payment_status` becomes `'paid'`. |
| `pending_payment` | `cancelled` | Server (auto-expiry or payment failure) / Owner (`User`) / Admin | Restores stock once (`stock_restored = true`). If payment failed or timed out after attempt, `payment_status = 'failed'`. |
| `placed` | `confirmed` | Admin | Validated next step. |
| `placed` | `cancelled` | Owner (`User`) or Admin | Restores stock once. If `payment_status == 'paid'`, sets `payment_status = 'refund_review'`. |
| `confirmed` | `packed` | Admin | Validated next step. |
| `confirmed` | `cancelled` | Owner (`User`) or Admin | Restores stock once. If `payment_status == 'paid'`, sets `payment_status = 'refund_review'`. |
| `packed` | `shipped` | Admin | Saves `courier_name` and `tracking_number` (required). |
| `packed` | `cancelled` | **Admin only** | Restores stock once. Users cannot cancel once packed. If `paid`, sets `refund_review`. |
| `shipped` | `delivered` | Admin | If `payment_method == 'cod'` and `payment_status == 'unpaid'`, sets `payment_status = 'paid'`. |
| `delivered` | *(none)* | — | Terminal state. |
| `cancelled` | *(none)* | — | Terminal state. |

### Payment Status Transitions

| From Status | To Status | Who Can Trigger | When It Happens |
| :--- | :--- | :--- | :--- |
| `unpaid` | `paid` | Server | Razorpay signature verified (`pending_payment` -> `placed`), OR COD order marked `delivered` by Admin. |
| `unpaid` | `failed` | Server | Razorpay payment failed, verification failed, or `pending_payment` reservation expired (Phase 7A). |
| `failed` | `paid` | Server | User clicks **Retry Payment** on an active (non-expired) `pending_payment` order and succeeds (Phase 7A). |
| `paid` | `refund_review` | Server / Admin | A `paid` order is cancelled; flags order for manual refund review. |
| `refund_review` | *(none)* | — | Terminal status in current enum (admin handles refund externally in Razorpay). |

---

## 5. How Checkout Prevents Overselling, Duplicate Orders & Stuck Reservations (Simple English)

### Preventing Overselling (Stock Never Drops Below Zero)
Imagine only **1** laptop is left in stock, and two users (Alice and Bob) click "Place Order" at the exact same millisecond:
1. **One Database Transaction:** Checkout wraps everything—checking stock, subtracting stock, calculating shipping (`4900` paise if `subtotal < 49900`, else `0`), creating the order, creating order items, writing the status history, and clearing the cart—inside a single SQL transaction (`BEGIN ... COMMIT`). If anything fails, the whole transaction rolls back so nothing is half-saved.
2. **Row-Level Locking (`SELECT ... FOR UPDATE`):** Before checking stock, PostgreSQL locks the `products` rows for the items in Alice's cart. While Alice's transaction is running, Bob's transaction **waits in line** for that product row. When Alice finishes and reduces stock from `1` to `0`, Bob's transaction wakes up, reads the new stock (`0`), sees there isn't enough, and cleanly returns a `409 Conflict` ("Out of stock") error.
3. **Sorted Lock Order (Avoiding Deadlocks):** If Alice buys Product 1 then Product 2, and Bob buys Product 2 then Product 1 at the same time, locking in opposite orders could make them wait on each other forever (a deadlock). Sorting product IDs (`sorted(product_ids)`) before running `FOR UPDATE` guarantees everyone locks rows in the same order.
4. **Database Safety Net:** The `products` table has `CHECK (stock >= 0)`, so PostgreSQL itself refuses any update that would ever make stock negative.
5. **Restore Stock Exactly Once on Cancel:** The `orders` table has a `stock_restored` boolean (`false` by default). Inside a transaction, cancelling locks the order row (`FOR UPDATE`), checks `stock_restored == false`, adds item quantities back to `products.stock`, and sets `stock_restored = true`. Even two simultaneous cancel clicks can never restore stock twice.

### Preventing Duplicate Orders & Duplicate Cart Merges (Idempotency)
Imagine a user double-clicks "Place Order" or their Wi-Fi flickers and the browser retries the request:
1. Before submitting checkout, the frontend generates one unique random ID called an **`idempotency_key`** (a UUID).
2. The server stores `(user_id, idempotency_key)` with a **database `UNIQUE` constraint** on `orders`.
3. If the same request arrives twice with the same `idempotency_key`, the database blocks creating a second order. The server finds the order already created for that key and returns it (`200 OK`) without deducting stock a second time.
4. Cart merging at login works the same way using `cart_merges(user_id, merge_key)`: if `POST /api/cart/merge` is retried due to a network blip, the server sees `merge_key` already exists and returns the current cart without adding quantities a second time. The guest cart is cleared in `localStorage` only after a successful response.

### Automatically Releasing Expired `pending_payment` Reservations (Phase 7A)
When someone chooses Razorpay, the order enters `pending_payment` and reserves stock until `payment_expires_at`:
- While `now < payment_expires_at`, the Order Detail page shows **Retry Payment** and **Cancel Order**.
- If they never complete payment and `payment_expires_at` passes, a shared helper (`release_expired_pending_orders()`) runs automatically inside a transaction using `SELECT ... FOR UPDATE SKIP LOCKED` before checkout, payment creation/verification, and order list queries (plus an optional `flask release-expired-orders` CLI command). It marks expired orders `cancelled` and restores their stock **once** (`stock_restored = true`), so abandoned unpaid checkouts never lock up inventory forever.

---

## 6. Pages & React Components

### Public & Customer Pages
- **`HomePage` (`/`)**: Hero banner, featured categories, latest/featured products grid.
- **`ProductsPage` (`/products`)**: Search bar, category filter, min/max price filter (entered in ₹, sent as paise), in-stock toggle, sort dropdown (`newest`, `price_asc`, `price_desc`), pagination.
- **`ProductDetailPage` (`/products/:slug`)**: Large image, SKU, stock badge, ₹ formatted price, quantity selector, "Add to Cart" button, (Phase 7C: wishlist toggle + verified-buyer reviews).
- **`CartPage` (`/cart`)**: Works for guests (`localStorage`) and logged-in users (API). Quantity `+`/`-`, remove item, subtotal & estimated shipping/free-shipping progress in ₹, "Proceed to Checkout" (redirects guest to `/login?next=/checkout`).
- **`CheckoutPage` (`/checkout`)**: Protected. Saved addresses list + inline "Add new address" form, order item review with server-calculated shipping (`₹49` or `Free` >= `₹499`), COD option (Phase 7A adds Razorpay option), single `idempotency_key` per checkout attempt, "Place Order" button.
- **`LoginPage` (`/login`) & `RegisterPage` (`/register`)**: Form validation, rate-limit error messages; on login, automatically merges guest `localStorage` cart into `/api/cart/merge` with a `merge_key` and clears `localStorage` cart only after a `200` response.
- **`AddressesPage` (`/account/addresses`)**: Protected. Create, edit, delete, set default address.
- **`OrdersPage` (`/orders`)**: Protected. Order history table/cards with status badges and totals.
- **`OrderDetailPage` (`/orders/:orderNumber`)**: Protected. Shipping address snapshot, itemized receipt with `shipping_paise` and `total_paise`, courier & tracking number, vertical `OrderTimeline` (status, timestamp, note), **Cancel Order** button (for `placed`, `confirmed`, or active `pending_payment`), and **Retry Payment** button (Phase 7A, while `pending_payment` reservation is active).
- **`WishlistPage` (`/wishlist`)** *(Phase 7C)*: Saved products with quick move-to-cart.

### Admin Pages (Protected by `AdminRoute` + Server `@admin_required`)
- **`AdminLayout`**: Sidebar navigation across admin sections.
- **`AdminProductsPage` (`/admin/products`)**: List/search products, modal/form to create/edit products (validating `https://` or `/images/` URLs), activate/deactivate toggle, stock adjustment modal (`delta` + `reason`).
- **`AdminCategoriesPage` (`/admin/categories`)**: Create, edit, activate/deactivate categories.
- **`AdminOrdersPage` (`/admin/orders`)**: Filter by order status, payment status, or order number search.
- **`AdminOrderDetailPage` (`/admin/orders/:orderNumber`)**: View order, update allowed next status with note + courier/tracking inputs when marking `shipped`.
- **`AdminLowStockPage` (`/admin/low-stock`)**: Products at or below threshold (default `5`, adjustable via `?threshold=N`), quick stock restock button.
- **`AdminAuditLogPage` (`/admin/audit-logs`)**: Read-only table of admin actions (`actor`, `action`, `entity`, `details`, `timestamp`).
- **`AdminDashboardPage` (`/admin/dashboard`)** *(Phase 7B)*: Revenue, order count KPIs, Recharts daily sales chart & status breakdown.

### Core Reusable Components & Contexts
- **Contexts:** `AuthContext`, `CartContext`, `ToastContext`, `ThemeContext` (Phase 7C).
- **Components:** `Navbar` (with cart count badge, role-aware links, mobile drawer for 360px+), `Footer`, `ProductCard`, `Pagination`, `OrderTimeline`, `ProtectedRoute`, `AdminRoute`, `ToastContainer`, `LoadingSpinner` / `SkeletonCard`, `EmptyState`, `ErrorState`.

---

## 7. Security Risks & Mitigations

| Risk | How ShopSphere Handles It |
| :--- | :--- |
| **XSS stealing auth tokens** | JWT is stored in `HttpOnly`, `SameSite=Lax`, `Secure` (prod) cookies—JavaScript cannot read it. No tokens in `localStorage`. |
| **CSRF (Cross-Site Request Forgery)** | Flask-JWT-Extended CSRF double-submit protection (`JWT_COOKIE_CSRF_PROTECT=True`). Axios reads `csrf_access_token` cookie and sends `X-CSRF-TOKEN` header on `POST`/`PATCH`/`DELETE`. |
| **Brute-force login/register** | `Flask-Limiter` rate-limits `/api/auth/login` and `/api/auth/register`. |
| **Privilege escalation (`role` tampering)** | `/api/auth/register` ignores any `role` field and always creates `role='user'`. First Admin is created only via `flask create-admin` CLI. Every `/api/admin/*` route checks `@admin_required` on the server. |
| **IDOR (seeing/cancelling someone else's order or address)** | Every query for `/api/addresses/*` and `/api/orders/*` filters by `user_id == current_user.id` (unless Admin). |
| **Price, shipping, or total tampering** | Client never sends prices, shipping fees, or totals. Server reads `products.price_paise` and `config.py` shipping rules (`4900` / `49900` paise) and computes every total in integer paise. |
| **Unsafe image URLs (`http://`, `javascript:`, `data:`)** | Server & UI accept only `https://...` URLs or safe relative `/images/...` paths matching files under `frontend/public/images/` (blocking `..` traversal, `http://`, `javascript:`, and `data:`). |
| **Overselling, duplicate orders & duplicate merges** | Single DB transaction + `SELECT ... FOR UPDATE` in sorted product-ID order + `CHECK (stock >= 0)` + `UNIQUE(user_id, idempotency_key)` + `UNIQUE(user_id, merge_key)` + `stock_restored` flag. |
| **SQL Injection & malformed input** | SQLAlchemy ORM parameterized queries everywhere + strict server-side type, range, length, and enum validation. |
| **Password / secret / stack trace leaks** | Passwords hashed with `werkzeug.security`; `password_hash` is never serialized. Global error handlers return clean JSON without stack traces. `.env` is gitignored; card/CVV/UPI PINs are never stored. |
| **Payment verification spoofing (Phase 7A)** | Server creates Razorpay order using `order.total_paise` (including shipping), rejects expired reservations, and verifies Razorpay HMAC-SHA256 signature using `RAZORPAY_KEY_SECRET` before marking order `placed` (`paid`). |

---

## 8. Eight-Phase Implementation Order

Phases 1–6 form a complete, deployable e-commerce app without any Phase 7 extras. We build only the phase requested, run tests and builds after each phase, and update `docs/PROGRESS.md`.

1. **Phase 1 — Foundation and Database:** Flask app factory, single `config.py` (shipping `4900`/`49900` paise, cart item limit, low-stock threshold `5`, reservation timeout), extensions, `/api/health`, error handlers, SQLAlchemy models & constraints, initial Alembic migration on Neon `dev`, React/Vite/Tailwind skeleton, `docs/PROGRESS.md`.
2. **Phase 2 — Auth and Roles:** Register/login/logout/me, `HttpOnly` JWT + CSRF, rate limiting, `@admin_required`, `flask create-admin` CLI.
3. **Phase 3 — Catalog and Product Management API:** Public search/filter/sort/pagination, admin category & product CRUD/deactivate with `https://` & `/images/` validation, audited stock adjustments, global low-stock endpoint (`?threshold=N`, default `5`).
4. **Phase 4 — Cart, Checkout and Order API:** Authenticated cart + idempotent merge, user-scoped addresses, transactional COD checkout with shipping & `idempotency_key`, order history/detail/cancel (single stock restore), admin order transitions & audit logs, plus PostgreSQL concurrency tests.
5. **Phase 5 — React Storefront, Admin Panel and Order Tracking:** Axios CSRF client, `AuthContext`, `CartContext` (guest `localStorage` + idempotent merge), `ToastContext`, responsive (360px+) storefront, checkout, order timeline, and full admin UI.
6. **Phase 6 — First Deployment on Render:** Single `Dockerfile` (Node builds frontend, Gunicorn serves Flask + SPA), Neon `prod` DB, production migrations + `flask create-admin`, end-to-end live verification without Phase 7 extras.
7. **Phase 7 — Extras:**
   - **7A:** Razorpay test mode (`pending_payment`, `total_paise` including shipping, HMAC verification, **Retry Payment** & **Cancel Order** UI while active, automatic expiration release, `refund_review` on paid cancel).
   - **7B:** Admin sales dashboard (`/api/admin/dashboard` + Recharts).
   - **7C:** Verified-buyer reviews, wishlist, and Tailwind dark mode.
8. **Phase 8 — Testing, Security and CI:** Full test suite (including PostgreSQL concurrency, Razorpay mocks, expired reservation release, verified-buyer checks), security review, GitHub Actions CI (`pytest` + `npm run build`).

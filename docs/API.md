# ShopSphere REST API Reference

Base URL (local dev): `http://127.0.0.1:5000/api` (or via Vite proxy `/api` on `http://localhost:5173`).

## Authentication & Security Conventions

- **Auth cookies:** `POST /api/auth/login` and `POST /api/auth/register` set an `HttpOnly`, `SameSite=Lax` JWT cookie (`access_token_cookie`) and a readable CSRF cookie (`csrf_access_token`).
- **CSRF protection:** Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) on JWT-protected endpoints must send header `X-CSRF-TOKEN: <csrf_access_token>`.
- **Error format:** Errors return JSON `{"error": "<message>"}` with appropriate `4xx`/`5xx` HTTP status codes and never include stack traces.
- **Money:** All prices and monetary amounts are integers in **paise** (`100` paise = `₹1.00`).

---

## Health

### `GET /api/health`
- **Auth:** Public
- **Notes:** Returns service liveness without querying the database.
- **Response `200`:** `{"status": "ok"}`

---

## Authentication (`/api/auth`)

### `POST /api/auth/register`
- **Auth:** Public (Rate limit: `5 per minute`)
- **Request:** `{"name": "Alice", "email": "alice@example.com", "password": "Password123!"}`
  - Email is normalized (`strip().lower()`). Public registration always assigns `role: "user"`.
- **Response `201`:** `{"user": {id, name, email, role, is_active, created_at}}` + sets auth/CSRF cookies.
- **Errors:** `400` validation error, `409` duplicate email, `429` rate limit exceeded.

### `POST /api/auth/login`
- **Auth:** Public (Rate limit: `10 per minute`)
- **Request:** `{"email": "alice@example.com", "password": "Password123!"}`
- **Response `200`:** `{"user": {...}}` + sets auth/CSRF cookies.
- **Errors:** `400` missing fields, `401` invalid credentials, `429` rate limit exceeded.

### `POST /api/auth/logout`
- **Auth:** User / Admin (`JWT` + `X-CSRF-TOKEN`)
- **Response `200`:** `{"message": "Logged out successfully."}` + clears cookies.
- **Errors:** `401` unauthenticated or missing/invalid CSRF token.

### `GET /api/auth/me`
- **Auth:** User / Admin (`JWT`)
- **Response `200`:** `{"user": {...}}`
- **Errors:** `401` unauthenticated or inactive account.

---

## Public Catalog (`/api`)

Only **active products** belonging to **active categories** are visible.

### `GET /api/categories`
- **Auth:** Public
- **Response `200`:** `{"categories": [{id, name, slug, description, is_active, created_at}]}`

### `GET /api/products`
- **Auth:** Public
- **Query Parameters:**
  - `q` — Case-insensitive search across product name, description, and SKU.
  - `category` — Category `slug`.
  - `min_price` — Minimum `price_paise` (integer `>= 0`).
  - `max_price` — Maximum `price_paise` (integer `>= 0`, must be `>= min_price`).
  - `in_stock` — `true`/`1` (only `stock > 0`) or `false`/`0` (only `stock == 0`).
  - `sort` — Allowlisted only: `newest` (default), `price_asc`, `price_desc`, `name_asc`, `name_desc`. Any other value returns `400`.
  - `page` — Page number (`>= 1`, default `1`).
  - `per_page` — Items per page (`>= 1`, default `12`, capped at `50`).
- **Response `200`:** `{"items": [...], "page": 1, "per_page": 12, "total": 25, "total_pages": 3}`
- **Errors:** `400` invalid query parameter or disallowed `sort`.

### `GET /api/products/<slug>`
- **Auth:** Public
- **Response `200`:** `{"product": {id, category_id, category, name, slug, description, sku, price_paise, stock, image_url, is_active, created_at, updated_at}}`
- **Errors:** `404` product not found or inactive.

---

## Admin (`/api/admin`)

All endpoints require `Admin` role (checked from the database on every request) plus `X-CSRF-TOKEN` on `POST`/`PATCH`/`PUT`/`DELETE`. Unauthorized requests return `401` (anonymous) or `403` (non-admin).

### `GET /api/admin/ping`
- **Response `200`:** `{"status": "ok", "admin": {...}}`

### `GET /api/admin/categories`
- **Response `200`:** `{"categories": [...]}` (all categories, active and inactive).

### `POST /api/admin/categories`
- **Request:** `{"name": "Audio", "slug": "audio", "description": "...", "is_active": true}` (`slug`, `description`, `is_active` optional).
- **Response `201`:** `{"category": {...}}` (writes `category.create` to `audit_logs`).
- **Errors:** `400` validation error, `409` duplicate name or slug.

### `PATCH /api/admin/categories/<id>`
- **Request:** Partial `{name, slug, description, is_active}` (used to edit, deactivate with `is_active: false`, or reactivate with `is_active: true`).
- **Response `200`:** `{"category": {...}}` (writes `category.update` / `category.deactivate` / `category.reactivate` to `audit_logs`).
- **Errors:** `400`, `404`, `409`.

### `GET /api/admin/products`
- **Query Parameters:** `q`, `category`, `is_active` (`true`/`false`), `sort` (same allowlist), `page`, `per_page` (capped at `50`).
- **Response `200`:** `{"items": [...], "page": ..., "per_page": ..., "total": ..., "total_pages": ...}`

### `POST /api/admin/products`
- **Request:** `{"category_id": 1, "name": "...", "slug": "...", "sku": "ELC-001", "price_paise": 199900, "stock": 10, "image_url": "/images/demo/electronics.svg", "description": "...", "is_active": true}`
  - `price_paise` must be integer `> 0`; `stock` must be integer `>= 0`.
  - `image_url` must be `https://...` or a safe local `/images/...` path (never fetched by server).
- **Response `201`:** `{"product": {...}}` (writes `product.create` to `audit_logs`).
- **Errors:** `400`, `404` (category not found), `409` (duplicate SKU or slug).

### `PATCH /api/admin/products/<id>`
- **Request:** Partial `{category_id, name, slug, sku, price_paise, description, image_url, is_active}`.
  - **Note:** Passing `stock` here is rejected with `400`; stock changes must use `/stock`.
- **Response `200`:** `{"product": {...}}` (writes `product.update` / `product.deactivate` / `product.reactivate` to `audit_logs`).
- **Errors:** `400`, `404`, `409`.

### `POST /api/admin/products/<id>/stock`
- **Request:** `{"delta": -2, "reason": "Damaged in warehouse"}` (`delta` signed non-zero integer, `reason` 3–255 chars).
- **Behavior:** Applied atomically (`WHERE stock + delta >= 0`); writes `product.stock_adjust` to `audit_logs`.
- **Response `200`:** `{"product": {...}}`
- **Errors:** `400` invalid `delta`/`reason`, `404` product not found, `409` insufficient stock (would go below zero).

### `GET /api/admin/products/low-stock`
- **Query Parameters:** `threshold` (integer `>= 0`, default `5`).
- **Response `200`:** `{"items": [...], "threshold": 5}`

### `GET /api/admin/audit-logs`
- **Query Parameters:** `entity_type`, `entity_id`, `action`, `page`, `per_page` (default `20`, max `50`).
- **Response `200`:** `{"items": [{id, actor_user_id, actor_email, action, entity_type, entity_id, details, ip_address, created_at}], "page": 1, "per_page": 20, "total": ..., "total_pages": ...}`


---

## Cart (`/api/cart`)

All endpoints require authentication (`User` or `Admin`) and `X-CSRF-TOKEN` on `POST`/`PATCH`/`DELETE`.

### `GET /api/cart`
- **Response `200`:** `{"cart": {items, subtotal_paise, shipping_paise, free_shipping_threshold_paise, estimated_total_paise, item_count, max_item_qty}}`

### `POST /api/cart/items`
- **Request:** `{"product_id": 1, "quantity": 2}`
- **Response `201`:** `{"cart": {...}}`
- **Errors:** `400` invalid quantity / over per-item limit (`10`), `404` product unavailable, `409` insufficient stock.

### `PATCH /api/cart/items/<product_id>`
- **Request:** `{"quantity": 3}` (`0` removes item)
- **Response `200`:** `{"cart": {...}}`
- **Errors:** `400`, `404`, `409`.

### `DELETE /api/cart/items/<product_id>`
- **Response `200`:** `{"cart": {...}}`
- **Errors:** `404`.

### `POST /api/cart/merge`
- **Headers / Request:** `Idempotency-Key` header or `merge_key` field, plus `{"items": [{"product_id": 1, "quantity": 2}]}`.
- **Behavior:** Sums guest quantities with existing server cart, capped at `min(stock, MAX_CART_ITEM_QTY)`. Repeating the same `merge_key` is idempotent (`merged: false`).
- **Response `200`:** `{"cart": {...}, "warnings": [...], "merged": true|false}`

---

## Addresses (`/api/addresses`)

All endpoints are scoped to `current_user.id` (`404` for another user's address).

- `GET /api/addresses` -> `200` `{"addresses": [...]}`
- `POST /api/addresses` -> `201` `{"address": {...}}` (`full_name`, `phone`, `line1`, `line2?`, `city`, `state`, `postal_code`, `country?`, `is_default?`)
- `PATCH /api/addresses/<id>` -> `200` `{"address": {...}}`
- `DELETE /api/addresses/<id>` -> `200` `{"message": "Address deleted."}`

---

## Customer Orders (`/api/orders`)

### `POST /api/orders/checkout`
- **Headers:** `Idempotency-Key` (required, 1–64 chars) and `X-CSRF-TOKEN`
- **Request:** `{"address_id": 1, "payment_method": "cod", "expected_total_paise"?: ..., "expected_subtotal_paise"?: ..., "expected_item_prices"?: {"1": 20000}}`
- **Behavior:** Reads server cart; processes items in `product_id` order inside one transaction; decrements stock conditionally (`is_active` and `stock >= quantity`); calculates shipping (`4900` paise below `49900`, else `0`); saves price, name, and address snapshots, status history, and clears cart.
- **Response:** `201` (new order) or `200` (idempotent replay) `{"order": {...}, "items": [...], "history": [...]}`
- **Errors:** `400` empty/invalid input, `404` address not found, `409` out of stock (with `item` details), price changed, or `Idempotency-Key` reused with different data.

### `GET /api/orders`
- **Query:** `page`, `per_page`, `status`
- **Response `200`:** `{"items": [...], "page": 1, "per_page": 12, "total": ..., "total_pages": ...}`

### `GET /api/orders/<order_number>`
- **Response `200`:** `{"order": {...}, "items": [...], "history": [...]}`
- **Errors:** `404` if not found or belongs to another user.

### `POST /api/orders/<order_number>/cancel`
- **Request:** `{"note"?: "Changed my mind"}`
- **Behavior:** Allowed for owner while `placed` or `confirmed`. Atomically restores stock once (`stock_restored = true`).
- **Response `200`:** `{"order": {...}, "items": [...], "history": [...]}`
- **Errors:** `404` not found / other user, `409` not cancellable or already cancelled.

---

## Admin Orders (`/api/admin/orders`)

### `GET /api/admin/orders`
- **Query:** `status`, `payment_status`, `q` (order number, customer name, or phone), `page`, `per_page`
- **Response `200`:** `{"items": [...], "page": ..., "per_page": ..., "total": ..., "total_pages": ...}`

### `GET /api/admin/orders/<order_number>`
- **Response `200`:** `{"order": {...}, "items": [...], "history": [...]}`

### `PATCH /api/admin/orders/<order_number>/status`
- **Request:** `{"status": "confirmed"|"packed"|"shipped"|"delivered"|"cancelled", "note"?: "...", "courier_name"?: "...", "tracking_number"?: "..."}`
- **Behavior:** Enforces allowed transitions (`placed->confirmed|cancelled`, `confirmed->packed|cancelled`, `packed->shipped|cancelled`, `shipped->delivered`) with an atomic conditional update. Requires `courier_name` (`courier`) and `tracking_number` for `shipped`. Delivered COD orders transition `payment_status` to `paid`. Cancelling restores stock once.
- **Response `200`:** `{"order": {...}, "items": [...], "history": [...]}`
- **Errors:** `400` missing courier/tracking, `404`, `409` invalid transition or concurrent update.

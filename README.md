# ShopSphere – Full-Stack E-Commerce Web Application

ShopSphere is a full-stack e-commerce web application developed as part of my **Week 3 Internship Project**. It provides an online shopping experience with product browsing, user authentication, shopping cart, secure checkout, order management and an administrator panel.

The project focuses on building a practical e-commerce application while learning full-stack development, database management, authentication, API development and secure transaction handling.

## Project Overview

- **Project:** ShopSphere
- **Type:** Full-Stack E-Commerce Web Application
- **Internship:** Week 3 Project
- **Developer:** Karthikraj S.
- **Frontend:** React, Vite, JavaScript, Tailwind CSS
- **Backend:** Python, Flask
- **Database:** PostgreSQL (Neon)
- **Deployment:** Docker and Render (when configured)

## Features

### Customer Features
- User registration, login and logout
- Secure cookie-based authentication
- Browse products and categories
- Search and filter products
- Sort and paginate product listings
- View individual product details
- Add, update and remove cart items
- Guest cart with cart merging after login
- Save and manage delivery addresses
- Cash-on-delivery checkout
- View order history and order details
- Track order status through a visual timeline
- Cancel eligible orders

### Admin Features
- Admin-only access and role-based permissions
- Create, update and deactivate products
- Manage product categories
- Adjust product stock
- View and filter customer orders
- Update order statuses
- Monitor low-stock products
- View audit logs

### Security and Reliability
- Password hashing
- JWT authentication using HttpOnly cookies
- CSRF protection
- Login and registration rate limiting
- Server-side role and ownership verification
- Server-side price and order-total calculation
- Checkout transactions to prevent overselling
- Idempotency protection against duplicate orders
- Database constraints and validation
- Automated backend tests

## Technology Stack

| Area | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Styling | Tailwind CSS |
| Routing | React Router |
| API Communication | Axios |
| Backend | Python, Flask |
| API Architecture | Flask Blueprints, REST APIs |
| ORM | SQLAlchemy |
| Database | PostgreSQL, Neon |
| Database Migrations | Flask-Migrate |
| Authentication | Flask-JWT-Extended |
| Rate Limiting | Flask-Limiter |
| Testing | Pytest |
| Version Control | Git, GitHub |
| Containerization | Docker |
| Deployment | Render |

## Architecture

```mermaid
flowchart TD
    A[Customer / Admin] --> B[React Frontend]
    B --> C[Axios API Requests]
    C --> D[Flask REST API]
    D --> E[Authentication and Authorization]
    D --> F[Business Logic]
    F --> G[SQLAlchemy ORM]
    G --> H[(PostgreSQL - Neon)]
    D --> I[Order and Stock Management]
```

## Database Design

The application uses PostgreSQL for structured and reliable data management.

Main database tables:

- `users` – User accounts and roles
- `categories` – Product categories
- `products` – Product details, prices and stock
- `addresses` – Saved customer addresses
- `carts` – Customer shopping carts
- `cart_items` – Products and quantities in carts
- `orders` – Customer order information
- `order_items` – Products and price snapshots in orders
- `order_status_history` – Order tracking timeline
- `audit_logs` – Administrative activity records

Money values are stored as integer paise to avoid floating-point rounding issues.

## Order Processing

The checkout process is designed to protect stock and prevent duplicate orders.

1. The customer reviews their cart and delivery address.
2. The frontend sends the checkout request to the Flask API.
3. The backend retrieves product prices and stock from the database.
4. Stock is checked and reduced within a database transaction.
5. Order details and price snapshots are saved.
6. The cart is cleared after successful checkout.
7. If an item is unavailable, the transaction is rolled back.

An idempotency key helps prevent duplicate orders when a customer retries checkout.

## Order Status Flow

```mermaid
flowchart TD
    A[Placed] --> B[Confirmed]
    B --> C[Packed]
    C --> D[Shipped]
    D --> E[Delivered]
    A --> F[Cancelled]
    B --> F
```

## Project Structure

```text
shopsphere/
│
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   └── __init__.py
│   ├── migrations/
│   ├── tests/
│   ├── run.py
│   ├── wsgi.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── context/
│   │   └── services/
│   ├── package.json
│   └── vite.config.js
│
├── docs/
│   ├── PLAN.md
│   ├── PROGRESS.md
│   └── API.md
│
├── AGENTS.md
├── .gitignore
├── .env.example
└── README.md
```

*The structure above represents the planned project organization. Adjust it to match the actual repository.*

## Local Setup

### Prerequisites

- Python 3.12
- Node.js LTS
- Git
- PostgreSQL database (or Neon account)

### 1. Clone the repository

```bash
git clone https://github.com/karthikraj-tech/shopsphere.git
cd shopsphere
```

### 2. Backend setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` using the variable names in `.env.example`.

Configure the required environment variables, including:

```env
FLASK_ENV=development
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret
DATABASE_URL=your-postgresql-connection-string
```

Never commit `.env` or expose database credentials.

Run database migrations:

```powershell
flask --app wsgi db upgrade
```

Start the backend:

```powershell
python run.py
```

Backend address: `http://127.0.0.1:5000`

### 3. Frontend setup

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Frontend address: `http://localhost:5173`

### 4. Run backend tests

From the backend directory with the virtual environment activated:

```powershell
python -m pytest -v
```

PostgreSQL concurrency tests require a separate disposable test database configured through `TEST_DATABASE_URL`. Never run these tests against production or your normal development database.

## Testing

The project includes automated tests for:

- User authentication and authorization
- Product catalog APIs
- Cart operations
- Address ownership
- Checkout calculations
- Stock validation and transaction rollback
- Duplicate checkout protection
- Order ownership and cancellation
- Administrative order management
- PostgreSQL concurrency scenarios

## Screenshots

Add genuine screenshots of your completed application here.

| Page | Screenshot |
|---|---|
| Home Page | Add screenshot |
| Product Catalog | Add screenshot |
| Product Details | Add screenshot |
| Shopping Cart | Add screenshot |
| Checkout | Add screenshot |
| Admin Dashboard | Add screenshot |
| Order Tracking | Add screenshot |
| Mobile View | Add screenshot |

## Learning Outcomes

Through this project, I gained practical experience with:

- Developing a full-stack application using React and Flask
- Designing REST APIs and integrating frontend with backend
- Working with PostgreSQL and SQLAlchemy
- Implementing authentication and role-based authorization
- Managing shopping carts and checkout workflows
- Handling database transactions and concurrency
- Writing automated tests using Pytest
- Using Git and GitHub for version control
- Developing with AI-assisted tools such as Google Antigravity

## Future Enhancements

Planned optional enhancements, depending on implementation:

- Razorpay test-mode payment integration
- Admin sales analytics dashboard
- Verified-buyer product reviews
- Customer wishlist
- Dark mode

## Developer

**Karthikraj S.**

Computer Science and Engineering Undergraduate  
Rajalakshmi Institute of Technology, Chennai

- GitHub: https://github.com/karthikraj-tech
- LinkedIn: https://linkedin.com/in/karthikraj-s-22725a33a

---

**Note:** This README describes the project's intended architecture and features. Update the feature list, screenshots, deployment link and optional enhancements to reflect the functionality actually implemented and tested.


# Django Wallet-Based Per-Minute Session Billing

## Project Overview

This project is a Django REST Framework-based backend application for managing paid one-to-one consultation sessions. It allows users to maintain a prepaid wallet, book sessions with providers, and pay for consultations based on the time spent.

The system handles wallet recharges, session management, per-minute billing, and automatic session termination when the wallet balance is insufficient.

**Technology Stack**
- Python
- Django
- Django REST Framework
- PostgreSQL
- SQLite (for local development)
- JWT Authentication

## 1. Project Setup

Follow these steps to run the project locally on Windows.

### Create and activate a virtual environment

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
pip install -r requirements.txt
```

### Create database migrations and migrate

```powershell
python manage.py makemigrations billing
python manage.py migrate
```

### Create an admin account

```powershell
python manage.py createsuperuser
```

### Start the development server

```powershell
python manage.py runserver
```

The application will be available at:

`http://127.0.0.1:8000/`

API base URL:

`http://127.0.0.1:8000/api/`

## 2. Database Configuration

The project uses SQLite by default for local development.

To use PostgreSQL, first create a database named `wallet_billing` and configure the following environment variables in PowerShell:

```powershell
$env:DB_ENGINE="postgres"
$env:DB_NAME="wallet_billing"
$env:DB_USER="postgres"
$env:DB_PASSWORD="your_postgres_password"
$env:DB_HOST="localhost"
$env:DB_PORT="5432"
```

Then run:

```powershell
python manage.py migrate
python manage.py runserver
```

For local SQLite development, no additional database configuration is required.

## 3. Authentication and User Roles

The application supports two types of users:

- **USER:** Can recharge a wallet, create consultation sessions, and manage their sessions.
- **PROVIDER:** Can view assigned sessions and accept consultation requests.

JWT authentication is used to secure the APIs.

### Register a customer

**POST** `/api/auth/register/`

```json
{
    "username": "customer1",
    "email": "customer@example.com",
    "password": "Pass12345",
    "role": "USER"
}
```

### Register a provider

**POST** `/api/auth/register/`

```json
{
    "username": "provider1",
    "email": "provider@example.com",
    "password": "Pass12345",
    "role": "PROVIDER"
}
```

### Generate JWT token

**POST** `/api/auth/token/`

```json
{
    "username": "customer1",
    "password": "Pass12345"
}
```

Use the returned access token in the Authorization header:

```http
Authorization: Bearer <access_token>
```

Use separate access tokens for customers and providers.

## 4. Wallet Recharge and Session Workflow

The following steps describe the complete consultation workflow.

### Step 1: Create a wallet recharge

**POST** `/api/wallet/recharges/`

```json
{
    "amount": "1000.00"
}
```

A recharge reference is generated with an initial `pending` status.

### Step 2: Complete the mock payment

**POST** `/api/wallet/recharges/callback/`

```json
{
    "reference": "PASTE_GENERATED_REFERENCE",
    "success": true
}
```

Once the callback succeeds, the recharge amount is added to the user's wallet.

Repeated callbacks for the same successful recharge do not add the amount again.

### Step 3: Check wallet balance

**GET** `/api/wallet/`

The current wallet balance is returned.

### Step 4: Create a consultation session

**POST** `/api/sessions/create/`

```json
{
    "per_minute_cost": "50.00"
}
```

The session is initially created with the `unassigned` status.

### Step 5: Assign a provider

**POST** `/api/sessions/{id}/assign/`

```json
{
    "provider_id": 2
}
```

Replace the provider ID with the actual provider user ID.

### Step 6: Provider accepts the session

**POST** `/api/sessions/{id}/accept/`

This request must use the assigned provider's access token.

The session status changes to `accepted_by_provider`.

### Step 7: Start the consultation

**POST** `/api/sessions/{id}/start/`

The session can start only after provider acceptance and successful wallet balance validation.

The minimum required balance is five times the per-minute session cost.

### Step 8: Trigger session billing

**POST** `/api/sessions/{id}/bill/`

The API calculates the elapsed complete minutes and deducts the corresponding amount from the wallet.

Repeated billing requests do not charge an already billed minute again.

### Step 9: End the consultation

**POST** `/api/sessions/{id}/end/`

Either the customer or assigned provider can end an active session.

### Step 10: Verify transactions and session details

Use these APIs to verify the final results:

- `GET /api/wallet/`
- `GET /api/wallet/transactions/`
- `GET /api/sessions/`

## 5. Insufficient Wallet Balance

A session cannot start unless the wallet contains at least five minutes' worth of session charges.

For example:

- Per-minute cost: ₹50
- Minimum starting balance: ₹250
- Available wallet balance: ₹200

In this case, the session start request returns HTTP 400.

If the wallet balance runs out during an active consultation, the system automatically completes the session when it attempts to charge the next unpaid minute.

For example, with a ₹250 wallet balance and a ₹50 per-minute rate:

- Five minutes can be billed.
- The sixth minute cannot be charged.
- The session is automatically completed.
- The remaining wallet balance is ₹0.

The session records the following details:

```text
status = completed
ended_by = system
end_reason = insufficient_balance
```

The actual session duration is also stored.

## 6. Automated Testing

The project includes automated tests for the main business scenarios.

Run the test suite using:

```powershell
python manage.py test billing -v 2
```

The tests cover:

1. Preventing session start when the wallet balance is below the minimum requirement.
2. Successful recharge, session creation, billing for two minutes, and session completion.
3. Automatic session termination when the wallet cannot cover the next minute.
4. Rejecting invalid session state transitions with HTTP 400.
5. Preventing duplicate wallet credits when the same recharge callback is received multiple times.
6. Preventing duplicate deductions when billing is triggered repeatedly for the same minute.

## 7. API Reference

| Method | Endpoint | Access |
|---|---|---|
| POST | `/api/auth/register/` | Public |
| POST | `/api/auth/token/` | Public |
| POST | `/api/auth/token/refresh/` | Public |
| GET | `/api/auth/me/` | Authenticated |
| GET | `/api/wallet/` | USER |
| POST | `/api/wallet/recharges/` | USER |
| POST | `/api/wallet/recharges/callback/` | Mock callback |
| GET | `/api/wallet/transactions/` | USER |
| GET | `/api/sessions/` | Authenticated |
| POST | `/api/sessions/create/` | USER |
| POST | `/api/sessions/{id}/assign/` | USER |
| POST | `/api/sessions/{id}/accept/` | Assigned PROVIDER |
| POST | `/api/sessions/{id}/start/` | USER |
| POST | `/api/sessions/{id}/bill/` | Session participant |
| POST | `/api/sessions/{id}/end/` | Session participant |

## 8. Database Design

The application uses the following main models:

- **User:** Stores customer and provider information.
- **Wallet:** Maintains the prepaid balance for each user.
- **RechargeTransaction:** Stores recharge amount, reference, and payment status.
- **WalletTransaction:** Maintains a record of wallet credits and billing deductions.
- **ConsultationSession:** Stores provider assignment, session status, billing rate, duration, and total charges.

### Entity Relationship Diagram

The following diagram illustrates the relationships between the main database models.

```mermaid
erDiagram
    USER ||--|| WALLET : owns
    USER ||--o{ RECHARGE_TRANSACTION : creates
    WALLET ||--o{ WALLET_TRANSACTION : contains
    USER ||--o{ CONSULTATION_SESSION : books
    USER o|--o{ CONSULTATION_SESSION : provides

    USER {
        int id PK
        string username
        string email
        string role
    }

    WALLET {
        int id PK
        int user_id FK
        decimal balance
    }

    RECHARGE_TRANSACTION {
        int id PK
        int user_id FK
        decimal amount
        uuid reference UK
        string status
    }

    WALLET_TRANSACTION {
        int id PK
        int wallet_id FK
        string kind
        decimal amount
        string reference UK
    }

    CONSULTATION_SESSION {
        int id PK
        int user_id FK
        int provider_id FK
        string status
        decimal per_minute_cost
        int billed_minutes
        decimal total_charged
        datetime started_at
        datetime ended_at
        string ended_by
        string end_reason
        int actual_duration_seconds
    }
```

## 9. Implementation Details

A few important implementation decisions:

- Database transactions are used to maintain consistency during wallet updates and billing operations.
- Recharge references prevent the same successful payment callback from crediting the wallet more than once.
- Every billed minute has a unique transaction reference to avoid duplicate deductions.
- Wallet balance validation prevents negative balances.
- Session status validation ensures that only valid state transitions are allowed.
- The per-minute rate is stored with the session and remains fixed during its lifecycle.
- Billing is triggered through an API endpoint, without requiring a separate background worker.

## 10. Project Structure

```text
django_wallet_billing/
│
├── billing/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── services.py
│   ├── permissions.py
│   ├── urls.py
│   ├── admin.py
│   └── tests.py
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── docs/
│   └── ER-Diagram.md
│
├── manage.py
├── requirements.txt
└── README.md
```

## Conclusion

This application provides a backend solution for prepaid consultation billing, covering wallet management, secure user authentication, session lifecycle management, and accurate per-minute billing.

The implementation focuses on maintaining wallet consistency, handling duplicate requests safely, and ensuring reliable session state management.

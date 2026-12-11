# Django Wallet-Based Per-Minute Session Billing

Implementation of the supplied assignment using **Django + Django REST Framework + PostgreSQL**. SQLite is configured as the default for quick local development and tests.

## 1. Setup (Windows PowerShell)

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations billing
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

API base URL: `http://127.0.0.1:8000/api/`

## 2. PostgreSQL setup

Create a database, for example `wallet_billing`, then set environment variables before running migrations:

```powershell
$env:DB_ENGINE="postgres"
$env:DB_NAME="wallet_billing"
$env:DB_USER="postgres"
$env:DB_PASSWORD="your_postgres_password"
$env:DB_HOST="localhost"
$env:DB_PORT="5432"
python manage.py migrate
python manage.py runserver
```

For SQLite, leave `DB_ENGINE` unset or set it to `sqlite`.

## 3. Authentication and roles

Register a customer and provider. Both are regular Django users with a `role`.

`POST /api/auth/register/`
```json
{"username":"customer1","email":"customer@example.com","password":"Pass12345","role":"USER"}
```
```json
{"username":"provider1","email":"provider@example.com","password":"Pass12345","role":"PROVIDER"}
```

Get JWT tokens: `POST /api/auth/token/`
```json
{"username":"customer1","password":"Pass12345"}
```
Use the returned access token in Postman:
`Authorization: Bearer <access_token>`

## 4. Postman end-to-end flow

Use separate Postman requests or environments for customer and provider tokens.

1. **Create recharge** — customer token  
   `POST /api/wallet/recharges/`
   ```json
   {"amount":"1000.00"}
   ```
   Copy the returned `reference`.

2. **Complete mock payment** — no JWT required for this mock callback  
   `POST /api/wallet/recharges/callback/`
   ```json
   {"reference":"PASTE_REFERENCE_HERE","success":true}
   ```
   Send the exact same callback again. Wallet balance must not increase a second time.

3. **Check wallet** — customer token  
   `GET /api/wallet/`  
   Expected balance after a ₹1,000 recharge: `1000.00`.

4. **Create session** — customer token  
   `POST /api/sessions/create/`
   ```json
   {"per_minute_cost":"50.00"}
   ```
   Save the session `id`. The start rule requires at least 5 × ₹50 = ₹250.

5. **Assign provider** — customer token  
   `POST /api/sessions/<id>/assign/`
   ```json
   {"provider_id":2}
   ```
   Replace `2` with the provider's actual user ID.

6. **Provider accepts** — provider token  
   `POST /api/sessions/<id>/accept/`  
   No request body.

7. **Start session** — customer token  
   `POST /api/sessions/<id>/start/`

8. **Trigger billing** — customer or assigned provider token  
   `POST /api/sessions/<id>/bill/`  
   Billing charges each newly elapsed complete minute. For a quick manual test, wait 60+ seconds between start and bill. Automated tests simulate elapsed time so they run quickly.

9. **End session** — customer or assigned provider token  
   `POST /api/sessions/<id>/end/`

10. **Verify**  
    `GET /api/wallet/`, `GET /api/wallet/transactions/`, `GET /api/sessions/`.

## 5. How to test insufficient balance and auto-stop

- Create a session at ₹50/minute.
- Ensure wallet has ₹250 or more to pass the minimum-start rule.
- Start the session with ₹250 in the wallet.
- Let six complete minutes elapse, then call `/bill/`.
- The service charges five minutes (₹250), cannot pay for minute six, and ends the session with:
  - `status = completed`
  - `ended_by = system`
  - `end_reason = insufficient_balance`
  - wallet balance never below zero.

Example: with the required starting balance of ₹250 and a rate of ₹50/minute, five minutes can be charged. When billing attempts minute six, the session is completed automatically and the remaining balance stays ₹0.

## 6. Run automated tests

```powershell
python manage.py test billing -v 2
```

The test suite covers:
1. Less than five minutes' balance cannot start.
2. Happy path with two minutes billed and session ended.
3. Wallet runs out; system ends session without negative balance.
4. Invalid end transition returns HTTP 400.
5. Duplicate successful recharge callback credits only once.
6. Duplicate billing call does not charge the same minute twice.

## 7. Main API endpoints

| Method | Endpoint | Role |
|---|---|---|
| POST | `/api/auth/register/` | Public |
| POST | `/api/auth/token/` | Public |
| GET | `/api/auth/me/` | Authenticated |
| GET | `/api/wallet/` | USER |
| POST | `/api/wallet/recharges/` | USER |
| POST | `/api/wallet/recharges/callback/` | Mock webhook |
| GET | `/api/wallet/transactions/` | USER |
| POST | `/api/sessions/create/` | USER |
| POST | `/api/sessions/{id}/assign/` | USER |
| POST | `/api/sessions/{id}/accept/` | Assigned PROVIDER |
| POST | `/api/sessions/{id}/start/` | USER |
| POST | `/api/sessions/{id}/bill/` | Session participant |
| POST | `/api/sessions/{id}/end/` | Session participant |
| GET | `/api/sessions/` | Authenticated participant |

## 8. Design decisions

- Recharge callback is idempotent: only a `pending` recharge can credit the wallet.
- Each billed minute has a unique reference (`session:<id>:minute:<n>`) and a wallet transaction record.
- Wallet and session updates use database transactions and row locks for safer concurrent requests (PostgreSQL provides the intended row-level locking; SQLite is for local development/testing).
- Session rate is stored on the session and is not editable through the API after creation.
- The API uses JWT and role-based permissions.
- Billing is triggered synchronously by the `/bill/` endpoint; no background worker is required by the assignment.

## 9. AI disclosure

AI assistance was used to scaffold and document this implementation. Review, run, and understand the code before submission. In particular, explain the state transitions, transaction boundaries, idempotency keys, and billing calculations during your interview.


# Database ER Diagram

This diagram represents the database architecture of the Django Wallet Billing System.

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

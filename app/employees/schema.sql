CREATE TABLE IF NOT EXISTS employees (
    id text PRIMARY KEY CHECK (id ~ '^E[0-9]{3}$'),
    name text NOT NULL,
    email text NOT NULL UNIQUE,
    department text NOT NULL,
    role text NOT NULL CHECK (role IN ('employee', 'hr'))
);

CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id text NOT NULL REFERENCES employees (id),
    leave_type text NOT NULL CHECK (leave_type IN ('annual', 'sick')),
    entitled int NOT NULL CHECK (entitled >= 0),
    used int NOT NULL CHECK (used >= 0),
    PRIMARY KEY (employee_id, leave_type)
);

CREATE TABLE IF NOT EXISTS assets (
    asset_tag text PRIMARY KEY,
    employee_id text NOT NULL REFERENCES employees (id),
    kind text NOT NULL,
    model text NOT NULL,
    assigned_on date NOT NULL
);

-- Tickets raised through the helpdesk. Numbers come from the database, so they keep
-- counting across restarts and stay unique when two requests arrive at once.
CREATE TABLE IF NOT EXISTS tickets (
    number int GENERATED ALWAYS AS IDENTITY (START WITH 1001) PRIMARY KEY,
    employee_id text NOT NULL REFERENCES employees (id),
    category text NOT NULL CHECK (category IN ('hr', 'it')),
    summary text NOT NULL CHECK (length(summary) BETWEEN 1 AND 120),
    details text NOT NULL DEFAULT '' CHECK (length(details) <= 1000),
    created_at timestamptz NOT NULL DEFAULT now()
);

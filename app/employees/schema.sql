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

-- Sample data for a fictional company. None of these people are real.
-- Insert, or reset to these values if the row exists ("upsert"). Nothing is deleted, so
-- tickets that refer to employees survive a rerun of setup (Docker runs it every start).

INSERT INTO employees (id, name, email, department, role) VALUES
    ('E101', 'Priya Sharma', 'priya.sharma@lumora.example', 'People & Culture', 'hr'),
    ('E102', 'Rahul Verma', 'rahul.verma@lumora.example', 'Engineering', 'employee'),
    ('E103', 'Anita Rao', 'anita.rao@lumora.example', 'Engineering', 'employee'),
    ('E104', 'Vikram Singh', 'vikram.singh@lumora.example', 'Finance', 'employee'),
    ('E105', 'Meera Iyer', 'meera.iyer@lumora.example', 'Sales', 'employee')
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name, email = EXCLUDED.email,
    department = EXCLUDED.department, role = EXCLUDED.role;

INSERT INTO leave_balances (employee_id, leave_type, entitled, used) VALUES
    ('E101', 'annual', 24, 5),  ('E101', 'sick', 12, 1),
    ('E102', 'annual', 24, 9),  ('E102', 'sick', 12, 2),
    ('E103', 'annual', 24, 14), ('E103', 'sick', 12, 0),
    ('E104', 'annual', 24, 2),  ('E104', 'sick', 12, 6),
    ('E105', 'annual', 24, 20), ('E105', 'sick', 12, 3)
ON CONFLICT (employee_id, leave_type) DO UPDATE SET
    entitled = EXCLUDED.entitled, used = EXCLUDED.used;

INSERT INTO assets (asset_tag, employee_id, kind, model, assigned_on) VALUES
    ('LUM-L-0101', 'E101', 'laptop', 'ThinkPad T14', '2025-02-10'),
    ('LUM-L-0102', 'E102', 'laptop', 'ThinkPad T14', '2024-03-11'),
    ('LUM-L-0103', 'E103', 'laptop', 'ThinkPad T480', '2022-01-17'),
    ('LUM-L-0104', 'E104', 'laptop', 'ThinkPad T14', '2025-06-02'),
    ('LUM-L-0105', 'E105', 'laptop', 'ThinkPad T14', '2024-09-23'),
    ('LUM-P-0105', 'E105', 'phone', 'Pixel 8', '2024-09-23')
ON CONFLICT (asset_tag) DO UPDATE SET
    employee_id = EXCLUDED.employee_id, kind = EXCLUDED.kind,
    model = EXCLUDED.model, assigned_on = EXCLUDED.assigned_on;

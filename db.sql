-- 1. Create Products table
CREATE TABLE products (
    product_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    price NUMERIC(10, 2) CHECK (price > 0),
    stock_quantity INTEGER DEFAULT 0
);

-- 2. Create Customers table
CREATE TABLE customers (
    customer_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE,
    country VARCHAR(50) DEFAULT 'USA'
);

-- 3. Create Orders table (The "Join" table)
CREATE TABLE orders (
    order_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    product_id INTEGER REFERENCES products(product_id),
    order_date DATE DEFAULT CURRENT_DATE,
    quantity INTEGER CHECK (quantity > 0),
    status VARCHAR(20) DEFAULT 'shipped'
);

-- Insert Products
INSERT INTO products (product_name, category, price, stock_quantity) VALUES
('Quantum Laptop', 'Electronics', 1200.00, 15),
('Ergo Mouse', 'Electronics', 45.00, 100),
('Standing Desk', 'Furniture', 350.00, 5),
('4K Monitor', 'Electronics', 300.00, 0), -- Out of stock for testing
('Mesh Chair', 'Furniture', 200.00, 20);

-- Insert Customers
INSERT INTO customers (first_name, last_name, email, country) VALUES
('Alice', 'Smith', 'alice@example.com', 'USA'),
('Bob', 'Jones', 'bob@uk-corp.co.uk', 'UK'),
('Charlie', 'Davis', 'charlie@gmail.com', 'USA'),
('Diana', 'Prince', 'diana@themyscira.com', 'UK');

-- Insert Orders
INSERT INTO orders (customer_id, product_id, order_date, quantity) VALUES
(1, 1, '2026-01-15', 1), -- Alice bought a laptop
(2, 2, '2026-02-01', 2), -- Bob bought 2 mice
(2, 3, '2026-02-10', 1), -- Bob bought a desk
(4, 1, '2026-02-14', 1), -- Diana bought a laptop
(1, 5, '2026-02-20', 3); -- Alice bought 3 chairs
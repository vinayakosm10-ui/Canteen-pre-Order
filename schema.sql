CREATE DATABASE mini_order;
USE mini_order;

CREATE TABLE foods (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    name      VARCHAR(100) NOT NULL,
    price     INT NOT NULL,
    stock     INT NOT NULL DEFAULT 0,
    available TINYINT(1) NOT NULL DEFAULT 1,
    image     VARCHAR(255)
);

CREATE TABLE orders (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    customer   VARCHAR(100) NOT NULL,
    contact    VARCHAR(50),
    total      INT NOT NULL,
    status     ENUM('New','Preparing','Done') NOT NULL DEFAULT 'New',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    id       INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    food_id  INT NULL,
    name     VARCHAR(100) NOT NULL,
    price    INT NOT NULL,
    qty      INT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (food_id)  REFERENCES foods(id)  ON DELETE SET NULL
);

INSERT INTO foods (name, price, stock) VALUES
('Chicken Biriyani', 180, 12),
('Masala Dosa', 80, 20),
('Veg Fried Rice', 120, 3),
('Fresh Lime Soda', 40, 0);
DROP DATABASE IF EXISTS smartbite;
CREATE DATABASE smartbite;
USE smartbite;
CREATE TABLE students(student_id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20));
CREATE TABLE menu_items(item_id INT AUTO_INCREMENT PRIMARY KEY, item_name VARCHAR(150) NOT NULL, price DECIMAL(8,2) NOT NULL, stock INT NOT NULL,
  category VARCHAR(50), is_seasonal ENUM('YES','NO') DEFAULT 'NO', perishability_days INT, festival_name VARCHAR(100), CHECK (stock >= 0));
CREATE TABLE orders(order_id INT AUTO_INCREMENT PRIMARY KEY, student_id INT, order_time DATETIME DEFAULT CURRENT_TIMESTAMP, token_number INT,
  total_amount DECIMAL(10,2) DEFAULT 0, status ENUM('PENDING','READY','DELIVERED') DEFAULT 'PENDING', FOREIGN KEY(student_id) REFERENCES students(student_id));
CREATE TABLE order_items(id INT AUTO_INCREMENT PRIMARY KEY, order_id INT, item_id INT, quantity INT,
  FOREIGN KEY(order_id) REFERENCES orders(order_id), FOREIGN KEY(item_id) REFERENCES menu_items(item_id));
CREATE TABLE payments(payment_id INT AUTO_INCREMENT PRIMARY KEY, order_id INT, amount DECIMAL(10,2), payment_time DATETIME DEFAULT CURRENT_TIMESTAMP,
  mode VARCHAR(40), FOREIGN KEY(order_id) REFERENCES orders(order_id));
CREATE TABLE seasonal_items(festival_id INT AUTO_INCREMENT PRIMARY KEY, festival_name VARCHAR(100), start_date DATE, end_date DATE, item_id INT,
  FOREIGN KEY(item_id) REFERENCES menu_items(item_id));
CREATE TABLE stock_logs(log_id INT AUTO_INCREMENT PRIMARY KEY, item_id INT, change_type ENUM('ORDER','RESTOCK','EXPIRED'), quantity_changed INT,
  log_time DATETIME DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE expiry_tracker(id INT AUTO_INCREMENT PRIMARY KEY, item_id INT, expiry_date DATE, is_expired ENUM('YES','NO') DEFAULT 'NO',
  FOREIGN KEY(item_id) REFERENCES menu_items(item_id));

DELIMITER $$
CREATE TRIGGER trg_order_stock BEFORE INSERT ON order_items FOR EACH ROW
BEGIN
  -- Check and deduct in one statement so simultaneous orders cannot oversell or deadlock
  UPDATE menu_items SET stock=stock-NEW.quantity WHERE item_id=NEW.item_id AND stock>=NEW.quantity;
  IF ROW_COUNT() = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Not enough stock';
  END IF;
  INSERT INTO stock_logs(item_id,change_type,quantity_changed) VALUES(NEW.item_id,'ORDER',NEW.quantity);
END$$
CREATE TRIGGER trg_new_expiry AFTER INSERT ON menu_items FOR EACH ROW
BEGIN
  IF NEW.perishability_days > 0 THEN
    INSERT INTO expiry_tracker(item_id,expiry_date) VALUES(NEW.item_id, CURDATE() + INTERVAL NEW.perishability_days DAY);
  END IF;
END$$
CREATE TRIGGER trg_restock AFTER UPDATE ON menu_items FOR EACH ROW
BEGIN
  IF NEW.stock > OLD.stock THEN
    INSERT INTO stock_logs(item_id,change_type,quantity_changed) VALUES(NEW.item_id,'RESTOCK',NEW.stock-OLD.stock);
    IF NEW.perishability_days > 0 THEN
      INSERT INTO expiry_tracker(item_id,expiry_date) VALUES(NEW.item_id, CURDATE() + INTERVAL NEW.perishability_days DAY);
    END IF;
  END IF;
END$$
CREATE PROCEDURE calculate_bill(IN oid INT)
BEGIN
  SELECT SUM(m.price*o.quantity) AS bill FROM order_items o JOIN menu_items m USING(item_id) WHERE o.order_id=oid;
END$$
CREATE PROCEDURE mark_expired_items()
BEGIN
  INSERT INTO stock_logs(item_id,change_type,quantity_changed)
    SELECT item_id,'EXPIRED',0 FROM expiry_tracker WHERE expiry_date<CURDATE() AND is_expired='NO';
  UPDATE expiry_tracker SET is_expired='YES' WHERE expiry_date<CURDATE() AND is_expired='NO';
END$$
DELIMITER ;

INSERT INTO students(name,email,phone) VALUES
('Bristi Bisai','bristi.bisai@example.com','9840000001'),('Lakshita Gautam','lakshita.gautam@example.com','9819000002'),
('Dhaipule Thanushree','thanushree@example.com','9810900003');
INSERT INTO menu_items(item_name,price,stock,category,is_seasonal,perishability_days,festival_name) VALUES
('Veg Samosa',12,120,'Snack','NO',1,NULL),('Aloo Paratha',45,60,'Meal','NO',1,NULL),('Paneer Wrap',85,40,'Meal','NO',2,NULL),
('Masala Dosa',60,50,'Meal','NO',1,NULL),('Tea',10,300,'Beverage','NO',0,NULL),('Veg Biryani',90,50,'Meal','NO',2,NULL),
('Diwali Special Thali',150,25,'Meal','YES',2,'Diwali'),('Gulab Jamun',40,80,'Dessert','YES',2,'Winter Fest'),
('Pani Puri',30,70,'Snack','YES',1,'Holi'),('Bhapa Ilish',180,10,'Special','YES',2,'Durga Puja');
-- Winter Fest is always active right after setup, for the demo
INSERT INTO seasonal_items(festival_name,start_date,end_date,item_id) VALUES
('Winter Fest',CURDATE(),CURDATE()+INTERVAL 30 DAY,8),('Diwali','2025-10-20','2025-10-25',7),
('Holi','2025-03-20','2025-03-23',9),('Durga Puja','2025-10-01','2025-10-05',10);
INSERT INTO orders(student_id,token_number) VALUES(1,101),(2,102),(3,103);
INSERT INTO order_items(order_id,item_id,quantity) VALUES(1,1,5),(1,5,2),(2,6,2),(3,1,2),(3,4,1);
UPDATE orders SET total_amount=(SELECT ROUND(SUM(m.price*i.quantity)*1.05,2) FROM order_items i JOIN menu_items m USING(item_id) WHERE i.order_id=orders.order_id), status='DELIVERED';
INSERT INTO payments(order_id,amount,mode) SELECT order_id,total_amount,'UPI' FROM orders;

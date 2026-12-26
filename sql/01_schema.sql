-- 在空库中执行。不会清空已有数据。
SET NAMES utf8mb4;
SET time_zone='+08:00';
SET SESSION sql_mode='STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY,NO_ENGINE_SUBSTITUTION';

CREATE TABLE venue (
 id INT PRIMARY KEY AUTO_INCREMENT,
 name VARCHAR(40) NOT NULL UNIQUE,
 address VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE category (
 id INT PRIMARY KEY AUTO_INCREMENT,
 name VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE court (
 id INT PRIMARY KEY AUTO_INCREMENT,
 venue_id INT NOT NULL,
 category_id INT NOT NULL,
 name VARCHAR(40) NOT NULL,
 price DECIMAL(10,2) NOT NULL CHECK(price>0),
 active TINYINT NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 FOREIGN KEY(venue_id) REFERENCES venue(id),
 FOREIGN KEY(category_id) REFERENCES category(id),
 UNIQUE(venue_id,name),
 INDEX ix_list(venue_id,active,category_id)
) ENGINE=InnoDB;

CREATE TABLE account (
 id INT PRIMARY KEY AUTO_INCREMENT,
 login VARCHAR(32) NOT NULL UNIQUE,
 pwd VARCHAR(255) NOT NULL,
 name VARCHAR(40) NOT NULL,
 kind ENUM('admin','staff','member') NOT NULL,
 venue_id INT,
 active TINYINT NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 balance DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK(balance>=0),
 FOREIGN KEY(venue_id) REFERENCES venue(id),
 CHECK((kind='staff' AND venue_id IS NOT NULL) OR
       (kind IN ('admin','member') AND venue_id IS NULL))
) ENGINE=InnoDB;

CREATE TABLE booking (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 member_id INT NOT NULL,
 court_id INT NOT NULL,
 starts DATETIME NOT NULL,
 amount DECIMAL(10,2) NOT NULL CHECK(amount>0),
 state ENUM('booked','using','done','cancel','absent') NOT NULL DEFAULT 'booked',
 handler_id INT,
 created DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 closed DATETIME,
 slot DATETIME GENERATED ALWAYS AS (CASE WHEN state<>'cancel' THEN starts END) STORED,
 UNIQUE KEY uq_slot(court_id,slot),
 INDEX ix_day(slot,court_id),
 INDEX ix_person(member_id,starts),
 INDEX ix_report(state,starts,court_id,handler_id,amount),
 FOREIGN KEY(member_id) REFERENCES account(id),
 FOREIGN KEY(handler_id) REFERENCES account(id),
 FOREIGN KEY(court_id) REFERENCES court(id),
 CHECK(MINUTE(starts)=0 AND SECOND(starts)=0 AND HOUR(starts) BETWEEN 8 AND 21),
 CHECK((state IN ('done','absent') AND handler_id IS NOT NULL AND closed IS NOT NULL)
    OR (state IN ('booked','using','cancel') AND handler_id IS NULL AND closed IS NULL))
) ENGINE=InnoDB;

CREATE TABLE ledger (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 member_id INT NOT NULL,
 booking_id BIGINT,
 action ENUM('credit','pay','refund') NOT NULL,
 delta DECIMAL(12,2) NOT NULL,
 created DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(booking_id,action),
 INDEX ix_flow(member_id,id),
 FOREIGN KEY(member_id) REFERENCES account(id),
 FOREIGN KEY(booking_id) REFERENCES booking(id),
 CHECK((action='credit' AND delta>0 AND booking_id IS NULL)
 OR (action='pay' AND delta<0 AND booking_id IS NOT NULL)
 OR (action='refund' AND delta>0 AND booking_id IS NOT NULL))
) ENGINE=InnoDB;

CREATE VIEW v_order AS
 SELECT b.id,b.member_id,b.court_id,b.handler_id,b.starts,b.amount,b.state,b.closed,
 c.venue_id,v.name AS venue,c.name AS court,k.id AS category_id,k.name AS category,
 m.name AS customer,h.name AS handler
 FROM booking b JOIN court c ON c.id=b.court_id JOIN venue v ON v.id=c.venue_id
 JOIN category k ON k.id=c.category_id JOIN account m ON m.id=b.member_id
 LEFT JOIN account h ON h.id=b.handler_id;

CREATE VIEW v_rental AS SELECT * FROM v_order WHERE state='done';

DELIMITER //
CREATE PROCEDURE sp_credit(IN uid INT, IN money_in DECIMAL(10,2))
BEGIN
 DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
 START TRANSACTION;
 IF money_in IS NULL OR money_in<=0 OR money_in>10000 THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='单次充值应在 0.01 至 10000 元之间';
 END IF;
 UPDATE account SET balance=balance+money_in WHERE id=uid AND kind='member' AND active=1;
 IF ROW_COUNT()<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='会员不可用'; END IF;
 INSERT INTO ledger(member_id,action,delta) VALUES(uid,'credit',money_in);
 COMMIT;
END//

CREATE PROCEDURE sp_book(IN uid INT,IN cid INT,IN ts DATETIME,IN quoted DECIMAL(10,2))
BEGIN
 DECLARE fee DECIMAL(10,2);
 DECLARE EXIT HANDLER FOR 1062 BEGIN ROLLBACK; SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='时段已被预约，请重新选择'; END;
 DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
 START TRANSACTION;
 SELECT price INTO fee FROM court WHERE id=cid AND active=1 FOR UPDATE;
 IF fee IS NULL OR quoted IS NULL OR fee<>quoted THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='场地已停用或价格有变，请刷新';
 END IF;
 IF ts IS NULL OR ts<=NOW() OR ts>=CURDATE()+INTERVAL 7 DAY OR HOUR(ts) NOT BETWEEN 8 AND 21
    OR MINUTE(ts)<>0 OR SECOND(ts)<>0 THEN
   SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='请选择七日内尚未开始的营业整点';
 END IF;
 UPDATE account SET balance=balance-fee WHERE id=uid AND kind='member' AND active=1 AND balance>=fee;
 IF ROW_COUNT()<>1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='余额不足或会员不可用'; END IF;
 INSERT INTO booking(member_id,court_id,starts,amount) VALUES(uid,cid,ts,fee);
 INSERT INTO ledger(member_id,booking_id,action,delta) VALUES(uid,LAST_INSERT_ID(),'pay',-fee);
 COMMIT;
END//

CREATE PROCEDURE sp_handle(IN uid INT,IN bid BIGINT,IN op VARCHAR(10))
BEGIN
 DECLARE mid,vid,allowed INT;
 DECLARE fee DECIMAL(10,2);
 DECLARE ts DATETIME;
 DECLARE old_state VARCHAR(10);
 DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
 START TRANSACTION;
 SELECT b.member_id,b.amount,b.starts,b.state,c.venue_id INTO mid,fee,ts,old_state,vid
 FROM booking b JOIN court c ON b.court_id=c.id WHERE b.id=bid FOR UPDATE;
 IF mid IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='无此订单'; END IF;
 IF op='cancel' AND uid=mid AND old_state='booked' AND NOW()<ts THEN
   UPDATE booking SET state='cancel' WHERE id=bid;
   UPDATE account SET balance=balance+fee WHERE id=mid;
   INSERT INTO ledger(member_id,booking_id,action,delta) VALUES(mid,bid,'refund',fee);
 ELSE
   SELECT id INTO allowed FROM account WHERE id=uid AND active=1 AND kind='staff' AND venue_id=vid FOR UPDATE;
   IF allowed IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='无权操作或已过退订时间'; END IF;
   IF op='using' AND old_state='booked' AND NOW()>=ts AND NOW()<ts+INTERVAL 1 HOUR THEN
     UPDATE booking SET state='using' WHERE id=bid;
   ELSEIF (op='done' AND old_state='using') OR
          (op='absent' AND old_state='booked' AND NOW()>=ts+INTERVAL 1 HOUR) THEN
     UPDATE booking SET state=op,handler_id=uid,closed=NOW() WHERE id=bid;
   ELSE SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='当前时间或订单状态不允许此操作';
   END IF;
 END IF;
 COMMIT;
END//
DELIMITER ;

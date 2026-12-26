-- 仅在空的演示环境执行一次，演示账号密码均为 Sport1234
SET NAMES utf8mb4;
SET time_zone='+08:00';
START TRANSACTION;
INSERT INTO venue(name,address) VALUES ('鄞州运动中心','宁波市鄞州区学府路 18 号'),('东钱湖体育馆','宁波市东钱湖环湖路 56 号');
INSERT INTO category(name) VALUES ('羽毛球'),('篮球'),('网球'),('乒乓球');
INSERT INTO court(venue_id,category_id,name,price) VALUES
 (1,1,'羽毛球 A1',48),(1,1,'羽毛球 A2',48),(1,2,'篮球半场 B1',120),
 (2,3,'室外网球 T1',88),(2,4,'乒乓球 P1',28),(2,1,'羽毛球 A1',38);
INSERT INTO account(login,pwd,name,kind,venue_id) VALUES
 ('admin','scrypt:32768:8:1$9Mk7HSdtdpjVlhqc$f9a3569ae520ac4ee9d6c26067733508cff6f026220d1c8e16287cf4a594888ecaa09e55ec62af7c109f2aee8f5be22744a9cecd5b8ff3ddc56e1757b6528af6','运营中心','admin',NULL),('east','scrypt:32768:8:1$nB6DC7xSVYkQ3jcv$b578aec2b791d373de535e3a110aec1c59549e67253b32f806da80213d2c1f94f58683fb3ea69fb877a7013c616b726c0b6c7f254191945efbddbb57bd60d600','陈宇','staff',1),
 ('lake','scrypt:32768:8:1$CDORlm0LFRCd2V1r$e04585da8bf21977a03108fce8b5761e1ba75b8120fed490da90e505b2b7966444114035ae8d8cee532842ea475da7d9ab1dbdf5d35962ff5df5812642589078','林雨','staff',2),('demo','scrypt:32768:8:1$pW8uO5ItNjumbrxJ$8a24ec078e62c625642d8a0747c3ecae014cab0ed28f189841729b81e7e1262f0d56f06b06292992079990a7303c82b55ce20c54826a77f21c65b72a0d999a24','周宁','member',NULL);
INSERT INTO booking(member_id,court_id,starts,amount,state,handler_id,closed) VALUES
 (4,1,CURDATE()-INTERVAL 2 DAY+INTERVAL 10 HOUR,48,'done',2,CURDATE()-INTERVAL 2 DAY+INTERVAL 11 HOUR),
 (4,1,CURDATE()-INTERVAL 1 DAY+INTERVAL 10 HOUR,48,'done',2,CURDATE()-INTERVAL 1 DAY+INTERVAL 11 HOUR),
 (4,3,CURDATE()-INTERVAL 1 DAY+INTERVAL 14 HOUR,120,'done',2,CURDATE()-INTERVAL 1 DAY+INTERVAL 15 HOUR),
 (4,4,CURDATE()-INTERVAL 3 DAY+INTERVAL 9 HOUR,88,'done',3,CURDATE()-INTERVAL 3 DAY+INTERVAL 10 HOUR),
 (4,6,CURDATE()-INTERVAL 4 DAY+INTERVAL 8 HOUR,38,'done',3,CURDATE()-INTERVAL 4 DAY+INTERVAL 9 HOUR);
INSERT INTO booking(member_id,court_id,starts,amount,state) VALUES
 (4,2,CURDATE()-INTERVAL 1 DAY+INTERVAL 18 HOUR,48,'using'),
 (4,1,CURDATE()-INTERVAL 1 DAY+INTERVAL 20 HOUR,48,'booked'),
 (4,1,CURDATE()+INTERVAL 1 DAY+INTERVAL 18 HOUR,48,'booked'),
 (4,3,CURDATE()+INTERVAL 1 DAY+INTERVAL 19 HOUR,120,'booked');
INSERT INTO booking(member_id,court_id,starts,amount)
 SELECT 4,3,CURDATE()+INTERVAL HOUR(NOW()) HOUR,120 WHERE HOUR(NOW()) BETWEEN 8 AND 21;
UPDATE booking SET created=starts-INTERVAL 2 HOUR WHERE starts<=NOW();
INSERT INTO ledger(member_id,action,delta,created) VALUES (4,'credit',1200,CURDATE()-INTERVAL 6 DAY);
INSERT INTO ledger(member_id,booking_id,action,delta,created) SELECT member_id,id,'pay',-amount,created FROM booking;
UPDATE account SET balance=(SELECT SUM(delta) FROM ledger WHERE member_id=4) WHERE id=4;
COMMIT;

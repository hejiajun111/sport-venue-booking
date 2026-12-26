SET NAMES utf8mb4;
-- 前三条结果应为空
SELECT a.id,a.balance,COALESCE(SUM(l.delta),0) AS expected
FROM account a LEFT JOIN ledger l ON l.member_id=a.id WHERE a.kind='member'
GROUP BY a.id,a.balance HAVING a.balance<>expected;
SELECT court_id,slot,COUNT(*) FROM booking WHERE slot IS NOT NULL
GROUP BY court_id,slot HAVING COUNT(*)>1;
SELECT b.id FROM booking b LEFT JOIN ledger l ON l.booking_id=b.id
GROUP BY b.id,b.state,b.amount,b.member_id
HAVING COUNT(l.id)<>IF(b.state='cancel',2,1)
 OR SUM(l.delta)<>IF(b.state='cancel',0,-b.amount) OR MIN(l.member_id)<>b.member_id OR MAX(l.member_id)<>b.member_id;
SELECT court_id,venue,court,COUNT(*) hours_used,SUM(amount) revenue FROM v_rental GROUP BY court_id,venue,court;
SELECT category_id,category,COUNT(*) hours_used,SUM(amount) revenue FROM v_rental GROUP BY category_id,category;
SELECT handler_id,handler,COUNT(*) hours_used,SUM(amount) revenue FROM v_rental GROUP BY handler_id,handler;
EXPLAIN SELECT id FROM booking WHERE court_id=1 AND slot=CURDATE()+INTERVAL 1 DAY+INTERVAL 18 HOUR;
EXPLAIN SELECT court_id,SUM(amount) FROM booking WHERE state='done' AND starts>=CURDATE()-INTERVAL 30 DAY AND starts<CURDATE()+INTERVAL 1 DAY GROUP BY court_id;

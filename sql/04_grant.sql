-- DBA 先创建专用的 sport_app@127.0.0.1，视图和过程由稳定的数据库所有者创建。
GRANT SELECT ON sport.* TO 'sport_app'@'127.0.0.1';
GRANT INSERT,UPDATE ON sport.venue TO 'sport_app'@'127.0.0.1';
GRANT INSERT,UPDATE ON sport.court TO 'sport_app'@'127.0.0.1';
GRANT INSERT(login,pwd,name,kind,venue_id),UPDATE(login,name,venue_id,active)
 ON sport.account TO 'sport_app'@'127.0.0.1';
GRANT EXECUTE ON PROCEDURE sport.sp_credit TO 'sport_app'@'127.0.0.1';
GRANT EXECUTE ON PROCEDURE sport.sp_book TO 'sport_app'@'127.0.0.1';
GRANT EXECUTE ON PROCEDURE sport.sp_handle TO 'sport_app'@'127.0.0.1';
GRANT UPDATE ON sport.platform_settings TO 'sport_app'@'127.0.0.1';
GRANT UPDATE(pwd) ON sport.account TO 'sport_app'@'127.0.0.1';

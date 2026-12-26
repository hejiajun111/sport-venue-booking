SET NAMES utf8mb4;
CREATE TABLE IF NOT EXISTS platform_settings (
 id INT PRIMARY KEY,
 notice VARCHAR(180) NOT NULL,
 registration TINYINT NOT NULL DEFAULT 1 CHECK(registration IN (0,1)),
 days_ahead INT NOT NULL DEFAULT 7 CHECK(days_ahead BETWEEN 1 AND 7),
 credit_limit DECIMAL(10,2) NOT NULL DEFAULT 10000 CHECK(credit_limit>0 AND credit_limit<=10000),
 CHECK(id=1)
) ENGINE=InnoDB;
INSERT IGNORE INTO platform_settings(id,notice) VALUES(1,'开场前可全额退订，请在预约时段内到前台签到。本站仅供课程演示，充值不涉及真实支付。');

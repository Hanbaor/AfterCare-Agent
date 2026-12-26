CREATE TABLE IF NOT EXISTS ai_merchant_return_event (
  application_id BIGINT NOT NULL,
  operation_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  store_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  actor VARCHAR(64) NOT NULL,
  decision ENUM('approve','reject','receive') NOT NULL,
  before_status TINYINT NOT NULL,
  after_status TINYINT NOT NULL,
  buyer_note VARCHAR(300) NOT NULL DEFAULT '',
  recorded_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (application_id, operation_id),
  KEY merchant_return_timeline (application_id, recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ai_cart_command (
  member_id BIGINT NOT NULL, operation_id CHAR(36) NOT NULL,
  payload TEXT NOT NULL, receipt JSON NOT NULL, created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (member_id, operation_id)
) ENGINE=InnoDB;

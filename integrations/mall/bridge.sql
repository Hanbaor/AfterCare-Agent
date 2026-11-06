CREATE TABLE IF NOT EXISTS ai_return_operation (
  connector VARCHAR(32) NOT NULL, member_id BIGINT NOT NULL, operation_id CHAR(36) NOT NULL,
  payload_hash CHAR(64) NOT NULL, application_id BIGINT NOT NULL, created_at DATETIME(6) NOT NULL,
  PRIMARY KEY(connector,member_id,operation_id), UNIQUE(application_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS ai_return_item_link (
  order_item_id BIGINT PRIMARY KEY, application_id BIGINT NOT NULL UNIQUE, quantity INT NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS ai_return_rule (
  sku_code VARCHAR(64) PRIMARY KEY, rule_version VARCHAR(48) NOT NULL, window_days INT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ai_cart_command (
  member_id BIGINT NOT NULL, operation_id CHAR(36) NOT NULL,
  payload TEXT NOT NULL, receipt JSON NOT NULL, created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (member_id, operation_id)
) ENGINE=InnoDB;

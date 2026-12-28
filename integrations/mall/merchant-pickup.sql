CREATE TABLE IF NOT EXISTS ai_merchant_pickup (
  order_id BIGINT NOT NULL,
  store_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  operation_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  actor VARCHAR(64) NOT NULL,
  buyer_note VARCHAR(300) NOT NULL DEFAULT '',
  ready_at DATETIME(6) NOT NULL,
  PRIMARY KEY (order_id, store_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

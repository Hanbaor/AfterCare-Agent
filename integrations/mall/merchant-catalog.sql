CREATE TABLE IF NOT EXISTS ai_merchant_product (
  product_id BIGINT NOT NULL,
  store_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  PRIMARY KEY (product_id),
  KEY merchant_products (store_id, product_id),
  CONSTRAINT merchant_product_catalog_fk FOREIGN KEY (product_id) REFERENCES pms_product(id)
) ENGINE=InnoDB;

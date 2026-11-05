package com.macro.mall.portal.controller;

import jakarta.servlet.http.HttpServletRequest;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

/** Local showroom with simulated payment and pickup. All prices come from the mall catalog. */
@RestController
@RequestMapping("/agent-bridge/v1/shop")
public class AfterCareShop {
    private final JdbcTemplate db;
    private final HttpServletRequest request;
    private final byte[] key;
    private final Instant clock;

    public AfterCareShop(JdbcTemplate db, HttpServletRequest request, @Value("${BRIDGE_SECRET}") String secret,
                         @Value("${SCENARIO_CLOCK}") String businessTime) throws Exception {
        this.db = db;
        this.request = request;
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        key = HexFormat.of().formatHex(mac.doFinal("retail-shopping-v1".getBytes(StandardCharsets.UTF_8))).getBytes(StandardCharsets.US_ASCII);
        clock = Instant.parse(businessTime);
    }

    private void authenticate() {
        String token = request.getHeader("X-Shop-Key");
        if (token == null || !MessageDigest.isEqual(key, token.getBytes(StandardCharsets.US_ASCII)))
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    private long member(boolean lock) {
        authenticate();
        String id = request.getHeader("X-Member");
        if (id == null || !id.matches("[0-9]{1,18}")) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        var users = db.queryForList("SELECT id FROM ums_member WHERE id=? AND status=1" + (lock ? " FOR UPDATE" : ""), Long.valueOf(id));
        if (users.isEmpty()) throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        return Long.parseLong(id);
    }

    @Transactional
    @PostMapping("/guest/{id}")
    public Map<String,String> guest(@PathVariable UUID id) {
        authenticate();
        String name="sw"+id.toString().replace("-","");
        db.update("INSERT INTO ums_member(username,nickname,status,create_time) VALUES(?,'体验会员',1,NOW()) ON DUPLICATE KEY UPDATE username=VALUES(username)",name);
        Long member=db.queryForObject("SELECT id FROM ums_member WHERE username=?",Long.class,name);
        return Map.of("member", member.toString());
    }

    record Change(String sku, int quantity, int previous) {}
    record Checkout(UUID operation, String version) {}
    record Line(long product_id, String name, String sku, int quantity, long price_cents, int stock) {}
    record Cart(List<Line> lines, long total_cents, String version) {}
    record Receipt(String order_sn, String order_ref) {}

    private Cart cart(long owner, boolean lock) {
        String sql = "SELECT c.product_id,p.name,c.product_sku_code,c.quantity,s.price,"+
            "CASE WHEN p.publish_status=1 AND p.delete_status=0 THEN s.stock-COALESCE(s.lock_stock,0) ELSE 0 END "+
            "FROM oms_cart_item c JOIN pms_product p ON p.id=c.product_id JOIN pms_sku_stock s ON s.id=c.product_sku_id "+
            "WHERE c.member_id=? AND c.delete_status=0 AND p.brand_id=83099 ORDER BY s.id" + (lock ? " FOR UPDATE" : "");
        List<Line> lines = db.query(sql, (rs,i) -> new Line(rs.getLong(1),rs.getString(2),rs.getString(3),rs.getInt(4),
            rs.getBigDecimal(5).movePointRight(2).longValueExact(),Math.max(0,rs.getInt(6))), owner);
        StringBuilder content = new StringBuilder();
        long total = 0;
        for (Line line: lines) {
            total += line.price_cents * line.quantity;
            content.append(line.sku).append('/').append(line.quantity).append('/').append(line.price_cents).append(';');
        }
        return new Cart(lines,total,UUID.nameUUIDFromBytes(content.toString().getBytes(StandardCharsets.UTF_8)).toString());
    }

    @GetMapping("/cart")
    public Cart read() { return cart(member(false),false); }

    @Transactional
    @PostMapping("/cart")
    public Cart change(@RequestBody Change change) {
        long owner = member(true);
        if (change.sku == null || change.quantity < 0 || change.quantity > 99) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        var rows = db.queryForList("SELECT s.id,s.product_id,s.price,s.stock-COALESCE(s.lock_stock,0) available,p.name,p.publish_status,p.delete_status "+
            "FROM pms_sku_stock s JOIN pms_product p ON p.id=s.product_id WHERE s.sku_code=? AND p.brand_id=83099 FOR UPDATE", change.sku);
        if (rows.size()!=1) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        var product = rows.get(0);
        var prior = db.queryForList("SELECT id,quantity FROM oms_cart_item WHERE member_id=? AND product_sku_id=? AND delete_status=0",owner,product.get("id"));
        int previous = prior.isEmpty() ? 0 : ((Number)prior.get(0).get("quantity")).intValue();
        if (previous != change.previous || (change.quantity > 0 && (!Objects.equals(product.get("publish_status"),1) ||
            !Objects.equals(product.get("delete_status"),0) || change.quantity > ((Number)product.get("available")).intValue())))
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        if (change.quantity==0) {
            db.update("UPDATE oms_cart_item SET delete_status=1 WHERE member_id=? AND product_sku_id=? AND delete_status=0",owner,product.get("id"));
        } else if (previous>0) {
            db.update("UPDATE oms_cart_item SET quantity=?,modify_date=NOW() WHERE id=?",change.quantity,prior.get(0).get("id"));
        } else {
            db.update("INSERT INTO oms_cart_item(member_id,product_id,product_sku_id,product_sku_code,product_name,quantity,price,create_date,delete_status) VALUES(?,?,?,?,?,?,?,NOW(),0)",
                owner,product.get("product_id"),product.get("id"),change.sku,product.get("name"),change.quantity,product.get("price"));
        }
        return cart(owner,false);
    }

    @Transactional
    @PostMapping("/checkout")
    public Receipt checkout(@RequestBody Checkout body) {
        long owner = member(true);
        if (body.operation == null || body.version == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        String sn = "SW" + body.operation.toString().replace("-","");
        var old = db.queryForList("SELECT id,note FROM oms_order WHERE order_sn=? AND member_id=? AND delete_status=0",sn,owner);
        if (!old.isEmpty()) {
            if (!body.version.equals(old.get(0).get("note"))) throw new ResponseStatusException(HttpStatus.CONFLICT);
            return new Receipt(sn, old.get(0).get("id").toString());
        }
        Cart bag = cart(owner,true);
        if (bag.lines.isEmpty() || !bag.version.equals(body.version)) throw new ResponseStatusException(HttpStatus.CONFLICT);
        var total = BigDecimal.valueOf(bag.total_cents,2);
        var now = Timestamp.from(clock);
        db.update("INSERT INTO oms_order(member_id,order_sn,create_time,payment_time,total_amount,pay_amount,status,confirm_status,delete_status,receiver_name,receiver_phone,delivery_company,note) "+
            "VALUES(?,?,?,?,?,?,2,0,0,'拾物体验店','00000000000','到店自提',?)",owner,sn,now,now,total,total,body.version);
        long order = db.queryForObject("SELECT LAST_INSERT_ID()", Long.class);
        for (Line l: bag.lines) {
            if (l.stock < l.quantity || db.update("UPDATE pms_sku_stock SET stock=stock-? WHERE sku_code=? AND product_id=? AND stock-COALESCE(lock_stock,0)>=?",l.quantity,l.sku,l.product_id,l.quantity)!=1)
                throw new ResponseStatusException(HttpStatus.CONFLICT);
            var unit=BigDecimal.valueOf(l.price_cents,2);
            db.update("INSERT INTO oms_order_item(order_id,order_sn,product_id,product_name,product_sku_code,product_quantity,product_price,real_amount) VALUES(?,?,?,?,?,?,?,?)",
                order,sn,l.product_id,l.name,l.sku,l.quantity,unit,unit);
            db.update("UPDATE oms_cart_item SET delete_status=1 WHERE member_id=? AND product_id=? AND product_sku_code=? AND delete_status=0",owner,l.product_id,l.sku);
        }
        return new Receipt(sn,String.valueOf(order));
    }

    @GetMapping("/orders")
    public Map<String,Object> orders(@RequestParam(defaultValue="") String keyword,
            @RequestParam(defaultValue="1") int page, @RequestParam(defaultValue="all") String state) {
        long owner=member(false);
        if(page<1 || page>1000 || keyword.length()>80 || !List.of("all","pickup","completed").contains(state))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        String condition="o.member_id=? AND o.delete_status=0 AND (o.order_sn LIKE ? OR EXISTS "+
            "(SELECT 1 FROM oms_order_item i WHERE i.order_id=o.id AND i.product_name LIKE ?))";
        if(state.equals("pickup")) condition+=" AND o.status=2 AND o.order_sn LIKE 'SW%'";
        if(state.equals("completed")) condition+=" AND o.status=3";
        String search="%"+keyword+"%";
        Long total=db.queryForObject("SELECT COUNT(*) FROM oms_order o WHERE "+condition,Long.class,owner,search,search);
        var orders=db.queryForList("SELECT CAST(o.id AS CHAR) order_ref,o.order_sn,o.status raw_status,o.create_time FROM oms_order o WHERE "+
            condition+" ORDER BY o.create_time DESC,o.id DESC LIMIT 10 OFFSET ?",owner,search,search,(page-1)*10);
        for(var order:orders) {
            var lines=db.queryForList("SELECT CAST(id AS CHAR) order_item_ref,product_id,product_name title,product_sku_code sku,"+
                "product_quantity quantity,CAST(ROUND(real_amount*product_quantity*100) AS SIGNED) amount_cents "+
                "FROM oms_order_item WHERE order_id=? ORDER BY id",order.get("order_ref"));
            order.put("items",lines);
            order.put("amount_cents",lines.stream().mapToLong(l->l.get("amount_cents")==null?0:((Number)l.get("amount_cents")).longValue()).sum());
        }
        return Map.of("items",orders,"total",total,"page",page);
    }

    @Transactional
    @PostMapping("/pickup/{order}")
    public Map<String,String> pickup(@PathVariable long order) {
        long owner=member(true);
        var rows=db.queryForList("SELECT status FROM oms_order WHERE id=? AND member_id=? AND order_sn LIKE 'SW%' AND delivery_company='到店自提' AND delete_status=0 FOR UPDATE",order,owner);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        int status=((Number)rows.get(0).get("status")).intValue();
        if(status==2) db.update("UPDATE oms_order SET status=3,confirm_status=1,receive_time=? WHERE id=?",Timestamp.from(clock),order);
        else if(status!=3) throw new ResponseStatusException(HttpStatus.CONFLICT);
        return Map.of("status","已提货");
    }
}

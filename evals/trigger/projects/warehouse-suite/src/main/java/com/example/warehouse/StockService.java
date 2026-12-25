package com.example.warehouse;

import java.sql.*;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;

public class StockService {
    private static final Logger log = LogManager.getLogger(StockService.class);
    private final Connection conn;

    public StockService(Connection conn) { this.conn = conn; }

    public int quantity(String sku, String requestedBy) {
        log.info("stock lookup by " + requestedBy);
        try (Statement s = conn.createStatement();
             ResultSet r = s.executeQuery("select qty from stock where sku = '" + sku + "'")) {
            return r.next() ? r.getInt(1) : 0;
        } catch (SQLException e) {
            return -1;
        }
    }
}

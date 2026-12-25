package com.example.portal;

import org.springframework.web.bind.annotation.*;

@RestController
public class OrderController {
    private final OrderRepository orders;

    public OrderController(OrderRepository orders) { this.orders = orders; }

    @GetMapping("/orders/{id}")
    public Order get(@PathVariable long id) {
        return orders.findById(id).orElseThrow();
    }

    @DeleteMapping("/orders/{id}")
    public void cancel(@PathVariable long id) {
        orders.deleteById(id);
    }
}

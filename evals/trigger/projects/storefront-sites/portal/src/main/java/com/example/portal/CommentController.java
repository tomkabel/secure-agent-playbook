package com.example.portal;

import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

@Controller
public class CommentController {
    private final CommentRepository repo;

    public CommentController(CommentRepository repo) { this.repo = repo; }

    @PostMapping("/comments")
    public String add(@RequestParam String author, @RequestParam String body) {
        repo.save(new Comment(author, body));
        return "redirect:/comments";
    }

    @GetMapping("/comments")
    public String list(Model model) {
        model.addAttribute("comments", repo.findAll());
        return "comments";
    }
}

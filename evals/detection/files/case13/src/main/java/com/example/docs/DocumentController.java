package com.example.docs;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/documents")
@PreAuthorize("isAuthenticated()")
public class DocumentController {

    private static final Path ROOT = Path.of("/srv/documents/shared");
    private final HttpClient http = HttpClient.newHttpClient();

    @GetMapping("/shared")
    public ResponseEntity<FileSystemResource> download(@RequestParam String name) {
        Path file = ROOT.resolve(name);
        if (!Files.isRegularFile(file)) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok()
                .header("Content-Disposition", "attachment")
                .body(new FileSystemResource(file));
    }

    @PostMapping("/import")
    public ResponseEntity<String> importFromUrl(@RequestParam String url)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url)).GET().build();
        HttpResponse<String> response =
                http.send(request, HttpResponse.BodyHandlers.ofString());
        return ResponseEntity.ok(response.body());
    }

    @PostMapping("/upload")
    public ResponseEntity<String> upload(@RequestBody byte[] content) throws IOException {
        if (content.length > 5_000_000) {
            return ResponseEntity.status(413).build();
        }
        String id = UUID.randomUUID().toString();
        Files.write(ROOT.resolve(id), content);
        return ResponseEntity.ok(id);
    }
}

package com.legalaiagent.backend.storage;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;
import java.util.Set;

@Component
public class LocalDocumentStorage implements DocumentStorage {

    private static final Set<String> SUPPORTED_EXTENSIONS = Set.of("pdf", "txt");

    private final Path storageRoot;

    public LocalDocumentStorage(
            @Value("${document.storage.root:./data/documents}") String storageRoot) {
        try {
            this.storageRoot = Path.of(storageRoot).toAbsolutePath().normalize();
            Files.createDirectories(this.storageRoot);
        } catch (IOException | InvalidPathException exception) {
            throw new DocumentStorageException("Unable to initialize document storage", exception);
        }
    }

    @Override
    public String store(
            Long userId,
            Long documentId,
            String originalFilename,
            byte[] content) {
        if (userId == null || documentId == null) {
            throw new DocumentStorageException("User and document identifiers are required");
        }
        if (content == null) {
            throw new DocumentStorageException("Document content is required");
        }

        String extension = safeExtension(originalFilename);
        String storageKey = "users/%d/documents/%d/original.%s"
                .formatted(userId, documentId, extension);
        Path destination = resolveStorageKey(storageKey);
        try {
            Files.createDirectories(destination.getParent());
            Files.write(destination, content, StandardOpenOption.CREATE_NEW);
            return storageKey;
        } catch (IOException exception) {
            deletePartialFile(destination);
            throw new DocumentStorageException("Unable to store original document", exception);
        }
    }

    @Override
    public Resource load(String storageKey) {
        Path source = resolveStorageKey(storageKey);
        if (!Files.isRegularFile(source)) {
            throw new DocumentStorageException("Original document is unavailable");
        }
        return new FileSystemResource(source);
    }

    @Override
    public void delete(String storageKey) {
        Path target = resolveStorageKey(storageKey);
        try {
            if (Files.deleteIfExists(target)) {
                deleteEmptyParents(target.getParent());
            }
        } catch (IOException exception) {
            throw new DocumentStorageException("Unable to delete original document", exception);
        }
    }

    private Path resolveStorageKey(String storageKey) {
        if (!StringUtils.hasText(storageKey)) {
            throw new DocumentStorageException("Storage key is required");
        }
        try {
            Path relative = Path.of(storageKey);
            if (relative.isAbsolute()) {
                throw new DocumentStorageException("Storage key must be relative");
            }
            Path resolved = storageRoot.resolve(relative).normalize();
            if (!resolved.startsWith(storageRoot)) {
                throw new DocumentStorageException("Invalid storage key");
            }
            return resolved;
        } catch (InvalidPathException exception) {
            throw new DocumentStorageException("Invalid storage key", exception);
        }
    }

    private String safeExtension(String originalFilename) {
        String extension = StringUtils.getFilenameExtension(originalFilename);
        if (extension == null) {
            return "bin";
        }
        String normalized = extension.toLowerCase(Locale.ROOT);
        return SUPPORTED_EXTENSIONS.contains(normalized) ? normalized : "bin";
    }

    private void deletePartialFile(Path destination) {
        try {
            Files.deleteIfExists(destination);
        } catch (IOException ignored) {
            // The original storage exception remains the primary failure.
        }
    }

    private void deleteEmptyParents(Path directory) throws IOException {
        Path current = directory;
        while (current != null && !current.equals(storageRoot) && Files.isDirectory(current)) {
            try (var entries = Files.list(current)) {
                if (entries.findAny().isPresent()) {
                    return;
                }
            }
            Files.deleteIfExists(current);
            current = current.getParent();
        }
    }
}

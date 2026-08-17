package com.legalaiagent.backend.storage;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.core.io.Resource;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class LocalDocumentStorageTest {

    @TempDir
    Path tempDirectory;

    @Test
    void storeLoadAndDeleteUseLogicalRelativeKeyAndExactBytes() throws Exception {
        LocalDocumentStorage storage = new LocalDocumentStorage(tempDirectory.toString());
        byte[] content = "%PDF-1.7\ncontract-content".getBytes();

        String storageKey = storage.store(
                1L,
                17L,
                "../../citation_v1_gold_contract.pdf",
                content);

        assertEquals("users/1/documents/17/original.pdf", storageKey);
        assertFalse(Path.of(storageKey).isAbsolute());
        Resource resource = storage.load(storageKey);
        assertArrayEquals(content, resource.getInputStream().readAllBytes());
        assertTrue(resource.exists());

        storage.delete(storageKey);

        assertFalse(resource.exists());
        assertDoesNotThrow(() -> storage.delete(storageKey));
    }

    @Test
    void maliciousFilenameCannotEscapeStorageRoot() {
        LocalDocumentStorage storage = new LocalDocumentStorage(tempDirectory.toString());

        String storageKey = storage.store(
                5L,
                9L,
                "../../../../outside.txt",
                "safe".getBytes());

        Path storedFile = tempDirectory.resolve(storageKey).normalize();
        assertTrue(storedFile.startsWith(tempDirectory.toAbsolutePath().normalize()));
        assertTrue(Files.exists(storedFile));
        assertFalse(Files.exists(tempDirectory.getParent().resolve("outside.txt")));
    }

    @Test
    void loadRejectsTraversalStorageKey() {
        LocalDocumentStorage storage = new LocalDocumentStorage(tempDirectory.toString());

        assertThrows(
                DocumentStorageException.class,
                () -> storage.load("../../outside.pdf"));
    }
}

package com.legalaiagent.backend.approval;

import org.springframework.stereotype.Component;

import java.time.LocalDateTime;

@Component
public class ApprovalClock {
    public LocalDateTime now() {
        return LocalDateTime.now();
    }
}

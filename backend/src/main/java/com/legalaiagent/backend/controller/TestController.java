package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api")
public class TestController {

    @GetMapping("/test")
    public ApiResponse<Map<String, String>> test() {
        return ApiResponse.success(Map.of("message", "Legal AI Agent Backend Running"));
    }
}

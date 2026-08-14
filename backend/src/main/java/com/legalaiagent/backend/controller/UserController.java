package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.UserRequest;
import com.legalaiagent.backend.dto.UserResponse;
import com.legalaiagent.backend.entity.UserEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.UserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/users")
@RequiredArgsConstructor
public class UserController {

    private final UserService userService;

    @GetMapping
    public ApiResponse<List<UserResponse>> list() {
        List<UserResponse> users = userService.listUsers().stream()
                .map(UserResponse::from)
                .toList();
        return ApiResponse.success(users);
    }

    @GetMapping("/{id}")
    public ApiResponse<UserResponse> get(@PathVariable Long id) {
        UserEntity user = userService.getUser(id)
                .orElseThrow(UserController::userNotFound);
        return ApiResponse.success(UserResponse.from(user));
    }

    @PostMapping
    public ApiResponse<UserResponse> create(@Valid @RequestBody UserRequest request) {
        UserEntity user = userService.createUser(toEntity(request));
        return ApiResponse.success(UserResponse.from(user));
    }

    @PutMapping("/{id}")
    public ApiResponse<UserResponse> update(
            @PathVariable Long id,
            @Valid @RequestBody UserRequest request) {
        UserEntity user = userService.updateUser(id, toEntity(request))
                .orElseThrow(UserController::userNotFound);
        return ApiResponse.success(UserResponse.from(user));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        if (!userService.deleteUser(id)) {
            throw userNotFound();
        }
        return ApiResponse.success(null);
    }

    private static BusinessException userNotFound() {
        return new BusinessException(404, "User not found");
    }

    private UserEntity toEntity(UserRequest request) {
        UserEntity user = new UserEntity();
        user.setUsername(request.getUsername());
        user.setPassword(request.getPassword());
        user.setEmail(request.getEmail());
        return user;
    }
}

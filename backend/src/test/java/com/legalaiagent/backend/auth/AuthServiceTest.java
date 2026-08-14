package com.legalaiagent.backend.auth;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.legalaiagent.backend.entity.UserEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.UserMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class AuthServiceTest {

    private static final String SECRET = "0123456789abcdef0123456789abcdef";

    private UserMapper userMapper;
    private PasswordEncoder passwordEncoder;
    private JwtService jwtService;
    private AuthService authService;

    @BeforeEach
    void setUp() {
        userMapper = mock(UserMapper.class);
        passwordEncoder = new BCryptPasswordEncoder();
        jwtService = new JwtService(SECRET, 7200);
        authService = new AuthService(userMapper, passwordEncoder, jwtService);
    }

    @Test
    void validCredentialsReturnTokenForUser() {
        UserEntity user = new UserEntity();
        user.setUsername("alice");
        user.setPassword(passwordEncoder.encode("secret123"));
        when(userMapper.selectOne(any(LambdaQueryWrapper.class))).thenReturn(user);

        LoginResponse response = authService.login(new LoginRequest("alice", "secret123"));

        assertEquals("alice", jwtService.extractUsername(response.token()));
    }

    @Test
    void invalidPasswordReturnsUnauthorizedBusinessException() {
        UserEntity user = new UserEntity();
        user.setUsername("alice");
        user.setPassword(passwordEncoder.encode("secret123"));
        when(userMapper.selectOne(any(LambdaQueryWrapper.class))).thenReturn(user);

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> authService.login(new LoginRequest("alice", "wrong-password")));

        assertEquals(401, exception.getCode());
        assertEquals("Invalid username or password", exception.getMessage());
    }
}

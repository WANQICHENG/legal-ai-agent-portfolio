package com.legalaiagent.backend.service;

import com.legalaiagent.backend.entity.UserEntity;
import com.legalaiagent.backend.mapper.UserMapper;
import com.legalaiagent.backend.service.impl.UserServiceImpl;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class UserServicePasswordTest {

    @Test
    void createUserStoresBcryptPassword() {
        UserMapper userMapper = mock(UserMapper.class);
        PasswordEncoder passwordEncoder = new BCryptPasswordEncoder();
        UserServiceImpl userService = new UserServiceImpl(userMapper, passwordEncoder);
        UserEntity user = new UserEntity();
        user.setUsername("alice");
        user.setPassword("secret123");
        user.setEmail("alice@example.com");

        userService.createUser(user);

        assertNotEquals("secret123", user.getPassword());
        assertTrue(passwordEncoder.matches("secret123", user.getPassword()));
        verify(userMapper).insert(any(UserEntity.class));
    }
}

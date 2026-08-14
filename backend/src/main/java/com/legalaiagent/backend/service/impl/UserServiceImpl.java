package com.legalaiagent.backend.service.impl;

import com.legalaiagent.backend.entity.UserEntity;
import com.legalaiagent.backend.mapper.UserMapper;
import com.legalaiagent.backend.service.UserService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

@Service
@RequiredArgsConstructor
public class UserServiceImpl implements UserService {

    private final UserMapper userMapper;
    private final PasswordEncoder passwordEncoder;

    @Override
    public List<UserEntity> listUsers() {
        return userMapper.selectList(null);
    }

    @Override
    public Optional<UserEntity> getUser(Long id) {
        return Optional.ofNullable(userMapper.selectById(id));
    }

    @Override
    public UserEntity createUser(UserEntity user) {
        LocalDateTime now = LocalDateTime.now();
        user.setPassword(passwordEncoder.encode(user.getPassword()));
        user.setCreatedTime(now);
        user.setUpdatedTime(now);
        userMapper.insert(user);
        return user;
    }

    @Override
    public Optional<UserEntity> updateUser(Long id, UserEntity user) {
        if (userMapper.selectById(id) == null) {
            return Optional.empty();
        }

        user.setId(id);
        user.setPassword(passwordEncoder.encode(user.getPassword()));
        user.setCreatedTime(null);
        user.setUpdatedTime(LocalDateTime.now());
        userMapper.updateById(user);
        return Optional.ofNullable(userMapper.selectById(id));
    }

    @Override
    public boolean deleteUser(Long id) {
        return userMapper.deleteById(id) > 0;
    }
}

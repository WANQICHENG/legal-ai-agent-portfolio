package com.legalaiagent.backend.service;

import com.legalaiagent.backend.entity.UserEntity;

import java.util.List;
import java.util.Optional;

public interface UserService {
    List<UserEntity> listUsers();
    Optional<UserEntity> getUser(Long id);
    UserEntity createUser(UserEntity user);
    Optional<UserEntity> updateUser(Long id, UserEntity user);
    boolean deleteUser(Long id);
}

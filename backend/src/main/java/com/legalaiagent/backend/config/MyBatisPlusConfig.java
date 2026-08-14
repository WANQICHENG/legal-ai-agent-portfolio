package com.legalaiagent.backend.config;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan("com.legalaiagent.backend.mapper")
public class MyBatisPlusConfig {
}

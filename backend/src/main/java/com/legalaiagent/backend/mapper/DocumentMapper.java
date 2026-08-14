package com.legalaiagent.backend.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.legalaiagent.backend.entity.DocumentEntity;
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface DocumentMapper extends BaseMapper<DocumentEntity> {
}

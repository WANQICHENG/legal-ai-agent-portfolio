package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.conditions.AbstractWrapper;
import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.mapper.DocumentMapper;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentServiceImplTest {
    @Mock
    private DocumentMapper documentMapper;

    @BeforeAll
    static void initializeMybatisMetadata() {
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(new MybatisConfiguration(), "test"),
                DocumentEntity.class);
    }

    @Test
    void createAlwaysAssignsAuthenticatedOwner() {
        DocumentEntity request = new DocumentEntity();
        request.setId(99L);
        request.setUserId(200L);
        request.setFilename("contract.txt");

        DocumentEntity created = new DocumentServiceImpl(documentMapper).create(100L, request);

        assertNull(created.getId());
        assertEquals(100L, created.getUserId());
        assertNotNull(created.getCreatedAt());
        verify(documentMapper).insert(created);
    }

    @Test
    void listFiltersByAuthenticatedOwner() {
        when(documentMapper.selectList(any())).thenReturn(List.of());

        new DocumentServiceImpl(documentMapper).list(100L);

        ArgumentCaptor<Wrapper<DocumentEntity>> wrapper = wrapperCaptor();
        verify(documentMapper).selectList(wrapper.capture());
        wrapper.getValue().getSqlSegment();
        assertTrue(parameters(wrapper).containsValue(100L));
    }

    @Test
    void deleteRequiresDocumentIdAndAuthenticatedOwner() {
        when(documentMapper.delete(any(Wrapper.class))).thenReturn(0);

        boolean deleted = new DocumentServiceImpl(documentMapper).delete(9L, 100L);

        assertFalse(deleted);
        ArgumentCaptor<Wrapper<DocumentEntity>> wrapper = wrapperCaptor();
        verify(documentMapper).delete(wrapper.capture());
        wrapper.getValue().getSqlSegment();
        assertTrue(parameters(wrapper).containsValue(9L));
        assertTrue(parameters(wrapper).containsValue(100L));
    }

    private static java.util.Map<String, Object> parameters(
            ArgumentCaptor<Wrapper<DocumentEntity>> wrapper) {
        return ((AbstractWrapper<?, ?, ?>) wrapper.getValue()).getParamNameValuePairs();
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static ArgumentCaptor<Wrapper<DocumentEntity>> wrapperCaptor() {
        return (ArgumentCaptor) ArgumentCaptor.forClass(Wrapper.class);
    }
}

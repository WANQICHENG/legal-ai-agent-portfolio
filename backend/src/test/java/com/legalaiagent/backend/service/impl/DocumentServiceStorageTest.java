package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.conditions.AbstractWrapper;
import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.mapper.DocumentMapper;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DocumentServiceStorageTest {

    @Mock
    private DocumentMapper documentMapper;

    @BeforeAll
    static void initializeMybatisMetadata() {
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(new MybatisConfiguration(), "storage-test"),
                DocumentEntity.class);
    }

    @Test
    void findOwnedRequiresBothDocumentAndUserId() {
        when(documentMapper.selectOne(any())).thenReturn(null);

        new DocumentServiceImpl(documentMapper).findOwned(17L, 100L);

        ArgumentCaptor<Wrapper<DocumentEntity>> wrapper = wrapperCaptor();
        verify(documentMapper).selectOne(wrapper.capture());
        wrapper.getValue().getSqlSegment();
        Map<String, Object> parameters = parameters(wrapper);
        assertTrue(parameters.containsValue(17L));
        assertTrue(parameters.containsValue(100L));
    }

    @Test
    void updateStorageKeyRequiresOwnerAndPersistsLogicalKey() {
        when(documentMapper.update(any(), any())).thenReturn(1);
        String storageKey = "users/100/documents/17/original.pdf";

        new DocumentServiceImpl(documentMapper).updateStorageKey(
                17L,
                100L,
                storageKey);

        ArgumentCaptor<Wrapper<DocumentEntity>> wrapper = wrapperCaptor();
        verify(documentMapper).update(any(), wrapper.capture());
        wrapper.getValue().getSqlSegment();
        Map<String, Object> parameters = parameters(wrapper);
        assertTrue(parameters.containsValue(17L));
        assertTrue(parameters.containsValue(100L));
        assertTrue(parameters.containsValue(storageKey));
    }

    @Test
    void updateStorageKeyFailsWhenOwnedDocumentWasNotUpdated() {
        when(documentMapper.update(any(), any())).thenReturn(0);

        assertThrows(
                IllegalStateException.class,
                () -> new DocumentServiceImpl(documentMapper).updateStorageKey(
                        17L,
                        100L,
                        "users/100/documents/17/original.pdf"));
    }

    private static Map<String, Object> parameters(
            ArgumentCaptor<Wrapper<DocumentEntity>> wrapper) {
        return ((AbstractWrapper<?, ?, ?>) wrapper.getValue()).getParamNameValuePairs();
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static ArgumentCaptor<Wrapper<DocumentEntity>> wrapperCaptor() {
        return (ArgumentCaptor) ArgumentCaptor.forClass(Wrapper.class);
    }
}

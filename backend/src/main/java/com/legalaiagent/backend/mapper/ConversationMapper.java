package com.legalaiagent.backend.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.legalaiagent.backend.entity.ConversationEntity;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDateTime;

public interface ConversationMapper extends BaseMapper<ConversationEntity> {
    @Select("""
            SELECT conversation_id, user_id, document_id, task_id,
                   skill_id, skill_version, review_mode, focus_dimensions,
                   custom_topics, status, next_sequence_number,
                   created_at, updated_at
            FROM conversations
            WHERE conversation_id = #{conversationId} AND user_id = #{userId}
            FOR UPDATE
            """)
    ConversationEntity selectOwnedForUpdate(
            @Param("conversationId") String conversationId,
            @Param("userId") Long userId);

    @Update("""
            UPDATE conversations
            SET next_sequence_number = next_sequence_number + 1,
                updated_at = #{updatedAt}
            WHERE conversation_id = #{conversationId}
              AND user_id = #{userId}
              AND next_sequence_number = #{expectedSequence}
            """)
    int advanceSequence(
            @Param("conversationId") String conversationId,
            @Param("userId") Long userId,
            @Param("expectedSequence") Integer expectedSequence,
            @Param("updatedAt") LocalDateTime updatedAt);
}

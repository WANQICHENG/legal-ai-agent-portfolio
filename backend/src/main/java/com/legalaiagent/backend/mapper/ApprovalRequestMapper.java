package com.legalaiagent.backend.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ApprovalRequestMapper extends BaseMapper<ApprovalRequestEntity> {
    @Select("""
            SELECT a.approval_id, a.conversation_id, a.turn_id, a.finding_id,
                   a.agent_run_id, a.approval_type, a.requested_action,
                   a.status, a.requested_by, a.created_at, a.expires_at,
                   a.decided_at, a.continuation_agent_run_id, a.lock_version
            FROM approval_requests a
            INNER JOIN conversations c ON c.conversation_id = a.conversation_id
            WHERE a.approval_id = #{approvalId} AND c.user_id = #{userId}
            LIMIT 1
            """)
    ApprovalRequestEntity selectOwned(
            @Param("approvalId") String approvalId,
            @Param("userId") Long userId);
}

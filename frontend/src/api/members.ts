import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type {
  ActivationInfo,
  CreateMemberRequest,
  CreateMemberResponse,
  ListMembersParams,
  MemberInfo,
  PageResult,
  UpdateMemberRequest,
} from "./types";

export const membersApi = {
  list(params: ListMembersParams = {}, signal?: AbortSignal): Promise<PageResult<MemberInfo>> {
    return apiRequest<PageResult<MemberInfo>>(ENDPOINTS.tenant.members, {
      query: {
        page: params.page,
        page_size: params.page_size,
        role: params.role,
        status: params.status,
      },
      signal,
    });
  },

  create(body: CreateMemberRequest): Promise<CreateMemberResponse> {
    return apiRequest<CreateMemberResponse>(ENDPOINTS.tenant.members, {
      method: "POST",
      body,
    });
  },

  update(userId: number, body: UpdateMemberRequest): Promise<MemberInfo> {
    return apiRequest<MemberInfo>(ENDPOINTS.tenant.member(userId), {
      method: "PATCH",
      body,
    });
  },

  /** 重发成员激活令牌：POST /api/v1/tenant/members/{user_id}/activation */
  resendActivation(userId: number): Promise<ActivationInfo> {
    return apiRequest<ActivationInfo>(ENDPOINTS.tenant.memberActivation(userId), {
      method: "POST",
    });
  },
};

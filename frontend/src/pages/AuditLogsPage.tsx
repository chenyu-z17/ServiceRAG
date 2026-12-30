import { AuditLogPanel } from "@/components/audit/AuditLogPanel";
import { PageContainer, PageHeader } from "@/components/ui/PageLayout";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { useRequiredUser } from "@/hooks/useRequiredUser";

export function AuditLogsPage() {
  const user = useRequiredUser();
  const isPlatformAdmin = user.role === "platform_admin";

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="审计日志"
          description={
            isPlatformAdmin
              ? "查看平台全部租户的开通、启停与成员管理审计记录，支持按事件类型筛选与分页。"
              : "查看当前租户的成员创建、角色/状态调整与激活记录，仅展示本租户范围内的日志。"
          }
          actions={<ScopeChip user={user} />}
        />
        <AuditLogPanel />
      </PageContainer>
    </div>
  );
}

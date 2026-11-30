"use client";

import { useCallback } from "react";

import { useAsyncResource } from "@/hooks/useAsyncResource";

import { fetchTenantWorkspaceMeta, type TenantWorkspaceMetaDto } from "@/lib/api";

export type UseWorkspaceTenantMetaResult = {
  meta: TenantWorkspaceMetaDto | null;
  loading: boolean;
  error: string | null;
  /** API lehnt mutierende Requests ab (403 demo_tenant_readonly). */
  mutationBlocked: boolean;
  isDemoTenant: boolean;
  isPlaygroundTenant: boolean;
  refetch: () => void;
};

/**
 * Lädt GET /api/v1/workspace/tenant-meta für Workspace-CTAs (Demo-Badge, Schreibschutz-Hinweise).
 */
export function useWorkspaceTenantMeta(tenantId: string | null | undefined): UseWorkspaceTenantMetaResult {
  const tid = tenantId?.trim() ?? "";
  const fetchMeta = useCallback(() => tid ? fetchTenantWorkspaceMeta(tid) : Promise.resolve(null), [tid]);
  const { data: meta, loading, error, reload: refetch } = useAsyncResource<TenantWorkspaceMetaDto | null>(fetchMeta, null);
  return {
    meta, loading: Boolean(tid) && loading, error,
    mutationBlocked: Boolean(meta?.mutation_blocked),
    isDemoTenant: Boolean(meta?.is_demo),
    isPlaygroundTenant: Boolean(meta?.demo_playground),
    refetch,
  };
}

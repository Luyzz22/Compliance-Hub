import { AdvisorMandantExportClient } from "@/components/admin/AdvisorMandantExportClient";
import { leadAdminIsConfigured } from "@/lib/leadAdminAuth";

export const dynamic = "force-dynamic";

export default async function AdminAdvisorMandantExportPage({ searchParams }: { searchParams: Promise<{ client_id?: string | string[] }> }) {
  const params = await searchParams;
  const initialClientId = typeof params.client_id === "string" ? params.client_id.trim() : "";
  const adminConfigured = leadAdminIsConfigured();

  return (
    <div className="min-h-screen bg-slate-100 px-4 py-10">
      <div className="mx-auto max-w-3xl">
        <AdvisorMandantExportClient adminConfigured={adminConfigured} initialClientId={initialClientId} />
      </div>
    </div>
  );
}
